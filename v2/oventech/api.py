"""Günlük kullanım uçları: giriş, canlı veri, kumanda, trend, alarm, rapor, günlük."""
import csv
import io
from datetime import timedelta

from flask import Blueprint, Response, jsonify, request, session

from . import guvenlik as g
from . import motor, panel, rapor, vt, zaman

api_bp = Blueprint('api', __name__, url_prefix='/api')


def govde():
    v = request.get_json(silent=True)
    return v if isinstance(v, dict) else {}


# ---------------------------------------------------------------- oturum

@api_bp.post('/giris')
def giris():
    v = govde()
    g.giris(v.get('kullanici'), v.get('sifre'))
    return jsonify({'tamam': True})


@api_bp.post('/cikis')
def cikis():
    session.clear()
    return jsonify({'tamam': True})


@api_bp.get('/oturum')
@g.gerekli()
def oturum():
    k = g.aktif_kullanici()
    with vt.oku() as c:
        ms = g.makineler(c)
        projeler = vt.hepsi(c, 'SELECT id, kod, ad, logo_medya_id FROM projeler ORDER BY ad') if k['rol'] == 'platform' \
            else vt.hepsi(c, 'SELECT id, kod, ad, logo_medya_id FROM projeler WHERE id = ?', k['proje_id'])
    return jsonify({
        'kullanici': {'ad': k['ad'], 'ad_soyad': k['ad_soyad'], 'rol': k['rol'],
                      'rol_adi': g.ROLLER.get(k['rol'], 'Platform yöneticisi')},
        'yonetir': g.yonetir(), 'platform': k['rol'] == 'platform', 'kumanda': k['rol'] != 'izleyici',
        'projeler': projeler, 'makineler': [{'id': m['id'], 'ad': m['ad'], 'proje_id': m['proje_id'],
                                            'konum': m['konum']} for m in ms]})


@api_bp.post('/sifre')
@g.gerekli()
def sifre():
    k, v = g.aktif_kullanici(), govde()
    if k['rol'] == 'platform':
        raise g.Hata('Platform şifresi sunucu ayarlarından değiştirilir.')
    with vt.yaz() as c:
        kayit = vt.tek(c, 'SELECT sifre_hash FROM kullanicilar WHERE id = ?', k['id'])
        if not g.sifre_dogru(kayit['sifre_hash'], v.get('eski') or ''):
            raise g.Hata('Mevcut şifre hatalı.')
        yeni = g.sifre_uret(v.get('yeni') or '')
        c.execute('UPDATE kullanicilar SET sifre_hash = ? WHERE id = ?', (yeni, k['id']))
    session['iz'] = g._izi(yeni)
    return jsonify({'tamam': True})


# ---------------------------------------------------------------- canlı veri

def _cihaz_durumu(m):
    return {'cevrimici': motor.cevrimici(m), 'sn_once': zaman.gecen_sn(m['son_gorulme']), 'son': zaman.epoch(m['son_gorulme']),
            'wifi': m['son_wifi_rssi'], 'plc_saglikli': m['son_modbus_saglikli'], 'plc_hata': m['son_modbus_hata_sayisi'],
            'plc_mesaj': m['son_modbus_hata_mesaji'], 'firmware': m['firmware']}


def _aktif_alarmlar(c, cihaz_id):
    return [{**a, 'olusma': zaman.epoch(a['olusma'])} for a in vt.hepsi(
        c, '''SELECT a.id, a.mesaj, COALESCE(a.oncelik, 'kritik') AS oncelik, a.olusma_zamani AS olusma, a.onaylayan,
                     a.tag_id, k.cozum FROM alarm_kayitlari a LEFT JOIN alarm_kurallari k ON k.id = a.kural_id
              WHERE a.cihaz_id = ? AND a.giderilme_zamani IS NULL ORDER BY a.id DESC''', cihaz_id)]


@api_bp.get('/genel')
@g.gerekli()
def genel():
    gun = zaman.simdi()[:10]
    cikti = []
    with vt.oku() as c:
        for m in g.makineler(c):
            icerik, _ = panel.getir(c, m)
            firin = next((o for b in icerik['bolumler'] for o in b['ogeler'] if o['tip'] == 'firin'), {})
            degerler = {t['id']: t for t in vt.hepsi(c, 'SELECT id, deger, birim, ondalik FROM tagler WHERE cihaz_id = ?', m['id'])}
            oku = lambda alan: degerler.get(firin.get(alan), {}).get('deger')
            iz = []
            if firin.get('pv'):
                iz = [round(float(r['d']), 1) for r in vt.hepsi(
                    c, '''SELECT AVG(CAST(deger AS REAL)) AS d FROM tag_deger_gecmis WHERE tag_id = ? AND zaman >= ?
                          GROUP BY substr(zaman, 1, 15) ORDER BY MIN(zaman)''', firin['pv'], zaman.once(10800))]
            cikti.append({
                'id': m['id'], 'ad': m['ad'], 'proje_id': m['proje_id'], 'konum': m['konum'], 'durum': _cihaz_durumu(m),
                'pv': oku('pv'), 'sv': oku('sv'), 'calis': oku('calis'), 'firin': bool(firin), 'iz': iz,
                'alarmlar': _aktif_alarmlar(c, m['id']),
                'calisma_sn': rapor.acik_sure(c, firin['calis'], gun + ' 00:00:00', zaman.simdi()) if firin.get('calis') else None})
    return jsonify({'makineler': cikti, 'simdi': zaman.epoch(zaman.simdi())})


@api_bp.get('/m/<int:mid>/canli')
@g.gerekli()
def canli(mid):
    with vt.oku() as c:
        m = g.makine(c, mid)
        bekleyen = vt.deger(c, "SELECT COUNT(*) FROM v2_komutlar WHERE cihaz_id = ? AND durum IN ('bekliyor','gonderildi')", mid)
    if bekleyen:
        with vt.yaz() as c:
            motor.suresi_dolanlar(c, mid)
    with vt.oku() as c:
        degerler = {t['id']: [t['deger'], zaman.gecen_sn(t['deger_zamani'])]
                    for t in c.execute('SELECT id, deger, deger_zamani FROM tagler WHERE cihaz_id = ?', (mid,))}
        komutlar = vt.hepsi(c, '''SELECT id, tag_id, deger, durum, neden, kullanici FROM v2_komutlar
                                  WHERE cihaz_id = ? AND (durum IN ('bekliyor','gonderildi') OR sonuc >= ?)
                                  ORDER BY id''', mid, zaman.once(20))
        kilitler = {}
        for k in vt.hepsi(c, '''SELECT k.*, t.deger AS su_an FROM v2_kilitler k JOIN tagler t ON t.id = k.kosul_tag_id
                                WHERE k.cihaz_id = ?''', mid):
            if str(k['su_an']) == str(k['kosul_deger']):
                kilitler.setdefault(k['tag_id'], []).append({'yazilan': k['yazilan'] or None, 'mesaj': k['mesaj']})
        return jsonify({
            'durum': _cihaz_durumu(m), 'degerler': degerler, 'komutlar': komutlar, 'kilitler': kilitler,
            'alarmlar': _aktif_alarmlar(c, mid), 'simdi': zaman.epoch(zaman.simdi()),
            'panel_surum': vt.deger(c, 'SELECT surum FROM v2_paneller WHERE cihaz_id = ?', mid) or 0})


@api_bp.get('/m/<int:mid>/panel')
@g.gerekli()
def panel_getir(mid):
    with vt.oku() as c:
        m = g.makine(c, mid)
        icerik, surum = panel.getir(c, m)
        tagler = vt.hepsi(c, '''SELECT id, ad, COALESCE(gorunen_ad, ad) AS gorunen_ad, veri_tipi, erisim, birim, ondalik,
                                min_deger, maks_deger, gecmis_kayit_aktif AS gecmis FROM tagler WHERE cihaz_id = ?
                                ORDER BY id''', mid)
        kurallar = vt.hepsi(c, '''SELECT id, tag_id, mesaj, oncelik, cozum, tip FROM alarm_kurallari
                                  WHERE cihaz_id = ? AND aktif = 1 ORDER BY id''', mid)
        return jsonify({'panel': icerik, 'surum': surum, 'tagler': tagler, 'kurallar': kurallar,
                        'makine': {'id': m['id'], 'ad': m['ad'], 'konum': m['konum'], 'proje_id': m['proje_id']}})


@api_bp.post('/m/<int:mid>/yaz')
@g.gerekli('operator')
def yaz(mid):
    v = govde()
    with vt.yaz() as c:
        m = g.makine(c, mid)
        try:
            return jsonify({'komut': motor.komut_ver(c, m, v.get('tag'), v.get('deger'), g.aktif_kullanici()['ad_soyad'])})
        except motor.KomutHatasi as e:
            raise g.Hata(str(e), 409)


# ---------------------------------------------------------------- trend

def _aralik(varsayilan_sn=10800, maks_gun=732):
    simdi = zaman.simdi_dt()
    son = zaman.coz(request.args.get('son')) or simdi
    bas = zaman.coz(request.args.get('bas')) or son - timedelta(seconds=request.args.get('sure', varsayilan_sn, type=int))
    if bas >= son or (son - bas).days > maks_gun:
        raise g.Hata('Tarih aralığı geçersiz.')
    return zaman.yaz(bas), zaman.yaz(son)


def _secili_tagler(c, mid):
    istenen = [int(x) for x in request.args.get('tagler', '').split(',') if x.isdigit()][:8]
    kendi = {t['id']: t for t in vt.hepsi(c, 'SELECT * FROM tagler WHERE cihaz_id = ?', mid)}
    return [kendi[i] for i in istenen if i in kendi]


@api_bp.get('/m/<int:mid>/gecmis')
@g.gerekli()
def gecmis(mid):
    with vt.oku() as c:
        g.makine(c, mid)
        bas, son = _aralik()
        seriler = {t['id']: rapor.seri(c, t['id'], bas, son) for t in _secili_tagler(c, mid)}
        durumlar = {}
        for tid in [int(x) for x in request.args.get('durumlar', '').split(',') if x.isdigit()][:12]:
            if vt.deger(c, 'SELECT id FROM tagler WHERE id = ? AND cihaz_id = ?', tid, mid):
                durumlar[tid] = [[zaman.epoch(a), zaman.epoch(b)] for a, b in rapor.acik_araliklar(c, tid, bas, son)]
        alarmlar = [{'bas': zaman.epoch(a['olusma_zamani']), 'son': zaman.epoch(a['giderilme_zamani']), 'mesaj': a['mesaj'],
                     'oncelik': a['oncelik'] or 'kritik'} for a in vt.hepsi(
            c, '''SELECT * FROM alarm_kayitlari WHERE cihaz_id = ? AND olusma_zamani < ?
                  AND COALESCE(giderilme_zamani, '9') > ? ORDER BY id DESC LIMIT 300''', mid, son, bas)]
    return jsonify({'bas': zaman.epoch(bas), 'son': zaman.epoch(son), 'seriler': seriler, 'durumlar': durumlar,
                    'alarmlar': alarmlar})


@api_bp.get('/m/<int:mid>/gecmis.csv')
@g.gerekli()
def gecmis_csv(mid):
    with vt.oku() as c:
        g.makine(c, mid)
        bas, son = _aralik()
        tagler = _secili_tagler(c, mid)
        ham_var = bas >= zaman.once(motor.HAM_SAKLAMA_GUN * 86400)
        satirlar = {}
        for t in tagler:
            sql = ('SELECT zaman AS z, deger AS d FROM tag_deger_gecmis WHERE tag_id = ? AND zaman BETWEEN ? AND ? ORDER BY zaman'
                   if ham_var else 'SELECT saat AS z, ROUND(ort_deger, 2) AS d FROM tag_deger_gecmis_saatlik '
                                   'WHERE tag_id = ? AND saat BETWEEN ? AND ? ORDER BY saat')
            for r in vt.hepsi(c, sql, t['id'], bas, son):
                satirlar.setdefault(r['z'], {})[t['id']] = r['d']
    f = io.StringIO()
    w = csv.writer(f, delimiter=';')
    w.writerow(['Zaman'] + [(t['gorunen_ad'] or t['ad']) + (f" ({t['birim']})" if t['birim'] else '') for t in tagler])
    for z in sorted(satirlar):
        w.writerow([z] + [str(satirlar[z].get(t['id'], '')).replace('.', ',') for t in tagler])
    return Response('\ufeff' + f.getvalue(), mimetype='text/csv',
                    headers={'Content-Disposition': f'attachment; filename="trend_{bas[:10]}_{son[:10]}.csv"'})


# ---------------------------------------------------------------- alarm

@api_bp.get('/m/<int:mid>/alarmlar')
@g.gerekli()
def alarmlar(mid):
    gun = max(1, min(365, request.args.get('gun', 7, type=int)))
    bas, simdi = zaman.once(gun * 86400), zaman.simdi()
    with vt.oku() as c:
        g.makine(c, mid)
        kayitlar = vt.hepsi(c, '''SELECT a.*, k.cozum, COALESCE(t.gorunen_ad, t.ad) AS tag_ad FROM alarm_kayitlari a
                                  LEFT JOIN alarm_kurallari k ON k.id = a.kural_id LEFT JOIN tagler t ON t.id = a.tag_id
                                  WHERE a.cihaz_id = ? AND (a.olusma_zamani >= ? OR a.giderilme_zamani IS NULL)
                                  ORDER BY (a.giderilme_zamani IS NULL) DESC, a.olusma_zamani DESC LIMIT 500''', mid, bas)
    ozet = {}
    for a in kayitlar:
        o = ozet.setdefault(a['mesaj'], {'mesaj': a['mesaj'], 'adet': 0, 'sure': 0})
        o['adet'] += 1
        a['sure'] = int((zaman.coz(a['giderilme_zamani'] or simdi) - zaman.coz(a['olusma_zamani'])).total_seconds())
        o['sure'] += a['sure']
    return jsonify({'kayitlar': [{
        'id': a['id'], 'mesaj': a['mesaj'], 'oncelik': a['oncelik'] or 'kritik', 'tag_ad': a['tag_ad'], 'cozum': a['cozum'],
        'bas': zaman.epoch(a['olusma_zamani']), 'son': zaman.epoch(a['giderilme_zamani']), 'sure': a['sure'],
        'onaylayan': a['onaylayan'], 'onay': zaman.epoch(a['onay_zamani'])} for a in kayitlar],
        'ozet': sorted(ozet.values(), key=lambda o: -o['adet'])[:8]})


@api_bp.post('/m/<int:mid>/alarmlar/onayla')
@g.gerekli('operator')
def alarm_onayla(mid):
    aid = govde().get('id')
    with vt.yaz() as c:
        m = g.makine(c, mid)
        n = c.execute('''UPDATE alarm_kayitlari SET onaylayan = ?, onay_zamani = ? WHERE cihaz_id = ? AND onaylayan IS NULL
                         AND (? IS NULL OR id = ?) AND giderilme_zamani IS NULL''',
                      (g.aktif_kullanici()['ad_soyad'], zaman.simdi(), mid, aid, aid)).rowcount
        if n:
            g.denetle(c, 'Alarm görüldü', f'{n} alarm', m)
    return jsonify({'onaylanan': n})


# ---------------------------------------------------------------- rapor ve günlük

@api_bp.get('/m/<int:mid>/rapor')
@g.gerekli()
def gunluk_rapor(mid):
    gun = request.args.get('gun') or zaman.simdi()[:10]
    if not zaman.coz(gun + ' 00:00:00'):
        raise g.Hata('Tarih geçersiz.')
    with vt.oku() as c:
        return jsonify(rapor.gun_raporu(c, g.makine(c, mid), gun))


@api_bp.get('/m/<int:mid>/gunluk')
@g.gerekli()
def gunluk(mid):
    gun = max(1, min(90, request.args.get('gun', 3, type=int)))
    bas = zaman.once(gun * 86400)
    with vt.oku() as c:
        g.makine(c, mid)
        olaylar = [{'tip': 'komut', 'zaman': k['olusturma'], 'kim': k['kullanici'], 'baslik': k['tag_ad'], 'veri_tipi': k['veri_tipi'],
                    'birim': k['birim'], 'onceki': k['onceki'], 'deger': k['deger'], 'durum': k['durum'], 'neden': k['neden']}
                   for k in vt.hepsi(c, '''SELECT k.*, COALESCE(t.gorunen_ad, t.ad) AS tag_ad, t.veri_tipi, t.birim
                                           FROM v2_komutlar k JOIN tagler t ON t.id = k.tag_id
                                           WHERE k.cihaz_id = ? AND k.olusturma >= ? ORDER BY k.id DESC LIMIT 400''', mid, bas)]
        olaylar += [{'tip': 'denetim', 'zaman': d['zaman'], 'kim': d['kullanici'], 'baslik': d['eylem'], 'neden': d['ayrinti']}
                    for d in vt.hepsi(c, 'SELECT * FROM v2_denetim WHERE cihaz_id = ? AND zaman >= ? ORDER BY id DESC LIMIT 200', mid, bas)]
        olaylar += [{'tip': 'kopma', 'zaman': k['kopma'], 'baslik': 'Bağlantı koptu',
                     'sure': int((zaman.coz(k['donus']) - zaman.coz(k['kopma'])).total_seconds())}
                    for k in vt.hepsi(c, 'SELECT * FROM v2_kopmalar WHERE cihaz_id = ? AND donus >= ? ORDER BY id DESC LIMIT 200', mid, bas)]
    olaylar.sort(key=lambda o: o['zaman'], reverse=True)
    for o in olaylar:
        o['zaman'] = zaman.epoch(o['zaman'])
    return jsonify({'olaylar': olaylar})


@api_bp.get('/medya/<int:med>')
@g.gerekli()
def medya(med):
    k = g.aktif_kullanici()
    with vt.oku() as c:
        r = vt.tek(c, 'SELECT m.*, c.proje_id FROM medya m JOIN cihazlar c ON c.id = m.cihaz_id WHERE m.id = ?', med)
    if not r or (k['rol'] != 'platform' and r['proje_id'] != k['proje_id']):
        raise g.Hata('Bulunamadı.', 404)
    return Response(r['veri'], mimetype=r['mime_tipi'],
                    headers={'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; sandbox"})
