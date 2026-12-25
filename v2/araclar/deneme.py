"""v2'yi bu bilgisayarda, canlı sisteme dokunmadan dener.

    python araclar/deneme.py

En yeni yedeğin KOPYASINI geçici klasöre alır, sunucuyu yalnız bu bilgisayara açar ve
gerçek ESP32 yerine simülatörü çalıştırır. Kapatınca her şey silinir.
"""
import os
import pathlib
import shutil
import sqlite3
import subprocess
import sys
import tempfile

KOK = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(KOK))
PORT = int(os.environ.get('PORT', 5080))
# Yalnız 127.0.0.1'de çalışan deneme kopyası için; canlı sunucuda böyle hesaplar yoktur.
HESAPLAR = {'yonetici': 'tasarimci', 'operator': 'operator', 'izleyici': 'izleyici'}
SIFRE = 'deneme123'


def main():
    from werkzeug.security import generate_password_hash
    yedekler = sorted((KOK.parent / '_yedekler').rglob('*.db'), key=lambda p: p.stat().st_mtime, reverse=True)
    yedek = next((p for p in yedekler if p.stat().st_size > 500_000), None)
    if not yedek:
        sys.exit('_yedekler klasöründe dolu bir yedek bulunamadı.')
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as klasor:
        vt_yolu = os.path.join(klasor, 'oventechiot.db')
        shutil.copy(yedek, vt_yolu)
        os.environ.update(VERI_KLASORU=klasor, PLATFORM_ADMIN_USER='platform', PLATFORM_ADMIN_PASSWORD=SIFRE)
        os.environ.pop('PLATFORM_ADMIN_KEY', None)
        from oventech import create_app
        app = create_app()
        c = sqlite3.connect(vt_yolu)
        cihaz, proje, kimlik = c.execute('SELECT id, proje_id, cihaz_kimlik FROM cihazlar ORDER BY id LIMIT 1').fetchone()
        for ad, rol in HESAPLAR.items():
            c.execute('DELETE FROM kullanicilar WHERE kullanici_adi = ?', (ad,))
            uid = c.execute('INSERT INTO kullanicilar (proje_id, kullanici_adi, sifre_hash, ad_soyad, rol) VALUES (?,?,?,?,?)',
                            (proje, ad, generate_password_hash(SIFRE), f'Deneme {ad}', rol)).lastrowid
            c.execute('INSERT OR IGNORE INTO kullanici_cihaz_erisim VALUES (?,?)', (uid, cihaz))
        c.commit()
        c.close()
        sim = subprocess.Popen([sys.executable, str(KOK / 'araclar' / 'simulator.py'), f'http://127.0.0.1:{PORT}', kimlik])
        print(f'\nhttp://localhost:{PORT}  (yedek: {yedek.name})\nHesaplar: platform, {", ".join(HESAPLAR)}  Şifre: {SIFRE}\n', flush=True)
        try:
            app.run('127.0.0.1', PORT, threaded=True)
        finally:
            sim.terminate()


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8')
    main()
