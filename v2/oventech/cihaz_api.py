"""ESP32 köprüsünün konuştuğu uçlar.

DİKKAT: Sahadaki firmware (2.1.0) değiştirilemiyor. Bu dosyadaki adresler, alan
adları ve veri tipleri v1 ile birebir aynı kalmalı. tests/test_cihaz.py korur.
"""
from flask import Blueprint, Response, jsonify, request

from . import motor, vt, zaman

cihaz_bp = Blueprint('cihaz', __name__, url_prefix='/esp32/<kimlik>')
MAKS_TAG = 40  # firmware'deki MAKS_TAG_SAYISI


def _bul(c, kimlik):
    return vt.tek(c, 'SELECT * FROM cihazlar WHERE cihaz_kimlik = ?', kimlik)


def _yok():
    return jsonify({'error': 'Geçersiz cihaz kimliği'}), 404


@cihaz_bp.get('/tagler')
def tagler(kimlik):
    with vt.yaz() as c:
        cihaz = _bul(c, kimlik)
        if not cihaz:
            return _yok()
        motor.cihaz_goruldu(c, cihaz)
        liste = vt.hepsi(c, 'SELECT id, ad, modbus_adres, veri_tipi, erisim FROM tagler WHERE cihaz_id = ? ORDER BY ad',
                         cihaz['id'])
    return jsonify({'cihaz_id': cihaz['id'], 'cihaz_ad': cihaz['ad'], 'tagler': liste})


@cihaz_bp.get('/yazilacaklar')
def yazilacaklar(kimlik):
    with vt.yaz() as c:
        cihaz = _bul(c, kimlik)
        if not cihaz:
            return _yok()
        return jsonify({'yazilacaklar': motor.yazilacaklari_al(c, cihaz['id'])})


@cihaz_bp.post('/xchange')
def xchange(kimlik):
    veri = request.get_json(silent=True) or {}
    if not isinstance(veri, dict) or not isinstance(veri.get('degerler') or {}, dict):
        return jsonify({'error': 'degerler bir obje olmalı: {"tag_id": "deger"}'}), 400
    with vt.yaz() as c:
        cihaz = _bul(c, kimlik)
        if not cihaz:
            return _yok()
        return jsonify(motor.xchange(c, cihaz, veri))


def _surum(v):
    try:
        return tuple(int(x) for x in v.strip().lstrip('v').split('.'))
    except (ValueError, AttributeError):
        return (0,)


@cihaz_bp.get('/firmware/kontrol')
def firmware_kontrol(kimlik):
    mevcut = request.args.get('version', '').strip()
    with vt.yaz() as c:
        cihaz = _bul(c, kimlik)
        if not cihaz:
            return _yok()
        if mevcut:
            c.execute('UPDATE cihazlar SET firmware = ? WHERE id = ?', (mevcut[:20], cihaz['id']))
        alanlar = 'id, dosya_adi, versiyon, aciklama, boyut, md5_hash'
        fw = vt.tek(c, f'SELECT {alanlar} FROM firmware_dosyalari WHERE cihaz_id = ? AND aktif = 1 '
                       'ORDER BY yukleme_zamani DESC LIMIT 1', cihaz['id'])
        if not fw:
            fw = vt.tek(c, f'''SELECT {alanlar} FROM firmware_dosyalari f WHERE proje_id = ? AND cihaz_id IS NULL AND aktif = 1
                               AND NOT EXISTS (SELECT 1 FROM firmware_gecmisi g WHERE g.firmware_id = f.id
                                               AND g.cihaz_id = ? AND g.durum = 'basarili')
                               ORDER BY yukleme_zamani DESC LIMIT 1''', cihaz['proje_id'], cihaz['id'])
        if not fw or (mevcut and _surum(fw['versiyon']) <= _surum(mevcut)):
            return jsonify({'update_available': False, 'current_version': mevcut or '?'})
        c.execute("INSERT INTO firmware_gecmisi (cihaz_id, firmware_id, durum, zaman) VALUES (?,?,'indiriliyor',?)",
                  (cihaz['id'], fw['id'], zaman.simdi()))
    return jsonify({
        'update_available': True, 'current_version': mevcut or '?', 'latest_version': fw['versiyon'],
        'firmware_id': fw['id'], 'firmware_url': f"{request.url_root.rstrip('/')}/esp32/{kimlik}/firmware/indir/{fw['id']}",
        'firmware_filename': fw['dosya_adi'], 'file_size': fw['boyut'], 'md5_hash': fw['md5_hash'],
        'release_notes': fw['aciklama'] or ''})


@cihaz_bp.get('/firmware/indir/<int:fid>')
def firmware_indir(kimlik, fid):
    with vt.oku() as c:
        cihaz = _bul(c, kimlik)
        if not cihaz:
            return _yok()
        fw = vt.tek(c, 'SELECT * FROM firmware_dosyalari WHERE id = ? AND proje_id = ?', fid, cihaz['proje_id'])
    if not fw:
        return jsonify({'error': 'Firmware bulunamadı'}), 404
    return Response(fw['veri'], mimetype='application/octet-stream',
                    headers={'Content-Disposition': 'attachment; filename="firmware.bin"'})


@cihaz_bp.post('/firmware/basarili')
def firmware_basarili(kimlik):
    fid = (request.get_json(silent=True) or {}).get('firmware_id')
    with vt.yaz() as c:
        cihaz = _bul(c, kimlik)
        if not cihaz:
            return _yok()
        if not vt.deger(c, 'SELECT id FROM firmware_dosyalari WHERE id = ? AND proje_id = ?', fid, cihaz['proje_id']):
            return jsonify({'error': 'firmware_id gerekli'}), 400
        c.execute("INSERT INTO firmware_gecmisi (cihaz_id, firmware_id, durum, zaman) VALUES (?,?,'basarili',?)",
                  (cihaz['id'], fid, zaman.simdi()))
    return jsonify({'success': True})
