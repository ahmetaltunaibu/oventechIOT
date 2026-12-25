import hashlib
import hmac
import os
import re
import time
from functools import wraps

from flask import abort, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import vt, zaman

ROLLER = {'tasarimci': 'Yönetici', 'operator': 'Operatör', 'izleyici': 'İzleyici'}
_denemeler = {}
MAKS_DENEME, PENCERE_SN = 8, 600


class Hata(Exception):
    def __init__(self, mesaj, kod=400):
        super().__init__(mesaj)
        self.mesaj, self.kod = mesaj, kod


def _env(ad):
    return (os.environ.get(ad) or '').strip()


def sifre_uret(sifre):
    if len(sifre) < 6:
        raise Hata('Şifre en az 6 karakter olmalı.')
    return generate_password_hash(sifre)


def sifre_dogru(kayitli, sifre):
    if re.fullmatch(r'[0-9a-f]{64}', kayitli or ''):  # v1: tuzsuz SHA-256
        return hmac.compare_digest(kayitli, hashlib.sha256(sifre.encode()).hexdigest())
    return check_password_hash(kayitli, sifre)


def _izi(sifre_hash):
    return hashlib.sha256(sifre_hash.encode()).hexdigest()[:16]


def _deneme_kontrol(anahtar):
    simdi = time.monotonic()
    liste = [t for t in _denemeler.get(anahtar, []) if simdi - t < PENCERE_SN]
    _denemeler[anahtar] = liste
    if len(liste) >= MAKS_DENEME:
        raise Hata('Çok fazla hatalı deneme. 10 dakika sonra tekrar deneyin.', 429)
    if len(_denemeler) > 5000:
        _denemeler.clear()
    return liste


def giris(ad, sifre):
    ad = (ad or '').strip()
    liste = _deneme_kontrol((request.remote_addr, ad.lower()))
    yonetici, yonetici_sifre = _env('PLATFORM_ADMIN_USER'), _env('PLATFORM_ADMIN_PASSWORD')
    if yonetici and yonetici_sifre and hmac.compare_digest(ad.encode(), yonetici.encode()) \
            and hmac.compare_digest((sifre or '').strip().encode(), yonetici_sifre.encode()):
        session.clear()
        session.permanent = True
        session['platform'] = _izi(yonetici_sifre)
        return
    with vt.yaz() as c:
        k = vt.tek(c, 'SELECT * FROM kullanicilar WHERE kullanici_adi = ?', ad)
        if not k or not sifre_dogru(k['sifre_hash'], sifre or ''):
            liste.append(time.monotonic())
            raise Hata('Kullanıcı adı ya da şifre hatalı.', 401)
        if len(k['sifre_hash']) == 64:
            k['sifre_hash'] = generate_password_hash(sifre)
            c.execute('UPDATE kullanicilar SET sifre_hash = ? WHERE id = ?', (k['sifre_hash'], k['id']))
        c.execute('UPDATE kullanicilar SET son_giris = ? WHERE id = ?', (zaman.simdi(), k['id']))
    _denemeler.pop((request.remote_addr, ad.lower()), None)
    session.clear()
    session.permanent = True
    session['kid'], session['iz'] = k['id'], _izi(k['sifre_hash'])


def aktif_kullanici():
    if 'kullanici' in g:
        return g.kullanici
    g.kullanici = None
    if session.get('platform'):
        ys = _env('PLATFORM_ADMIN_PASSWORD')
        if ys and session['platform'] == _izi(ys):
            g.kullanici = {'id': None, 'ad': _env('PLATFORM_ADMIN_USER'), 'ad_soyad': 'Oventech', 'rol': 'platform',
                           'proje_id': None}
    elif session.get('kid'):
        with vt.oku() as c:
            k = vt.tek(c, 'SELECT * FROM kullanicilar WHERE id = ?', session['kid'])
        # Şifre değişince ya da kullanıcı silinince açık oturumlar düşer.
        if k and session.get('iz') == _izi(k['sifre_hash']):
            g.kullanici = {'id': k['id'], 'ad': k['kullanici_adi'], 'ad_soyad': k['ad_soyad'], 'rol': k['rol'],
                           'proje_id': k['proje_id']}
    return g.kullanici


def yonetir():
    return aktif_kullanici()['rol'] in ('platform', 'tasarimci')


def gerekli(rol=None):
    """rol: None (giriş yeterli) | 'operator' | 'tasarimci' | 'platform'"""
    izin = {None: ('izleyici', 'operator', 'tasarimci', 'platform'), 'operator': ('operator', 'tasarimci', 'platform'),
            'tasarimci': ('tasarimci', 'platform'), 'platform': ('platform',)}[rol]

    def sar(f):
        @wraps(f)
        def ic(*a, **kw):
            k = aktif_kullanici()
            if not k:
                raise Hata('Oturum süresi doldu. Tekrar giriş yapın.', 401)
            if k['rol'] not in izin:
                raise Hata('Bu işlem için yetkiniz yok.', 403)
            return f(*a, **kw)
        return ic
    return sar


def csrf_denetle():
    """Başka sitelerin formları bu özel başlığı gönderemez."""
    if request.method not in ('GET', 'HEAD', 'OPTIONS') and request.path.startswith('/api/') \
            and request.headers.get('X-Oventech') != '1':
        abort(403)


def makineler(c):
    k = aktif_kullanici()
    if k['rol'] == 'platform':
        return vt.hepsi(c, 'SELECT * FROM cihazlar ORDER BY proje_id, ad')
    if k['rol'] == 'tasarimci':
        return vt.hepsi(c, 'SELECT * FROM cihazlar WHERE proje_id = ? ORDER BY ad', k['proje_id'])
    return vt.hepsi(c, '''SELECT c.* FROM cihazlar c JOIN kullanici_cihaz_erisim e ON e.cihaz_id = c.id
                          WHERE e.kullanici_id = ? AND c.proje_id = ? ORDER BY c.ad''', k['id'], k['proje_id'])


def makine(c, cihaz_id):
    m = next((x for x in makineler(c) if x['id'] == cihaz_id), None)
    if not m:
        raise Hata('Makine bulunamadı.', 404)
    return m


def proje_sec(c, istenen=None):
    k = aktif_kullanici()
    pid = istenen if k['rol'] == 'platform' else k['proje_id']
    p = vt.tek(c, 'SELECT * FROM projeler WHERE id = ?', pid) if pid else None
    if not p:
        raise Hata('Müşteri bulunamadı.', 404)
    return p


def denetle(c, eylem, ayrinti='', cihaz=None, proje_id=None):
    k = aktif_kullanici()
    c.execute('INSERT INTO v2_denetim (proje_id, cihaz_id, kullanici, eylem, ayrinti, zaman) VALUES (?,?,?,?,?,?)',
              (cihaz['proje_id'] if cihaz else proje_id, cihaz['id'] if cihaz else None, k['ad_soyad'], eylem,
               str(ayrinti)[:500], zaman.simdi()))


def hata_yaniti(e):
    return jsonify({'hata': e.mesaj}), e.kod
