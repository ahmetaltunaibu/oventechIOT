"""Cihazdan gelen veriyi işler: değer, geçmiş, çalışma süresi, alarm ve komut takibi."""
import math

from . import vt, zaman

CEVRIMDISI_SN = 45          # cihaz 5 sn'de bir konuşur; bu süre susarsa bağlantı kopuk sayılır
KOMUT_BEKLEME_SN = 30       # bu sürede cihaza verilemeyen komut iptal olur, sonradan ASLA uygulanmaz
KOMUT_DOGRULAMA_SN = 25
GECMIS_ARALIK_SN = 20
HAM_SAKLAMA_GUN = 14
SAATLIK_SAKLAMA_GUN = 730
KAYIT_SAKLAMA_GUN = 365


def deger_duzelt(tip, ham):
    """Geçersiz okuma için None döner."""
    s = str(ham).strip()
    if tip == 'bool':
        if s.lower() in ('1', 'true'):
            return '1'
        return '0' if s.lower() in ('0', 'false') else None
    if tip == 'string':
        return s[:200]
    try:
        return s if math.isfinite(float(s)) else None
    except ValueError:
        return None


def esit(tip, a, b):
    if a is None or b is None:
        return False
    if tip in ('bool', 'string'):
        return str(a) == str(b)
    try:
        return abs(float(a) - float(b)) <= 0.011
    except ValueError:
        return False


def cihaz_goruldu(c, cihaz):
    """son_gorulme'yi günceller; arada kopukluk olduysa kaydeder ve açık çalışma
    aralıklarını son görülen ana kapatır (kopukken geçen süre çalışma sayılmaz)."""
    simdi, onceki = zaman.simdi(), cihaz['son_gorulme']
    gecen = zaman.gecen_sn(onceki)
    if gecen is not None and gecen > CEVRIMDISI_SN:
        c.execute('INSERT INTO v2_kopmalar (cihaz_id, kopma, donus) VALUES (?,?,?)', (cihaz['id'], onceki, simdi))
        c.execute('UPDATE v2_durumlar SET son = MAX(bas, ?) WHERE son IS NULL AND tag_id IN '
                  '(SELECT id FROM tagler WHERE cihaz_id = ?)', (onceki, cihaz['id']))
    c.execute('UPDATE cihazlar SET son_gorulme = ? WHERE id = ?', (simdi, cihaz['id']))
    cihaz['son_gorulme'] = simdi


def cevrimici(cihaz):
    g = zaman.gecen_sn(cihaz['son_gorulme'])
    return g is not None and g <= CEVRIMDISI_SN


def _saat_ozeti(c, tag_id, saat):
    c.execute('''INSERT OR REPLACE INTO tag_deger_gecmis_saatlik (tag_id, saat, ort_deger, min_deger, maks_deger, adet)
                 SELECT tag_id, ?, AVG(CAST(deger AS REAL)), MIN(CAST(deger AS REAL)), MAX(CAST(deger AS REAL)), COUNT(*)
                 FROM tag_deger_gecmis WHERE tag_id = ? AND zaman >= ? AND zaman < datetime(?, '+1 hour') GROUP BY tag_id''',
              (saat, tag_id, saat, saat))


def _buda(c, tag_id):
    c.execute('DELETE FROM tag_deger_gecmis WHERE tag_id = ? AND zaman < ?', (tag_id, zaman.once(HAM_SAKLAMA_GUN * 86400)))
    c.execute('DELETE FROM tag_deger_gecmis_saatlik WHERE tag_id = ? AND saat < ?',
              (tag_id, zaman.once(SAATLIK_SAKLAMA_GUN * 86400)))


def _gecmise_yaz(c, t, deger, simdi):
    son = vt.deger(c, 'SELECT zaman FROM tag_deger_gecmis WHERE tag_id = ? ORDER BY zaman DESC LIMIT 1', t['id'])
    # Cihaz döngüsü 5 sn; 1-2 sn'lik kayma yüzünden bir tur daha beklenmesin.
    if son and (zaman.gecen_sn(son) or 0) < (t['gecmis_araligi_sn'] or GECMIS_ARALIK_SN) - 2:
        return
    c.execute('INSERT INTO tag_deger_gecmis (tag_id, deger, zaman) VALUES (?,?,?)', (t['id'], deger, simdi))
    if son and son[:13] != simdi[:13]:
        _saat_ozeti(c, t['id'], son[:13] + ':00:00')
        _buda(c, t['id'])


def _durum_yaz(c, t, deger, simdi):
    acik = vt.tek(c, 'SELECT id, deger FROM v2_durumlar WHERE tag_id = ? AND son IS NULL', t['id'])
    if acik and acik['deger'] == deger:
        return
    if acik:
        c.execute('UPDATE v2_durumlar SET son = ? WHERE id = ?', (simdi, acik['id']))
    c.execute('INSERT INTO v2_durumlar (tag_id, deger, bas) VALUES (?,?,?)', (t['id'], deger, simdi))


def _tetik(k, deger, acik):
    if k['tip'] == 'bool':
        return str(deger) == str(k['bool_tetik_deger'])
    try:
        v, e = float(deger), float(k['esik_deger'])
    except (TypeError, ValueError):
        return False
    h = (k['histerezis'] or 0) if acik else 0
    return {'>': v > e - h, '>=': v >= e - h, '<': v < e + h, '<=': v <= e + h, '==': v == e}.get(k['karsilastirma'], False)


def _alarmlar(c, cihaz_id, okunan, simdi):
    kurallar = vt.hepsi(c, 'SELECT * FROM alarm_kurallari WHERE cihaz_id = ? AND aktif = 1', cihaz_id)
    aciklar = {r['kural_id']: r['id'] for r in vt.hepsi(
        c, 'SELECT id, kural_id FROM alarm_kayitlari WHERE cihaz_id = ? AND giderilme_zamani IS NULL', cihaz_id)}
    for k in kurallar:
        if k['tag_id'] not in okunan:
            continue
        deger, acik = okunan[k['tag_id']], aciklar.get(k['id'])
        if _tetik(k, deger, acik):
            if acik:
                continue
            if k['gecikme_sn']:
                if not k['tetik_basi']:
                    c.execute('UPDATE alarm_kurallari SET tetik_basi = ? WHERE id = ?', (simdi, k['id']))
                    continue
                if zaman.gecen_sn(k['tetik_basi']) < k['gecikme_sn']:
                    continue
            c.execute('INSERT INTO alarm_kayitlari (cihaz_id, kural_id, tag_id, mesaj, deger, olusma_zamani, oncelik) '
                      'VALUES (?,?,?,?,?,?,?)', (cihaz_id, k['id'], k['tag_id'], k['mesaj'] or 'Alarm', deger,
                                                 k['tetik_basi'] or simdi, k['oncelik']))
        else:
            if acik:
                c.execute('UPDATE alarm_kayitlari SET giderilme_zamani = ? WHERE id = ?', (simdi, acik))
            if k['tetik_basi']:
                c.execute('UPDATE alarm_kurallari SET tetik_basi = NULL WHERE id = ?', (k['id'],))


# ---------------------------------------------------------------- komutlar

class KomutHatasi(Exception):
    pass


def kilit_nedeni(c, tag_id, deger):
    for k in vt.hepsi(c, '''SELECT k.*, t.deger AS su_an FROM v2_kilitler k JOIN tagler t ON t.id = k.kosul_tag_id
                            WHERE k.tag_id = ?''', tag_id):
        if k['yazilan'] not in (None, '', str(deger)):
            continue
        if str(k['su_an']) == str(k['kosul_deger']):
            return k['mesaj']
    return None


def _bicimle(t, deger):
    tip = t['veri_tipi']
    if tip == 'bool':
        d = deger_duzelt('bool', deger if not isinstance(deger, bool) else int(deger))
        if d is None:
            raise KomutHatasi('Değer 0 ya da 1 olmalı.')
        return d
    try:
        v = float(str(deger).replace(',', '.'))
    except ValueError:
        raise KomutHatasi('Sayı girilmeli.')
    if not math.isfinite(v):
        raise KomutHatasi('Sayı girilmeli.')
    for sinir, asildi, ad in ((t['min_deger'], lambda s: v < s, 'En az'), (t['maks_deger'], lambda s: v > s, 'En çok')):
        if sinir is not None and asildi(sinir):
            raise KomutHatasi(f"{ad} {sinir:g} {t['birim'] or ''}".strip() + ' girilebilir.')
    if tip == 'float':
        return f'{v:.2f}'
    if v != int(v):
        raise KomutHatasi('Tam sayı girilmeli.')
    alt, ust = {'int': (-32768, 32767), 'sint': (-128, 127), 'usint': (0, 255), 'byte': (0, 255),
                'dint': (-2147483648, 2147483647)}.get(tip, (0, 65535))
    if not alt <= v <= ust:
        raise KomutHatasi(f'{alt} ile {ust} arasında olmalı.')
    return str(int(v))


def komut_ver(c, cihaz, tag_id, deger, kullanici):
    t = vt.tek(c, 'SELECT * FROM tagler WHERE id = ? AND cihaz_id = ?', tag_id, cihaz['id'])
    if not t:
        raise KomutHatasi('Tag bulunamadı.')
    if t['erisim'] not in ('write', 'readwrite'):
        raise KomutHatasi('Bu değer yalnız okunabilir.')
    if not cevrimici(cihaz):
        raise KomutHatasi('Makine çevrimdışı, komut gönderilmedi.')
    d = _bicimle(t, deger)
    neden = kilit_nedeni(c, tag_id, d)
    if neden:
        raise KomutHatasi(neden)
    simdi = zaman.simdi()
    c.execute("UPDATE v2_komutlar SET durum = 'iptal', neden = 'Yerine yeni komut verildi', sonuc = ? "
              "WHERE tag_id = ? AND durum IN ('bekliyor', 'gonderildi')", (simdi, tag_id))
    kid = c.execute('INSERT INTO v2_komutlar (cihaz_id, tag_id, deger, onceki, kullanici, olusturma) VALUES (?,?,?,?,?,?)',
                    (cihaz['id'], tag_id, d, t['deger'], kullanici, simdi)).lastrowid
    return vt.tek(c, 'SELECT * FROM v2_komutlar WHERE id = ?', kid)


def suresi_dolanlar(c, cihaz_id):
    simdi = zaman.simdi()
    c.execute("UPDATE v2_komutlar SET durum = 'ulasmadi', neden = 'Cihaz komutu almadı, uygulanmadı', sonuc = ? "
              "WHERE cihaz_id = ? AND durum = 'bekliyor' AND olusturma < ?",
              (simdi, cihaz_id, zaman.once(KOMUT_BEKLEME_SN)))
    c.execute("UPDATE v2_komutlar SET durum = 'dogrulanmadi', neden = 'Makineden aynı değer geri okunmadı', sonuc = ? "
              "WHERE cihaz_id = ? AND durum = 'gonderildi' AND gonderme < ?",
              (simdi, cihaz_id, zaman.once(KOMUT_DOGRULAMA_SN)))


def yazilacaklari_al(c, cihaz_id):
    """Her komut cihaza yalnız BİR kez verilir; makinenin kendi HMI ekranı ezilmez."""
    suresi_dolanlar(c, cihaz_id)
    simdi, cikti = zaman.simdi(), {}
    for k in vt.hepsi(c, "SELECT * FROM v2_komutlar WHERE cihaz_id = ? AND durum = 'bekliyor' ORDER BY id", cihaz_id):
        neden = kilit_nedeni(c, k['tag_id'], k['deger'])
        if neden:
            c.execute("UPDATE v2_komutlar SET durum = 'reddedildi', neden = ?, sonuc = ? WHERE id = ?",
                      (neden, simdi, k['id']))
            continue
        cikti[str(k['tag_id'])] = k['deger']
        c.execute("UPDATE v2_komutlar SET durum = 'gonderildi', gonderme = ? WHERE id = ?", (simdi, k['id']))
    return cikti


def _komutlari_dogrula(c, cihaz_id, okunan, tipler, simdi):
    for k in vt.hepsi(c, "SELECT * FROM v2_komutlar WHERE cihaz_id = ? AND durum = 'gonderildi'", cihaz_id):
        if k['tag_id'] not in okunan:
            continue
        if not esit(tipler[k['tag_id']], okunan[k['tag_id']], k['deger']):
            c.execute('UPDATE v2_komutlar SET esit_okuma = 0 WHERE id = ?', (k['id'],))
        elif k['esit_okuma'] >= 1:
            c.execute("UPDATE v2_komutlar SET durum = 'dogrulandi', sonuc = ? WHERE id = ?", (simdi, k['id']))
        else:
            # Yazılan register aynı turda geri okunur; PLC'nin gerçekten tuttuğunu ikinci tur gösterir.
            c.execute('UPDATE v2_komutlar SET esit_okuma = 1 WHERE id = ?', (k['id'],))


# ---------------------------------------------------------------- xchange

def xchange(c, cihaz, veri):
    cihaz_goruldu(c, cihaz)
    simdi = zaman.simdi()
    if 'modbus_saglikli' in veri:
        c.execute('UPDATE cihazlar SET son_modbus_saglikli=?, son_modbus_hata_sayisi=?, son_modbus_hata_mesaji=?, '
                  'son_modbus_rapor_zamani=? WHERE id=?',
                  (1 if veri.get('modbus_saglikli') else 0, int(veri.get('modbus_hata_sayisi') or 0),
                   str(veri.get('modbus_hata_mesaji') or '')[:500] or None, simdi, cihaz['id']))
    try:
        c.execute('UPDATE cihazlar SET son_wifi_rssi = ? WHERE id = ?', (int(veri['wifi_rssi']), cihaz['id']))
    except (KeyError, TypeError, ValueError):
        pass

    tagler = {t['id']: t for t in vt.hepsi(c, 'SELECT * FROM tagler WHERE cihaz_id = ?', cihaz['id'])}
    okunan = {}
    for anahtar, ham in (veri.get('degerler') or {}).items():
        t = tagler.get(int(anahtar)) if str(anahtar).isdigit() else None
        d = deger_duzelt(t['veri_tipi'], ham) if t else None
        if d is None:
            continue
        okunan[t['id']] = d
        c.execute('UPDATE tagler SET deger = ?, deger_zamani = ? WHERE id = ?', (d, simdi, t['id']))
        if t['gecmis_kayit_aktif'] and t['veri_tipi'] != 'string':
            _gecmise_yaz(c, t, d, simdi)
        if t['veri_tipi'] == 'bool':
            _durum_yaz(c, t, d, simdi)
    _alarmlar(c, cihaz['id'], okunan, simdi)
    _komutlari_dogrula(c, cihaz['id'], okunan, {i: t['veri_tipi'] for i, t in tagler.items()}, simdi)

    wifi = bool(vt.deger(c, 'SELECT wifi_sifirlama_istendi FROM cihazlar WHERE id = ?', cihaz['id']))
    if wifi:
        c.execute('UPDATE cihazlar SET wifi_sifirlama_istendi = 0 WHERE id = ?', (cihaz['id'],))
    return {'success': True, 'islenen': len(okunan), 'yazilacaklar': yazilacaklari_al(c, cihaz['id']), 'wifi_sifirla': wifi}


def eski_kayitlari_sil(c):
    sinir = zaman.once(KAYIT_SAKLAMA_GUN * 86400)
    for tablo, kolon in (('v2_komutlar', 'olusturma'), ('v2_denetim', 'zaman'), ('v2_kopmalar', 'donus')):
        c.execute(f'DELETE FROM {tablo} WHERE {kolon} < ?', (sinir,))
    c.execute('DELETE FROM v2_durumlar WHERE son IS NOT NULL AND son < ?', (sinir,))
