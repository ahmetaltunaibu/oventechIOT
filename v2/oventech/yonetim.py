"""Yönetim uçları: makine, tag, alarm kuralı, kilit, panel, kullanıcı, firmware, proje."""
import hashlib
import secrets
import sqlite3

from flask import Blueprint, jsonify, request

from . import guvenlik as g
from . import panel, vt, zaman
from .api import govde
from .cihaz_api import MAKS_TAG

yonetim_bp = Blueprint('yonetim', __name__, url_prefix='/api')
TIPLER = ('bool', 'int', 'uint', 'float', 'dint', 'udint', 'word', 'dword', 'byte', 'sint', 'usint')
ERISIMLER = ('read', 'write', 'readwrite')


def metin(v, alan, ad, uzunluk=80, zorunlu=True):
    s = str(v.get(alan) or '').strip()[:uzunluk]
    if zorunlu and not s:
        raise g.Hata(f'{ad} boş olamaz.')
    return s or None


def sayi(v, alan, ad, tip=float):
    s = v.get(alan)
    if s in (None, ''):
        return None
    try:
        return tip(str(s).replace(',', '.'))
    except ValueError:
        raise g.Hata(f'{ad} sayı olmalı.')


def secim(v, alan, izinli, ad):
    if v.get(alan) not in izinli:
        raise g.Hata(f'{ad} geçersiz.')
    return v[alan]


# ---------------------------------------------------------------- makine

@yonetim_bp.get('/m/<int:mid>/ayar')
@g.gerekli('tasarimci')
def makine_ayar(mid):
    with vt.oku() as c:
        m = g.makine(c, mid)
        return jsonify({
            'makine': {k: m[k] for k in ('id', 'ad', 'konum', 'cihaz_kimlik', 'plc_profil_id', 'firmware', 'son_wifi_rssi')},
            'maks_tag': MAKS_TAG,
            'tagler': vt.hepsi(c, '''SELECT id, ad, gorunen_ad, modbus_adres, dogal_adres, veri_tipi, erisim, birim, ondalik,
                                     min_deger, maks_deger, gecmis_kayit_aktif, gecmis_araligi_sn, deger FROM tagler
                                     WHERE cihaz_id = ? ORDER BY id''', mid),
            'kurallar': vt.hepsi(c, '''SELECT id, tag_id, tip, bool_tetik_deger, karsilastirma, esik_deger, mesaj, oncelik,
                                       gecikme_sn, histerezis, aktif, cozum FROM alarm_kurallari WHERE cihaz_id = ? ORDER BY id''', mid),
            'kilitler': vt.hepsi(c, 'SELECT * FROM v2_kilitler WHERE cihaz_id = ? ORDER BY id', mid),
            'profiller': vt.hepsi(c, 'SELECT id, ad FROM plc_profilleri ORDER BY ad'),
            'firmwareler': vt.hepsi(c, '''SELECT id, dosya_adi, versiyon, aciklama, boyut, aktif, yukleme_zamani, cihaz_id
                                          FROM firmware_dosyalari WHERE proje_id = ? AND (cihaz_id = ? OR cihaz_id IS NULL)
                                          ORDER BY id DESC''', m['proje_id'], mid)})


@yonetim_bp.put('/m/<int:mid>')
@g.gerekli('tasarimci')
def makine_guncelle(mid):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        profil = sayi(v, 'plc_profil_id', 'PLC profili', int)
        c.execute('UPDATE cihazlar SET ad = ?, konum = ?, plc_profil_id = ? WHERE id = ?',
                  (metin(v, 'ad', 'Makine adı'), metin(v, 'konum', 'Konum', zorunlu=False), profil, mid))
        g.denetle(c, 'Makine bilgisi değişti', v.get('ad'), m)
    return jsonify({'tamam': True})


@yonetim_bp.post('/makine')
@g.gerekli('tasarimci')
def makine_ekle():
    v = govde()
    with vt.yaz() as c:
        p = g.proje_sec(c, v.get('proje_id'))
        kimlik = metin(v, 'cihaz_kimlik', 'Kimlik', 64, False) or secrets.token_hex(12)
        try:
            mid = c.execute('INSERT INTO cihazlar (proje_id, cihaz_kimlik, ad, konum) VALUES (?,?,?,?)',
                            (p['id'], kimlik, metin(v, 'ad', 'Makine adı'), metin(v, 'konum', 'Konum', zorunlu=False))).lastrowid
        except sqlite3.IntegrityError:
            raise g.Hata('Bu cihaz kimliği başka bir makinede kayıtlı.')
        if v.get('kaynak'):
            _kopyala(c, g.makine(c, int(v['kaynak'])), mid)
        g.denetle(c, 'Makine eklendi', v['ad'], {'id': mid, 'proje_id': p['id']})
    return jsonify({'id': mid, 'cihaz_kimlik': kimlik})


def _kopyala(c, kaynak, hedef_id):
    """Tag, alarm, kilit ve paneli kopyalar; geçmiş veri ve cihaz kimliği kopyalanmaz."""
    esle = {}
    for t in vt.hepsi(c, 'SELECT * FROM tagler WHERE cihaz_id = ? ORDER BY id', kaynak['id']):
        eski = t.pop('id')
        t.update(cihaz_id=hedef_id, deger=None, yazilacak_deger=None, deger_zamani=None)
        esle[eski] = c.execute(f"INSERT INTO tagler ({','.join(t)}) VALUES ({','.join('?' * len(t))})", list(t.values())).lastrowid
    for k in vt.hepsi(c, 'SELECT * FROM alarm_kurallari WHERE cihaz_id = ? AND aktif = 1', kaynak['id']):
        k.pop('id')
        k.update(cihaz_id=hedef_id, tag_id=esle[k['tag_id']], eleman_id='v2_' + secrets.token_hex(8), tetik_basi=None)
        c.execute(f"INSERT INTO alarm_kurallari ({','.join(k)}) VALUES ({','.join('?' * len(k))})", list(k.values()))
    for k in vt.hepsi(c, 'SELECT * FROM v2_kilitler WHERE cihaz_id = ?', kaynak['id']):
        c.execute('INSERT INTO v2_kilitler (cihaz_id, tag_id, yazilan, kosul_tag_id, kosul_deger, mesaj) VALUES (?,?,?,?,?,?)',
                  (hedef_id, esle[k['tag_id']], k['yazilan'], esle[k['kosul_tag_id']], k['kosul_deger'], k['mesaj']))
    icerik, _ = panel.getir(c, kaynak)
    for o in (o for b in icerik['bolumler'] for o in b['ogeler']):
        for alan, deger in list(o.items()):
            if alan == 'tagler':
                o[alan] = [esle[t] for t in deger if t in esle]
            elif alan not in ('gen', 'sure', 'olcek_maks', 'onay') and isinstance(deger, int):
                o[alan] = esle.get(deger)
    panel.kaydet(c, hedef_id, icerik, 'sistem')
    c.execute('UPDATE cihazlar SET plc_profil_id = ? WHERE id = ?', (kaynak['plc_profil_id'], hedef_id))


@yonetim_bp.delete('/m/<int:mid>')
@g.gerekli('tasarimci')
def makine_sil(mid):
    with vt.yaz() as c:
        m = g.makine(c, mid)
        if govde().get('onay') != m['ad']:
            raise g.Hata('Onay için makine adını aynen yazın.')
        c.execute('DELETE FROM cihazlar WHERE id = ?', (mid,))
        g.denetle(c, 'Makine silindi', m['ad'], proje_id=m['proje_id'])
    return jsonify({'tamam': True})


@yonetim_bp.post('/m/<int:mid>/wifi-sifirla')
@g.gerekli('tasarimci')
def wifi_sifirla(mid):
    with vt.yaz() as c:
        m = g.makine(c, mid)
        if govde().get('onay') != 'SIFIRLA':
            raise g.Hata('Onay için SIFIRLA yazın.')
        c.execute('UPDATE cihazlar SET wifi_sifirlama_istendi = 1 WHERE id = ?', (mid,))
        g.denetle(c, 'WiFi sıfırlama istendi', '', m)
    return jsonify({'tamam': True})


# ---------------------------------------------------------------- panel

@yonetim_bp.put('/m/<int:mid>/panel')
@g.gerekli('tasarimci')
def panel_kaydet(mid):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        _, surum = panel.getir(c, m)
        if v.get('surum') != surum:
            raise g.Hata('Panel bu arada başka biri tarafından değiştirilmiş. Sayfayı yenileyip tekrar deneyin.', 409)
        try:
            icerik = panel.temizle(v.get('panel'), {r[0] for r in c.execute('SELECT id FROM tagler WHERE cihaz_id = ?', (mid,))})
        except (ValueError, TypeError, AttributeError):
            raise g.Hata('Panel biçimi geçersiz.')
        panel.kaydet(c, mid, icerik, g.aktif_kullanici()['ad_soyad'])
        g.denetle(c, 'Panel düzenlendi', '', m)
    return jsonify({'surum': surum + 1})


@yonetim_bp.get('/m/<int:mid>/panel/oneri')
@g.gerekli('tasarimci')
def panel_oneri(mid):
    with vt.oku() as c:
        return jsonify({'panel': panel.uret(c, g.makine(c, mid))})


# ---------------------------------------------------------------- tag

def _adres(c, v, profil_id):
    """'X21', 'D100' gibi PLC adresini profildeki kurala göre ham Modbus adresine çevirir."""
    dogal = str(v.get('dogal_adres') or '').strip().upper()
    if not dogal:
        ham = sayi(v, 'modbus_adres', 'Modbus adresi', int)
        if ham is None or not 0 <= ham <= 65535:
            raise g.Hata('Modbus adresi 0 ile 65535 arasında olmalı.')
        return str(ham), None, None
    onek = dogal.rstrip('0123456789')
    b = vt.tek(c, 'SELECT * FROM plc_profil_bolgeleri WHERE profil_id = ? AND onek = ?', profil_id, onek)
    if not b:
        raise g.Hata(f'PLC profilinde "{onek}" bölgesi tanımlı değil.' if profil_id else 'Önce makineye PLC profili seçin.')
    try:
        ham = int(dogal[len(onek):], 8 if b['sayi_sistemi'] == 'sekizli' else 10) + b['adres_tabani']
    except ValueError:
        raise g.Hata(f'{dogal} geçerli bir adres değil.')
    if not 0 <= ham <= 65535:
        raise g.Hata('Hesaplanan Modbus adresi geçersiz.')
    return str(ham), dogal, profil_id


@yonetim_bp.post('/m/<int:mid>/tag')
@yonetim_bp.put('/m/<int:mid>/tag/<int:tid>')
@g.gerekli('tasarimci')
def tag_kaydet(mid, tid=None):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        eski = vt.tek(c, 'SELECT * FROM tagler WHERE id = ? AND cihaz_id = ?', tid, mid) if tid else None
        if tid and not eski:
            raise g.Hata('Tag bulunamadı.', 404)
        if not tid and vt.deger(c, 'SELECT COUNT(*) FROM tagler WHERE cihaz_id = ?', mid) >= MAKS_TAG:
            raise g.Hata(f'Cihaz yazılımı en çok {MAKS_TAG} tag okuyabiliyor.')
        ad = metin(v, 'ad', 'Tag adı')
        tip, erisim = secim(v, 'veri_tipi', TIPLER, 'Veri tipi'), secim(v, 'erisim', ERISIMLER, 'Erişim')
        ham, dogal, profil = _adres(c, v, m['plc_profil_id'])
        en_az, en_cok = sayi(v, 'min_deger', 'Alt sınır'), sayi(v, 'maks_deger', 'Üst sınır')
        if en_az is not None and en_cok is not None and en_az >= en_cok:
            raise g.Hata('Alt sınır üst sınırdan küçük olmalı.')
        ondalik = sayi(v, 'ondalik', 'Ondalık', int)
        aralik = sayi(v, 'gecmis_araligi_sn', 'Kayıt aralığı', int)
        d = {'ad': ad, 'gorunen_ad': metin(v, 'gorunen_ad', 'Görünen ad', zorunlu=False) or panel.guzel_ad(ad),
             'modbus_adres': ham, 'dogal_adres': dogal, 'plc_profil_id': profil, 'veri_tipi': tip, 'erisim': erisim,
             'birim': metin(v, 'birim', 'Birim', 12, False), 'ondalik': None if ondalik is None else max(0, min(3, ondalik)),
             'min_deger': en_az, 'maks_deger': en_cok, 'gecmis_kayit_aktif': 1 if v.get('gecmis_kayit_aktif') else 0,
             'gecmis_araligi_sn': None if aralik is None else max(5, aralik)}
        try:
            if tid:
                c.execute(f"UPDATE tagler SET {','.join(k + '=?' for k in d)} WHERE id = ?", [*d.values(), tid])
            else:
                d['cihaz_id'] = mid
                tid = c.execute(f"INSERT INTO tagler ({','.join(d)}) VALUES ({','.join('?' * len(d))})", list(d.values())).lastrowid
        except sqlite3.IntegrityError:
            raise g.Hata('Bu isimde bir tag zaten var.')
        g.denetle(c, 'Tag değişti' if eski else 'Tag eklendi', f'{ad} ({dogal or ham})', m)
    return jsonify({'id': tid})


@yonetim_bp.delete('/m/<int:mid>/tag/<int:tid>')
@g.gerekli('tasarimci')
def tag_sil(mid, tid):
    with vt.yaz() as c:
        m = g.makine(c, mid)
        ad = vt.deger(c, 'SELECT ad FROM tagler WHERE id = ? AND cihaz_id = ?', tid, mid)
        if not ad:
            raise g.Hata('Tag bulunamadı.', 404)
        c.execute('DELETE FROM tagler WHERE id = ?', (tid,))
        g.denetle(c, 'Tag silindi', ad, m)
    return jsonify({'tamam': True})


# ---------------------------------------------------------------- alarm kuralı ve kilit

def _tag_denetle(c, mid, tid):
    if not vt.deger(c, 'SELECT id FROM tagler WHERE id = ? AND cihaz_id = ?', tid, mid):
        raise g.Hata('Tag seçilmedi.')
    return tid


@yonetim_bp.post('/m/<int:mid>/kural')
@yonetim_bp.put('/m/<int:mid>/kural/<int:kid>')
@g.gerekli('tasarimci')
def kural_kaydet(mid, kid=None):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        d = {'tag_id': _tag_denetle(c, mid, v.get('tag_id')), 'tip': secim(v, 'tip', ('bool', 'esik'), 'Kural tipi'),
             'bool_tetik_deger': '0' if str(v.get('bool_tetik_deger')) == '0' else '1',
             'karsilastirma': v.get('karsilastirma') if v.get('karsilastirma') in ('>', '<', '>=', '<=', '==') else '>',
             'esik_deger': sayi(v, 'esik_deger', 'Eşik') or 0, 'mesaj': metin(v, 'mesaj', 'Alarm metni', 120),
             'oncelik': secim(v, 'oncelik', ('kritik', 'uyari', 'bilgi'), 'Öncelik'),
             'gecikme_sn': max(0, min(3600, sayi(v, 'gecikme_sn', 'Gecikme', int) or 0)),
             'histerezis': max(0, sayi(v, 'histerezis', 'Histerezis') or 0), 'aktif': 1 if v.get('aktif', True) else 0,
             'cozum': metin(v, 'cozum', 'Çözüm', 300, False), 'tetik_basi': None, 'guncelleme_zamani': zaman.simdi()}
        if kid:
            if not c.execute(f"UPDATE alarm_kurallari SET {','.join(k + '=?' for k in d)} WHERE id = ? AND cihaz_id = ?",
                             [*d.values(), kid, mid]).rowcount:
                raise g.Hata('Kural bulunamadı.', 404)
            # Koşul değişmiş olabilir; hâlâ geçerliyse cihazın sonraki turunda yeniden açılır.
            c.execute('UPDATE alarm_kayitlari SET giderilme_zamani = ? WHERE kural_id = ? AND giderilme_zamani IS NULL',
                      (zaman.simdi(), kid))
        else:
            d.update(cihaz_id=mid, eleman_id='v2_' + secrets.token_hex(8))
            kid = c.execute(f"INSERT INTO alarm_kurallari ({','.join(d)}) VALUES ({','.join('?' * len(d))})", list(d.values())).lastrowid
        g.denetle(c, 'Alarm kuralı kaydedildi', d['mesaj'], m)
    return jsonify({'id': kid})


@yonetim_bp.delete('/m/<int:mid>/kural/<int:kid>')
@g.gerekli('tasarimci')
def kural_sil(mid, kid):
    with vt.yaz() as c:
        m = g.makine(c, mid)
        mesaj = vt.deger(c, 'SELECT mesaj FROM alarm_kurallari WHERE id = ? AND cihaz_id = ?', kid, mid)
        if mesaj is None:
            raise g.Hata('Kural bulunamadı.', 404)
        c.execute('UPDATE alarm_kayitlari SET giderilme_zamani = ? WHERE kural_id = ? AND giderilme_zamani IS NULL', (zaman.simdi(), kid))
        c.execute('DELETE FROM alarm_kurallari WHERE id = ?', (kid,))
        g.denetle(c, 'Alarm kuralı silindi', mesaj, m)
    return jsonify({'tamam': True})


@yonetim_bp.post('/m/<int:mid>/kilit')
@g.gerekli('tasarimci')
def kilit_ekle(mid):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        tag, kosul = _tag_denetle(c, mid, v.get('tag_id')), _tag_denetle(c, mid, v.get('kosul_tag_id'))
        if tag == kosul:
            raise g.Hata('Bir tag kendisine kilit olamaz.')
        yazilan = v.get('yazilan') if v.get('yazilan') in ('0', '1') else None
        kid = c.execute('INSERT INTO v2_kilitler (cihaz_id, tag_id, yazilan, kosul_tag_id, kosul_deger, mesaj) VALUES (?,?,?,?,?,?)',
                        (mid, tag, yazilan, kosul, '0' if str(v.get('kosul_deger')) == '0' else '1',
                         metin(v, 'mesaj', 'Açıklama', 160))).lastrowid
        g.denetle(c, 'Kilit eklendi', v['mesaj'], m)
    return jsonify({'id': kid})


@yonetim_bp.delete('/m/<int:mid>/kilit/<int:kid>')
@g.gerekli('tasarimci')
def kilit_sil(mid, kid):
    with vt.yaz() as c:
        m = g.makine(c, mid)
        mesaj = vt.deger(c, 'SELECT mesaj FROM v2_kilitler WHERE id = ? AND cihaz_id = ?', kid, mid)
        c.execute('DELETE FROM v2_kilitler WHERE id = ? AND cihaz_id = ?', (kid, mid))
        g.denetle(c, 'Kilit silindi', mesaj, m)
    return jsonify({'tamam': True})


# ---------------------------------------------------------------- firmware

@yonetim_bp.post('/m/<int:mid>/firmware')
@g.gerekli('tasarimci')
def firmware_yukle(mid):
    dosya = request.files.get('dosya')
    veri = dosya.read(8 * 1024 * 1024) if dosya else b''
    if len(veri) < 1024 or veri[0] != 0xE9:
        raise g.Hata('Bu dosya bir ESP32 .bin dosyası değil.')
    surum = metin(request.form, 'versiyon', 'Sürüm', 20)
    with vt.yaz() as c:
        m = g.makine(c, mid)
        # Pasif yüklenir: uzaktaki cihazı yanlışlıkla güncellememek için etkinleştirme ayrı ve onaylı bir adım.
        c.execute('INSERT INTO firmware_dosyalari (proje_id, cihaz_id, dosya_adi, versiyon, aciklama, boyut, md5_hash, veri, aktif, '
                  'yukleme_zamani) VALUES (?,?,?,?,?,?,?,?,0,?)',
                  (m['proje_id'], mid, dosya.filename[:80], surum, metin(request.form, 'aciklama', 'Açıklama', 300, False), len(veri),
                   hashlib.md5(veri).hexdigest(), veri, zaman.simdi()))
        g.denetle(c, 'Firmware yüklendi (pasif)', surum, m)
    return jsonify({'tamam': True})


@yonetim_bp.put('/m/<int:mid>/firmware/<int:fid>')
@g.gerekli('tasarimci')
def firmware_etkin(mid, fid):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        fw = vt.tek(c, 'SELECT versiyon FROM firmware_dosyalari WHERE id = ? AND proje_id = ?', fid, m['proje_id'])
        if not fw:
            raise g.Hata('Firmware bulunamadı.', 404)
        if v.get('aktif') and v.get('onay') != fw['versiyon']:
            raise g.Hata('Onay için sürüm numarasını aynen yazın.')
        c.execute('UPDATE firmware_dosyalari SET aktif = ? WHERE id = ?', (1 if v.get('aktif') else 0, fid))
        g.denetle(c, 'Firmware etkinleştirildi' if v.get('aktif') else 'Firmware durduruldu', fw['versiyon'], m)
    return jsonify({'tamam': True})


@yonetim_bp.delete('/m/<int:mid>/firmware/<int:fid>')
@g.gerekli('tasarimci')
def firmware_sil(mid, fid):
    with vt.yaz() as c:
        m = g.makine(c, mid)
        c.execute('DELETE FROM firmware_dosyalari WHERE id = ? AND proje_id = ?', (fid, m['proje_id']))
        g.denetle(c, 'Firmware silindi', fid, m)
    return jsonify({'tamam': True})


# ---------------------------------------------------------------- kullanıcılar

@yonetim_bp.get('/kullanicilar')
@g.gerekli('tasarimci')
def kullanicilar():
    with vt.oku() as c:
        p = g.proje_sec(c, request.args.get('proje', type=int))
        liste = vt.hepsi(c, 'SELECT id, kullanici_adi, ad_soyad, rol, son_giris FROM kullanicilar WHERE proje_id = ? ORDER BY ad_soyad', p['id'])
        for k in liste:
            k['son_giris'] = zaman.epoch(k['son_giris'])
            k['makineler'] = [r[0] for r in c.execute('SELECT cihaz_id FROM kullanici_cihaz_erisim WHERE kullanici_id = ?', (k['id'],))]
        ms = vt.hepsi(c, 'SELECT id, ad FROM cihazlar WHERE proje_id = ? ORDER BY ad', p['id'])
    return jsonify({'kullanicilar': liste, 'makineler': ms, 'proje': {'id': p['id'], 'ad': p['ad']}, 'ben': g.aktif_kullanici()['id']})


@yonetim_bp.post('/kullanici')
@yonetim_bp.put('/kullanici/<int:kid>')
@g.gerekli('tasarimci')
def kullanici_kaydet(kid=None):
    v = govde()
    with vt.yaz() as c:
        p = g.proje_sec(c, v.get('proje_id'))
        rol, ad = secim(v, 'rol', g.ROLLER, 'Rol'), metin(v, 'ad_soyad', 'Ad soyad')
        if kid:
            if not vt.deger(c, 'SELECT id FROM kullanicilar WHERE id = ? AND proje_id = ?', kid, p['id']):
                raise g.Hata('Kullanıcı bulunamadı.', 404)
            if kid == g.aktif_kullanici()['id'] and rol != 'tasarimci':
                raise g.Hata('Kendi yöneticilik yetkinizi kaldıramazsınız.')
            c.execute('UPDATE kullanicilar SET ad_soyad = ?, rol = ? WHERE id = ?', (ad, rol, kid))
            if v.get('sifre'):
                c.execute('UPDATE kullanicilar SET sifre_hash = ? WHERE id = ?', (g.sifre_uret(v['sifre']), kid))
        else:
            try:
                kid = c.execute('INSERT INTO kullanicilar (proje_id, kullanici_adi, sifre_hash, ad_soyad, rol) VALUES (?,?,?,?,?)',
                                (p['id'], metin(v, 'kullanici_adi', 'Kullanıcı adı', 40), g.sifre_uret(v.get('sifre') or ''), ad, rol)).lastrowid
            except sqlite3.IntegrityError:
                raise g.Hata('Bu kullanıcı adı kullanılıyor. Kullanıcı adları tüm sistemde benzersizdir.')
        c.execute('DELETE FROM kullanici_cihaz_erisim WHERE kullanici_id = ?', (kid,))
        izinli = {r[0] for r in c.execute('SELECT id FROM cihazlar WHERE proje_id = ?', (p['id'],))}
        c.executemany('INSERT INTO kullanici_cihaz_erisim VALUES (?,?)', [(kid, m) for m in set(v.get('makineler') or []) & izinli])
        g.denetle(c, 'Kullanıcı kaydedildi', ad, proje_id=p['id'])
    return jsonify({'id': kid})


@yonetim_bp.delete('/kullanici/<int:kid>')
@g.gerekli('tasarimci')
def kullanici_sil(kid):
    with vt.yaz() as c:
        k = vt.tek(c, 'SELECT * FROM kullanicilar WHERE id = ?', kid)
        if not k or g.proje_sec(c, k['proje_id'])['id'] != k['proje_id']:
            raise g.Hata('Kullanıcı bulunamadı.', 404)
        if kid == g.aktif_kullanici()['id']:
            raise g.Hata('Kendi hesabınızı silemezsiniz.')
        c.execute('DELETE FROM kullanicilar WHERE id = ?', (kid,))
        g.denetle(c, 'Kullanıcı silindi', k['ad_soyad'], proje_id=k['proje_id'])
    return jsonify({'tamam': True})


# ---------------------------------------------------------------- platform: projeler

@yonetim_bp.get('/projeler')
@g.gerekli('platform')
def projeler():
    with vt.oku() as c:
        return jsonify({'projeler': vt.hepsi(c, '''SELECT p.id, p.kod, p.ad, p.logo_medya_id,
            (SELECT COUNT(*) FROM cihazlar WHERE proje_id = p.id) AS makine,
            (SELECT COUNT(*) FROM kullanicilar WHERE proje_id = p.id) AS kullanici FROM projeler p ORDER BY p.ad''')})


@yonetim_bp.post('/proje')
@yonetim_bp.put('/proje/<int:pid>')
@g.gerekli('platform')
def proje_kaydet(pid=None):
    v = govde()
    with vt.yaz() as c:
        ad = metin(v, 'ad', 'Firma adı')
        if pid:
            c.execute('UPDATE projeler SET ad = ? WHERE id = ?', (ad, pid))
        else:
            try:
                pid = c.execute('INSERT INTO projeler (kod, ad) VALUES (?,?)', (metin(v, 'kod', 'Kısa kod', 30), ad)).lastrowid
            except sqlite3.IntegrityError:
                raise g.Hata('Bu kısa kod kullanılıyor.')
            if v.get('kaynak'):
                # Kullanıcılar, logo ve geçmiş veri kopyalanmaz; her makine yeni cihaz kimliği alır.
                for m in vt.hepsi(c, 'SELECT * FROM cihazlar WHERE proje_id = ? ORDER BY id', g.proje_sec(c, v['kaynak'])['id']):
                    yeni = c.execute('INSERT INTO cihazlar (proje_id, cihaz_kimlik, ad) VALUES (?,?,?)',
                                     (pid, secrets.token_hex(12), m['ad'])).lastrowid
                    _kopyala(c, m, yeni)
        g.denetle(c, 'Müşteri kaydedildi', ad, proje_id=pid)
    return jsonify({'id': pid})


@yonetim_bp.delete('/proje/<int:pid>')
@g.gerekli('platform')
def proje_sil(pid):
    with vt.yaz() as c:
        p = g.proje_sec(c, pid)
        if govde().get('onay') != p['kod']:
            raise g.Hata('Onay için kısa kodu aynen yazın.')
        c.execute('DELETE FROM projeler WHERE id = ?', (pid,))
        g.denetle(c, 'Müşteri silindi', p['ad'])
    return jsonify({'tamam': True})


@yonetim_bp.post('/proje/<int:pid>/logo')
@g.gerekli('tasarimci')
def logo_yukle(pid):
    dosya = request.files.get('dosya')
    veri = dosya.read(2 * 1024 * 1024 + 1) if dosya else b''
    tur = 'image/png' if veri[:8] == b'\x89PNG\r\n\x1a\n' else 'image/jpeg' if veri[:3] == b'\xff\xd8\xff' else \
        'image/webp' if veri[8:12] == b'WEBP' else None
    if not tur or len(veri) > 2 * 1024 * 1024:
        raise g.Hata('PNG, JPG ya da WEBP seçin (en çok 2 MB).')
    with vt.yaz() as c:
        p = g.proje_sec(c, pid)
        cihaz = vt.deger(c, 'SELECT id FROM cihazlar WHERE proje_id = ? ORDER BY id LIMIT 1', p['id'])
        if not cihaz:
            raise g.Hata('Önce bu müşteriye bir makine ekleyin.')
        mid = c.execute('INSERT INTO medya (cihaz_id, dosya_adi, mime_tipi, veri) VALUES (?,?,?,?)', (cihaz, 'logo', tur, veri)).lastrowid
        c.execute('UPDATE projeler SET logo_medya_id = ? WHERE id = ?', (mid, p['id']))
        g.denetle(c, 'Logo değişti', '', proje_id=p['id'])
    return jsonify({'logo_medya_id': mid})


# ---------------------------------------------------------------- platform: PLC profilleri

BOLGE_TURLERI = ('coil', 'discrete_input', 'holding_register', 'input_register')


def _profil(c, pid):
    p = vt.tek(c, 'SELECT * FROM plc_profilleri WHERE id = ?', pid)
    if not p:
        raise g.Hata('PLC profili bulunamadı.', 404)
    return p


def _bolge_tag_sayisi(c, pid, onek):
    """Bu bölgeyle adreslenmiş tag sayısı (X21 -> X)."""
    return sum(1 for r in c.execute('SELECT dogal_adres FROM tagler WHERE plc_profil_id = ? AND dogal_adres IS NOT NULL', (pid,))
               if r[0].upper().rstrip('0123456789') == onek)


@yonetim_bp.get('/plc-profilleri')
@g.gerekli('platform')
def plc_profilleri():
    with vt.oku() as c:
        liste = vt.hepsi(c, '''SELECT p.id, p.marka, p.ad, p.aciklama,
            (SELECT COUNT(*) FROM cihazlar WHERE plc_profil_id = p.id) AS makine FROM plc_profilleri p ORDER BY p.ad''')
        for p in liste:
            p['bolgeler'] = vt.hepsi(c, 'SELECT * FROM plc_profil_bolgeleri WHERE profil_id = ? ORDER BY id', p['id'])
            for b in p['bolgeler']:
                b['tag'] = _bolge_tag_sayisi(c, p['id'], b['onek'])
    return jsonify({'profiller': liste})


@yonetim_bp.post('/plc-profil')
@yonetim_bp.put('/plc-profil/<int:pid>')
@g.gerekli('platform')
def plc_profil_kaydet(pid=None):
    v = govde()
    with vt.yaz() as c:
        d = (metin(v, 'marka', 'Marka', 40, False), metin(v, 'ad', 'Profil adı'), metin(v, 'aciklama', 'Açıklama', 300, False))
        try:
            if pid:
                _profil(c, pid)
                c.execute('UPDATE plc_profilleri SET marka = ?, ad = ?, aciklama = ? WHERE id = ?', (*d, pid))
            else:
                pid = c.execute('INSERT INTO plc_profilleri (marka, ad, aciklama) VALUES (?,?,?)', d).lastrowid
        except sqlite3.IntegrityError:
            raise g.Hata('Bu isimde bir PLC profili zaten var.')
        g.denetle(c, 'PLC profili kaydedildi', d[1])
    return jsonify({'id': pid})


@yonetim_bp.delete('/plc-profil/<int:pid>')
@g.gerekli('platform')
def plc_profil_sil(pid):
    with vt.yaz() as c:
        p = _profil(c, pid)
        if vt.deger(c, 'SELECT (SELECT COUNT(*) FROM cihazlar WHERE plc_profil_id = ?) + '
                       '(SELECT COUNT(*) FROM tagler WHERE plc_profil_id = ?)', pid, pid):
            raise g.Hata('Bu profili kullanan makine ya da tag var, silinemez.')
        c.execute('DELETE FROM plc_profilleri WHERE id = ?', (pid,))
        g.denetle(c, 'PLC profili silindi', p['ad'])
    return jsonify({'tamam': True})


@yonetim_bp.post('/plc-profil/<int:pid>/bolge')
@yonetim_bp.put('/plc-profil/<int:pid>/bolge/<int:bid>')
@g.gerekli('platform')
def plc_bolge_kaydet(pid, bid=None):
    v = govde()
    with vt.yaz() as c:
        p = _profil(c, pid)
        eski = vt.tek(c, 'SELECT * FROM plc_profil_bolgeleri WHERE id = ? AND profil_id = ?', bid, pid) if bid else None
        if bid and not eski:
            raise g.Hata('Adres kuralı bulunamadı.', 404)
        onek = metin(v, 'onek', 'Harf', 8).upper()
        if not onek.isalpha():
            raise g.Hata('Harf kısmında yalnız harf olmalı (örnek: X, D, MW).')
        taban = sayi(v, 'adres_tabani', 'Başlangıç adresi', int)
        if taban is None or not 0 <= taban <= 65535:
            raise g.Hata('Başlangıç adresi 0 ile 65535 arasında olmalı.')
        d = {'onek': onek, 'modbus_fonksiyon': secim(v, 'modbus_fonksiyon', BOLGE_TURLERI, 'Bölge türü'),
             'sayi_sistemi': secim(v, 'sayi_sistemi', ('onluk', 'sekizli'), 'Sayma şekli'), 'adres_tabani': taban,
             'varsayilan_veri_tipi': secim(v, 'varsayilan_veri_tipi', TIPLER, 'Veri tipi'),
             'guven_notu': metin(v, 'guven_notu', 'Not', 200, False)}
        # Kullanılan kural değişirse tag bir sonraki düzenlemede sessizce başka adrese kayar.
        if eski and any(eski[k] != d[k] for k in ('onek', 'sayi_sistemi', 'adres_tabani')):
            n = _bolge_tag_sayisi(c, pid, eski['onek'])
            if n:
                raise g.Hata(f'{n} tag bu kuralı kullanıyor, adres hesabı değiştirilemez. Notu değiştirebilirsiniz.')
        try:
            if eski:
                c.execute(f"UPDATE plc_profil_bolgeleri SET {','.join(k + '=?' for k in d)} WHERE id = ?", [*d.values(), bid])
            else:
                d['profil_id'] = pid
                bid = c.execute(f"INSERT INTO plc_profil_bolgeleri ({','.join(d)}) VALUES ({','.join('?' * len(d))})",
                                list(d.values())).lastrowid
        except sqlite3.IntegrityError:
            raise g.Hata(f'Bu profilde "{onek}" zaten tanımlı.')
        g.denetle(c, 'PLC adres kuralı kaydedildi', f"{p['ad']}: {onek}")
    return jsonify({'id': bid})


@yonetim_bp.delete('/plc-profil/<int:pid>/bolge/<int:bid>')
@g.gerekli('platform')
def plc_bolge_sil(pid, bid):
    with vt.yaz() as c:
        p = _profil(c, pid)
        onek = vt.deger(c, 'SELECT onek FROM plc_profil_bolgeleri WHERE id = ? AND profil_id = ?', bid, pid)
        if not onek:
            raise g.Hata('Adres kuralı bulunamadı.', 404)
        n = _bolge_tag_sayisi(c, pid, onek)
        if n:
            raise g.Hata(f'{n} tag bu kuralı kullanıyor, silinemez.')
        c.execute('DELETE FROM plc_profil_bolgeleri WHERE id = ?', (bid,))
        g.denetle(c, 'PLC adres kuralı silindi', f"{p['ad']}: {onek}")
    return jsonify({'tamam': True})
