import io
import json

from oventech import vt
from tests.taban import KIMLIK, Taban


class Yetki(Taban):
    def test_giris_ve_sifre_yukseltme(self):
        self.assertEqual(self.gir('ali', 'yanlis').status_code, 401)
        t = self.gir('ali', 'ali-sifre')
        self.assertTrue(self.sor('SELECT sifre_hash FROM kullanicilar WHERE id = 1')[0]['sifre_hash'].startswith('scrypt'))
        self.assertEqual(t.get('/api/oturum').get_json()['kullanici']['ad_soyad'], 'Ali')
        self.assertEqual(self.gir('ali', 'ali-sifre').get('/api/oturum').status_code, 200)

    def test_deneme_siniri(self):
        for _ in range(8):
            self.gir('ali', 'x')
        self.assertEqual(self.gir('ali', 'ali-sifre').status_code, 429)

    def test_oturumsuz_ve_csrf(self):
        self.assertEqual(self.esp.get('/api/genel').status_code, 401)
        self.assertEqual(self.esp.post('/api/giris', json={}).status_code, 403)

    def test_firma_izolasyonu(self):
        can = self.gir('can', 'can-sifre')
        for y in ('canli', 'panel', 'gecmis?tagler=1', 'alarmlar', 'rapor', 'gunluk', 'ayar', 'gecmis.csv?tagler=1'):
            self.assertEqual(can.get(f'/api/m/1/{y}').status_code, 404, y)
        self.assertEqual(can.post('/api/m/1/yaz', json={'tag': 3, 'deger': 1}).status_code, 404)
        self.assertEqual(can.delete('/api/kullanici/1').status_code, 404)
        self.assertEqual(can.put('/api/kullanici/1', json={'rol': 'operator', 'ad_soyad': 'x'}).status_code, 404)
        ali = self.gir('ali', 'ali-sifre')
        self.assertEqual(ali.delete('/api/m/1/tag/30').status_code, 404)

    def test_operator_yalniz_verilen_makineyi_gorur(self):
        oya = self.gir('oya', 'oya-sifre')
        self.assertEqual([m['id'] for m in oya.get('/api/oturum').get_json()['makineler']], [1])
        self.assertEqual(oya.get('/api/m/2/canli').status_code, 404)
        self.assertEqual(oya.get('/api/m/1/ayar').status_code, 403)
        self.assertEqual(oya.put('/api/m/1/panel', json={}).status_code, 403)

    def test_sifre_degisince_oturum_duser(self):
        ali, oya = self.gir('ali', 'ali-sifre'), self.gir('oya', 'oya-sifre')
        self.assertEqual(ali.put('/api/kullanici/2', json={'rol': 'operator', 'ad_soyad': 'Oya', 'sifre': 'yeni-sifre', 'makineler': [1]}).status_code, 200)
        self.assertEqual(oya.get('/api/oturum').status_code, 401)

    def test_yonetici_kendini_kilitleyemez(self):
        ali = self.gir('ali', 'ali-sifre')
        self.assertEqual(ali.put('/api/kullanici/1', json={'rol': 'operator', 'ad_soyad': 'Ali'}).status_code, 400)
        self.assertEqual(ali.delete('/api/kullanici/1').status_code, 400)


class Yonetim(Taban):
    def test_panel(self):
        ali = self.gir('ali', 'ali-sifre')
        p = ali.get('/api/m/1/panel').get_json()
        metin = json.dumps(p['panel'])
        self.assertIn('"tip": "firin"', metin)
        ogeler = [o for b in p['panel']['bolumler'] for o in b['ogeler']]
        self.assertFalse(any(o.get('tag') == 8 for o in ogeler))  # v1'de kullanılmayan servis biti kumandaya konmaz
        self.assertEqual(sum(o['tip'] == 'yon' for o in ogeler), 1)
        yeni = {'bolumler': [{'baslik': 'A', 'ogeler': [{'tip': 'anahtar', 'tag': 4, 'gen': 3}, {'tip': 'anahtar', 'tag': 30},
                                                       {'tip': 'zararli'}]}]}
        self.assertEqual(ali.put('/api/m/1/panel', json={'panel': yeni, 'surum': p['surum']}).status_code, 200)
        self.assertEqual(ali.put('/api/m/1/panel', json={'panel': yeni, 'surum': p['surum']}).status_code, 409)
        o = ali.get('/api/m/1/panel').get_json()['panel']['bolumler'][0]['ogeler']
        self.assertEqual(o, [{'tip': 'anahtar', 'gen': 3, 'tag': 4}, {'tip': 'anahtar', 'gen': 3}])

    def test_tag_adresi_ve_sinir(self):
        ali = self.gir('ali', 'ali-sifre')
        d = {'ad': 'YENİ', 'veri_tipi': 'bool', 'erisim': 'read', 'dogal_adres': 'x21'}
        self.assertEqual(ali.post('/api/m/1/tag', json=d).status_code, 400)
        ali.put('/api/m/1', json={'ad': 'fırın', 'plc_profil_id': 1})
        tid = ali.post('/api/m/1/tag', json=d).get_json()['id']
        self.assertEqual(self.sor('SELECT modbus_adres FROM tagler WHERE id = ?', tid)[0]['modbus_adres'], '1042')
        for i in range(30):
            ali.post('/api/m/1/tag', json={'ad': f'T{i}', 'veri_tipi': 'bool', 'erisim': 'read', 'modbus_adres': i})
        self.assertEqual(ali.post('/api/m/1/tag', json={'ad': 'fazla', 'veri_tipi': 'bool', 'erisim': 'read', 'modbus_adres': 1}).status_code, 400)

    def test_makine_kopyala(self):
        ali = self.gir('ali', 'ali-sifre')
        yeni = ali.post('/api/makine', json={'ad': 'Kopya', 'kaynak': 1}).get_json()
        p = ali.get(f"/api/m/{yeni['id']}/panel").get_json()
        kendi = {t['id'] for t in p['tagler']}
        for o in (o for b in p['panel']['bolumler'] for o in b['ogeler']):
            for a in ('tag', 'pv', 'sv', 'calis', 'ileri', 'geri'):
                if o.get(a):
                    self.assertIn(o[a], kendi)
        self.assertEqual(len(kendi), 9)
        self.assertNotEqual(yeni['cihaz_kimlik'], KIMLIK)

    def test_firmware_pasif_yuklenir(self):
        ali = self.gir('ali', 'ali-sifre')
        d = {'dosya': (io.BytesIO(b'\xe9' + b'0' * 2000), 'a.bin'), 'versiyon': '9.0.0'}
        self.assertEqual(ali.post('/api/m/1/firmware', data=d).status_code, 200)
        self.assertFalse(self.esp.get(f'/esp32/{KIMLIK}/firmware/kontrol?version=2.1.0').get_json()['update_available'])
        self.assertEqual(ali.put('/api/m/1/firmware/1', json={'aktif': True}).status_code, 400)

    def test_yedek(self):
        self.assertEqual(self.esp.get('/yedek/indir').status_code, 401)
        self.assertEqual(self.gir('ali', 'ali-sifre').get('/yedek/indir').status_code, 401)
        a = {'X-Platform-Key': 'anahtar'}
        veri = self.esp.get('/yedek/indir', headers=a).data
        self.assertTrue(veri.startswith(b'SQLite format 3'))
        with vt.yaz() as c:
            c.execute('DELETE FROM projeler')
        self.assertEqual(self.esp.post('/yedek/yukle', headers=a, data={'dosya': (io.BytesIO(b'bozuk' * 500), 'x.db')}).status_code, 400)
        self.assertEqual(self.esp.post('/yedek/yukle', headers=a, data={'dosya': (io.BytesIO(veri), 'x.db')}).status_code, 200)
        self.assertEqual(len(self.sor('SELECT * FROM projeler')), 2)

    def test_platform(self):
        y = self.gir('yonetici', 'platform-sifre')
        self.assertEqual(len(y.get('/api/genel').get_json()['makineler']), 3)
        pid = y.post('/api/proje', json={'kod': 'c', 'ad': 'Firma C'}).get_json()['id']
        self.assertEqual(y.post('/api/makine', json={'proje_id': pid, 'ad': 'C1', 'kaynak': 1}).status_code, 200)
        self.assertEqual(y.post('/api/kullanici', json={'proje_id': pid, 'kullanici_adi': 'cem', 'ad_soyad': 'Cem', 'sifre': '123456', 'rol': 'operator'}).status_code, 200)
        self.assertEqual(y.delete(f'/api/proje/{pid}', json={'onay': 'c'}).status_code, 200)
        self.assertEqual(self.gir('ali', 'ali-sifre').get('/api/projeler').status_code, 403)

    def test_musteri_kopyala(self):
        y = self.gir('yonetici', 'platform-sifre')
        pid = y.post('/api/proje', json={'kod': 'yeni', 'ad': 'Yeni Firma', 'kaynak': 1}).get_json()['id']
        ms = self.sor('SELECT * FROM cihazlar WHERE proje_id = ? ORDER BY id', pid)
        self.assertEqual([m['ad'] for m in ms], ['fırın', 'ikinci'])
        self.assertFalse({m['cihaz_kimlik'] for m in ms} & {KIMLIK, 'k2'})
        say = lambda t, m: self.sor(f'SELECT COUNT(*) AS n FROM {t} WHERE cihaz_id = ?', m)[0]['n']
        self.assertEqual(say('tagler', ms[0]['id']), say('tagler', 1))
        self.assertEqual(say('v2_kilitler', ms[0]['id']), say('v2_kilitler', 1))
        self.assertEqual(self.sor('SELECT COUNT(*) AS n FROM tagler WHERE cihaz_id = ? AND yazilacak_deger IS NOT NULL', ms[0]['id'])[0]['n'], 0)
        self.assertEqual(self.sor('SELECT COUNT(*) AS n FROM kullanicilar WHERE proje_id = ?', pid)[0]['n'], 0)
        # Yarım kalan kopya iz bırakmaz.
        self.assertEqual(y.post('/api/proje', json={'kod': 'olmaz', 'ad': 'Olmaz', 'kaynak': 999}).status_code, 404)
        self.assertEqual(self.sor("SELECT COUNT(*) AS n FROM projeler WHERE kod = 'olmaz'")[0]['n'], 0)

    def test_plc_profilleri(self):
        ali = self.gir('ali', 'ali-sifre')
        self.assertEqual(ali.get('/api/plc-profilleri').status_code, 403)
        self.assertEqual(ali.post('/api/plc-profil', json={'ad': 'x'}).status_code, 403)
        y = self.gir('yonetici', 'platform-sifre')
        delta = y.get('/api/plc-profilleri').get_json()['profiller'][0]
        self.assertEqual(ali.put('/api/m/1', json={'ad': 'fırın', 'plc_profil_id': delta['id']}).status_code, 200)
        tag = {'ad': 'YENİ', 'dogal_adres': 'X21', 'veri_tipi': 'bool', 'erisim': 'read'}
        self.assertEqual(ali.post('/api/m/1/tag', json=tag).status_code, 200)
        delta = y.get('/api/plc-profilleri').get_json()['profiller'][0]
        x = next(b for b in delta['bolgeler'] if b['onek'] == 'X')
        self.assertEqual((delta['makine'], x['tag']), (1, 1))
        yol = f"/api/plc-profil/{delta['id']}"
        # Kullanılan kural ve profil bozulamaz, yalnız notu değişir.
        self.assertEqual(y.put(f"{yol}/bolge/{x['id']}", json={**x, 'adres_tabani': 5}).status_code, 400)
        self.assertEqual(y.delete(f"{yol}/bolge/{x['id']}").status_code, 400)
        self.assertEqual(y.delete(yol).status_code, 400)
        self.assertEqual(y.put(f"{yol}/bolge/{x['id']}", json={**x, 'guven_notu': 'tamam'}).status_code, 200)
        self.assertEqual(self.sor("SELECT modbus_adres FROM tagler WHERE ad = 'YENİ'")[0]['modbus_adres'], '1042')
        # Yeni profil
        pid = y.post('/api/plc-profil', json={'marka': 'Deneme', 'ad': 'Deneme PLC'}).get_json()['id']
        kural = {'onek': 'mw', 'adres_tabani': '100', 'sayi_sistemi': 'onluk', 'modbus_fonksiyon': 'holding_register', 'varsayilan_veri_tipi': 'int'}
        self.assertEqual(y.post(f'/api/plc-profil/{pid}/bolge', json=kural).status_code, 200)
        self.assertEqual(y.post(f'/api/plc-profil/{pid}/bolge', json=kural).status_code, 400)
        self.assertEqual(y.post(f'/api/plc-profil/{pid}/bolge', json={**kural, 'onek': 'D1'}).status_code, 400)
        self.assertEqual(y.post('/api/plc-profil', json={'ad': 'Deneme PLC'}).status_code, 400)
        self.assertEqual(y.delete(f'/api/plc-profil/{pid}').status_code, 200)
        self.assertEqual(self.sor('SELECT COUNT(*) AS n FROM plc_profil_bolgeleri WHERE profil_id = ?', pid)[0]['n'], 0)
