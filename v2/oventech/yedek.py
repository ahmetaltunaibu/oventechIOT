import hmac
import os
import sqlite3
import tempfile

from flask import Blueprint, Response, jsonify, request

from . import goc, guvenlik, vt, zaman

yedek_bp = Blueprint('yedek', __name__, url_prefix='/yedek')


def _yetkili():
    anahtar = (os.environ.get('PLATFORM_ADMIN_KEY') or '').strip()
    verilen = request.headers.get('X-Platform-Key') or ''
    if anahtar and verilen and hmac.compare_digest(anahtar.encode(), verilen.encode()):
        return
    k = guvenlik.aktif_kullanici()
    if k and k['rol'] == 'platform' and (request.method == 'GET' or request.headers.get('X-Oventech') == '1'):
        return
    raise guvenlik.Hata('Yetkisiz.', 401)


@yedek_bp.get('/indir')
def indir():
    _yetkili()
    with tempfile.TemporaryDirectory() as k:
        yol = os.path.join(k, 'yedek.db')
        kaynak, hedef = vt.ac(), sqlite3.connect(yol)
        kaynak.backup(hedef)
        hedef.close()
        kaynak.close()
        with open(yol, 'rb') as f:
            veri = f.read()
    return Response(veri, mimetype='application/octet-stream', headers={
        'Content-Disposition': f'attachment; filename="oventechiot_{zaman.simdi_dt():%Y%m%d_%H%M}.db"'})


@yedek_bp.post('/yukle')
def yukle():
    _yetkili()
    dosya = request.files.get('dosya')
    if not dosya:
        raise guvenlik.Hata('Dosya seçilmedi.')
    with tempfile.TemporaryDirectory() as k:
        yol = os.path.join(k, 'gelen.db')
        dosya.save(yol)
        gelen = sqlite3.connect(yol)
        try:
            saglam = gelen.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
            tablolar = {r[0] for r in gelen.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if not saglam or not {'projeler', 'cihazlar', 'tagler', 'kullanicilar'} <= tablolar:
                raise guvenlik.Hata('Bu dosya sağlam bir Oventech yedeği değil. Hiçbir şey değiştirilmedi.')
            emniyet = vt.yol.replace('.db', '') + f'_geri-yukleme-oncesi_{zaman.simdi_dt():%Y%m%d_%H%M%S}.db'
            hedef, kopya = vt.ac(), sqlite3.connect(emniyet)
            try:
                hedef.backup(kopya)
                gelen.backup(hedef)
            finally:
                kopya.close()
                hedef.close()
        except sqlite3.DatabaseError:
            raise guvenlik.Hata('Dosya okunamadı. Hiçbir şey değiştirilmedi.')
        finally:
            gelen.close()
    goc.kur()
    return jsonify({'success': True, 'mesaj': 'Yedek geri yüklendi.'})
