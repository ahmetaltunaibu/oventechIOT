import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from datetime import timedelta

from oventech import create_app, goc, guvenlik, vt, zaman

KIMLIK = 'test-kimlik'
_gercek_simdi = zaman.simdi_dt


class Taban(unittest.TestCase):
    kaynak_db = None

    def setUp(self):
        self.klasor = tempfile.mkdtemp()
        vt.yol = os.path.join(self.klasor, 'oventechiot.db')
        os.environ.update(PLATFORM_ADMIN_USER='yonetici', PLATFORM_ADMIN_PASSWORD='platform-sifre', PLATFORM_ADMIN_KEY='anahtar')
        guvenlik._denemeler.clear()
        self.an = _gercek_simdi()
        zaman.simdi_dt = lambda: self.an
        if self.kaynak_db:
            shutil.copy(self.kaynak_db, vt.yol)
        else:
            self.v1_kur()
        self.app = create_app()
        self.app.testing = True
        self.esp = self.app.test_client()

    def tearDown(self):
        zaman.simdi_dt = _gercek_simdi
        shutil.rmtree(self.klasor, ignore_errors=True)

    def v1_kur(self):
        """v1'in bıraktığı gibi, v2 tabloları olmayan küçük bir veritabanı."""
        import hashlib
        c = sqlite3.connect(vt.yol)
        c.executescript(goc.V1_SEMA)
        sha = lambda s: hashlib.sha256(s.encode()).hexdigest()
        c.execute("INSERT INTO projeler (id, kod, ad) VALUES (1,'a','Firma A'), (2,'b','Firma B')")
        c.executemany('INSERT INTO kullanicilar (id, proje_id, kullanici_adi, sifre_hash, ad_soyad, rol) VALUES (?,?,?,?,?,?)', [
            (1, 1, 'ali', sha('ali-sifre'), 'Ali', 'tasarimci'), (2, 1, 'oya', sha('oya-sifre'), 'Oya', 'operator'),
            (3, 1, 'izi', sha('izi-sifre'), 'İzi', 'izleyici'), (4, 2, 'can', sha('can-sifre'), 'Can', 'tasarimci')])
        c.execute("INSERT INTO cihazlar (id, proje_id, cihaz_kimlik, ad) VALUES (1,1,?,'fırın'), (2,1,'k2','ikinci'), (3,2,'k3','yabancı')", (KIMLIK,))
        c.execute('INSERT INTO kullanici_cihaz_erisim VALUES (2,1), (3,1)')
        c.executemany('INSERT INTO tagler (id, cihaz_id, ad, modbus_adres, veri_tipi, erisim, gecmis_kayit_aktif, yazilacak_deger) VALUES (?,?,?,?,?,?,?,?)', [
            (1, 1, 'SICAKLIK', '4128', 'float', 'read', 1, None), (2, 1, 'SET SICAKLIK', '4522', 'float', 'readwrite', 1, None),
            (3, 1, 'RUN BİTİ', '2052', 'bool', 'readwrite', 0, '1'), (4, 1, 'HAVA PERDESİ1', '1297', 'bool', 'readwrite', 0, None),
            (5, 1, 'PANO ACİL STOP', '1027', 'bool', 'read', 0, None), (6, 1, 'KONVEYÖR İLERİ', '1285', 'bool', 'readwrite', 0, None),
            (7, 1, 'KONVEYÖR GERİ', '1296', 'bool', 'readwrite', 0, None), (8, 1, 'SERVİS BİTİ', '2048', 'bool', 'readwrite', 0, None),
            (9, 1, 'PATLAÇ AKTİF SÜRESİ', '4504', 'int', 'readwrite', 0, None), (30, 3, 'X', '1', 'bool', 'readwrite', 0, None)])
        c.execute("INSERT INTO alarm_kurallari (id, eleman_id, cihaz_id, tag_id, tip, bool_tetik_deger, mesaj) VALUES "
                  "(1,'e1',1,5,'bool','0','PANO ACİL STOP BASILI'), (2,'e2',1,5,'bool','0','Alarm')")
        el = [{'type': 'button', 'tag_id': 3}, {'type': 'switch', 'tag_id': 4, 'gizle_tag_id': 3, 'gizle_deger': '1'},
              {'type': 'button', 'tag_id': 6, 'gizle_tag_id': 7, 'gizle_deger': '1'},
              {'type': 'button', 'tag_id': 7, 'gizle_tag_id': 6, 'gizle_deger': '1'},
              {'type': 'inputbox', 'tag_id': 9}, {'type': 'inputbox', 'tag_id': 2}]
        c.execute("INSERT INTO sayfalar (cihaz_id, ad, hedef, elementler) VALUES (1,'ana','mobil',?)", (json.dumps(el),))
        c.commit()
        c.close()

    def ilerle(self, sn):
        self.an += timedelta(seconds=sn)

    def tur(self, degerler, **ek):
        """Firmware 2.1.0'ın bir döngüsü: önce yazılacakları alır, sonra okuduğunu gönderir."""
        yaz = self.esp.get(f'/esp32/{KIMLIK}/yazilacaklar').get_json()['yazilacaklar']
        r = self.esp.post(f'/esp32/{KIMLIK}/xchange', json={'degerler': {str(k): v for k, v in degerler.items()},
                          'modbus_saglikli': True, 'modbus_hata_sayisi': 0, 'wifi_rssi': -60, **ek})
        self.assertEqual(r.status_code, 200)
        return yaz, r.get_json()

    def gir(self, ad, sifre):
        t = self.app.test_client()
        t.environ_base['HTTP_X_OVENTECH'] = '1'
        r = t.post('/api/giris', json={'kullanici': ad, 'sifre': sifre})
        return t if r.status_code == 200 else r

    def sor(self, sql, *p):
        with vt.oku() as c:
            return vt.hepsi(c, sql, *p)
