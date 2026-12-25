"""Sahadaki ESP32 (firmware 2.1.0) değiştirilemez; bu testler protokolü sabitler."""
from oventech import vt
from tests.taban import KIMLIK, Taban


class Protokol(Taban):
    def test_tag_listesi(self):
        v = self.esp.get(f'/esp32/{KIMLIK}/tagler').get_json()
        self.assertEqual(set(v), {'cihaz_id', 'cihaz_ad', 'tagler'})
        self.assertEqual(len(v['tagler']), 9)
        self.assertEqual(set(v['tagler'][0]), {'id', 'ad', 'modbus_adres', 'veri_tipi', 'erisim'})
        t = next(t for t in v['tagler'] if t['id'] == 1)
        self.assertEqual(t, {'id': 1, 'ad': 'SICAKLIK', 'modbus_adres': '4128', 'veri_tipi': 'float', 'erisim': 'read'})

    def test_xchange_yaniti(self):
        _, v = self.tur({1: '135.50', 3: '1'})
        self.assertEqual(v, {'success': True, 'islenen': 2, 'yazilacaklar': {}, 'wifi_sifirla': False})

    def test_eski_firmware_ek_alan_gondermez(self):
        r = self.esp.post(f'/esp32/{KIMLIK}/xchange', json={'degerler': {'1': '20'}})
        self.assertEqual(r.status_code, 200)

    def test_gecersiz_kimlik_404(self):
        for y in ('tagler', 'yazilacaklar', 'firmware/kontrol'):
            self.assertEqual(self.esp.get(f'/esp32/yok/{y}').status_code, 404)
        self.assertEqual(self.esp.post('/esp32/yok/xchange', json={}).status_code, 404)

    def test_bozuk_deger_ve_yabanci_tag_atlanir(self):
        _, v = self.tur({1: 'nan', 3: '1', 30: '1', 'abc': '1'})
        self.assertEqual(v['islenen'], 1)
        self.assertIsNone(self.sor('SELECT deger FROM tagler WHERE id = 30')[0]['deger'])

    def test_wifi_sifirla_tek_seferlik(self):
        with vt.yaz() as c:
            c.execute('UPDATE cihazlar SET wifi_sifirlama_istendi = 1 WHERE id = 1')
        self.assertTrue(self.tur({1: '1'})[1]['wifi_sifirla'])
        self.assertFalse(self.tur({1: '1'})[1]['wifi_sifirla'])

    def test_firmware(self):
        u = f'/esp32/{KIMLIK}/firmware/kontrol?version='
        self.assertEqual(self.esp.get(u + '2.1.0').get_json(), {'update_available': False, 'current_version': '2.1.0'})
        with vt.yaz() as c:
            c.execute("INSERT INTO firmware_dosyalari (id, proje_id, cihaz_id, dosya_adi, versiyon, boyut, md5_hash, veri, aktif) "
                      "VALUES (5,1,1,'a.bin','2.1.0',3,'m',X'010203',1)")
        self.assertFalse(self.esp.get(u + '2.1.0').get_json()['update_available'])
        v = self.esp.get(u + '2.0.0', headers={'X-Forwarded-Proto': 'https'}).get_json()
        self.assertEqual(v['firmware_url'], f'https://localhost/esp32/{KIMLIK}/firmware/indir/5')
        self.assertEqual(v['firmware_id'], 5)
        self.assertEqual(self.esp.get(f'/esp32/{KIMLIK}/firmware/indir/5').data, b'\x01\x02\x03')
        self.assertEqual(self.esp.get('/esp32/k3/firmware/indir/5').status_code, 404)
        self.assertEqual(self.esp.post(f'/esp32/{KIMLIK}/firmware/basarili', json={'firmware_id': 5}).get_json(), {'success': True})


class Komut(Taban):
    def yaz(self, t, tag, deger):
        return t.post('/api/m/1/yaz', json={'tag': tag, 'deger': deger})

    def durum(self):
        return self.sor('SELECT durum FROM v2_komutlar ORDER BY id DESC LIMIT 1')[0]['durum']

    def test_eski_bekleyen_yazma_uygulanmaz(self):
        self.assertEqual(self.tur({3: '0'})[0], {})

    def test_bir_kez_verilir_ve_iki_okumayla_dogrulanir(self):
        self.tur({3: '0'})
        t = self.gir('oya', 'oya-sifre')
        self.assertEqual(self.yaz(t, 3, 1).status_code, 200)
        self.ilerle(5)
        self.assertEqual(self.tur({3: '1'})[0], {'3': '1'})
        self.assertEqual(self.durum(), 'gonderildi')
        self.ilerle(5)
        self.assertEqual(self.tur({3: '1'})[0], {})
        self.assertEqual(self.durum(), 'dogrulandi')

    def test_plc_geri_cevirirse_dogrulanmaz(self):
        self.tur({3: '0'})
        self.yaz(self.gir('oya', 'oya-sifre'), 3, 1)
        for d in ('1', '0', '0', '0', '0', '0', '0'):
            self.ilerle(5)
            self.tur({3: d})
        self.assertEqual(self.durum(), 'dogrulanmadi')

    def test_ulasmayan_komut_sonradan_calismaz(self):
        self.tur({3: '0'})
        self.yaz(self.gir('oya', 'oya-sifre'), 3, 1)
        self.ilerle(3600)
        self.assertEqual(self.tur({3: '0'})[0], {})
        self.assertEqual(self.durum(), 'ulasmadi')

    def test_cevrimdisi_reddedilir(self):
        self.tur({3: '0'})
        self.ilerle(120)
        self.assertEqual(self.yaz(self.gir('oya', 'oya-sifre'), 3, 1).status_code, 409)

    def test_sinir_ve_tip(self):
        self.tur({2: '180.00'})
        t = self.gir('oya', 'oya-sifre')
        for tag, deger in ((2, 900), (2, 'abc'), (2, 'nan'), (3, 5), (9, 1.5), (1, 20), (30, 1)):
            self.assertEqual(self.yaz(t, tag, deger).status_code, 409, (tag, deger))
        self.assertEqual(self.yaz(t, 2, '185,5').get_json()['komut']['deger'], '185.50')

    def test_kilitler(self):
        t = self.gir('oya', 'oya-sifre')
        self.tur({3: '1', 4: '1', 6: '1', 7: '0'})
        self.assertEqual(self.yaz(t, 4, 0).status_code, 409)   # fırın çalışırken hava perdesi
        self.assertEqual(self.yaz(t, 7, 1).status_code, 409)   # ileri giderken geri
        self.assertEqual(self.yaz(t, 6, 0).status_code, 200)   # durdurmak her zaman serbest
        self.tur({3: '0', 4: '1', 6: '0', 7: '0'})
        self.assertEqual(self.yaz(t, 4, 0).status_code, 200)

    def test_kilit_teslimde_yeniden_denetlenir(self):
        t = self.gir('oya', 'oya-sifre')
        self.tur({3: '0', 4: '1'})
        self.assertEqual(self.yaz(t, 4, 0).status_code, 200)
        with vt.yaz() as c:
            c.execute("UPDATE tagler SET deger = '1' WHERE id = 3")
        self.assertEqual(self.tur({3: '1', 4: '1'})[0], {})
        self.assertEqual(self.durum(), 'reddedildi')

    def test_izleyici_yazamaz(self):
        self.tur({3: '0'})
        self.assertEqual(self.yaz(self.gir('izi', 'izi-sifre'), 3, 1).status_code, 403)


class Motor(Taban):
    def test_alarm_acilir_kapanir_tekrarlamaz(self):
        self.tur({5: '1'})
        self.tur({5: '0'})
        self.tur({5: '0'})
        a = self.sor('SELECT * FROM alarm_kayitlari')
        self.assertEqual(len(a), 1)  # isimsiz ikiz kural geçişte kapatıldı
        self.ilerle(10)
        self.tur({5: '1'})
        self.assertIsNotNone(self.sor('SELECT * FROM alarm_kayitlari')[0]['giderilme_zamani'])

    def test_gecikme_ve_histerezis(self):
        with vt.yaz() as c:
            c.execute("INSERT INTO alarm_kurallari (eleman_id, cihaz_id, tag_id, tip, karsilastirma, esik_deger, mesaj, gecikme_sn, histerezis) "
                      "VALUES ('x',1,1,'esik','>',200,'Sıcak',10,5)")
        sayac = lambda: self.sor("SELECT COUNT(*) AS n, SUM(giderilme_zamani IS NULL) AS acik FROM alarm_kayitlari")[0]
        self.tur({1: '201'})
        self.ilerle(5)
        self.tur({1: '201'})
        self.assertEqual(sayac()['n'], 0)
        self.ilerle(5)
        self.tur({1: '201'})
        self.assertEqual(sayac()['n'], 1)
        self.tur({1: '197'})
        self.assertEqual(sayac()['acik'], 1)
        self.tur({1: '194'})
        self.assertEqual(sayac()['acik'], 0)

    def test_calisma_suresi_kopuklugu_saymaz(self):
        self.an = self.an.replace(hour=10, minute=0, second=0)
        self.tur({3: '1'})
        for _ in range(12):
            self.ilerle(5)
            self.tur({3: '1'})
        self.ilerle(3600)
        self.esp.get(f'/esp32/{KIMLIK}/tagler')  # yeniden bağlanınca firmware önce tag listesini isteyebilir
        self.tur({3: '1'})
        self.ilerle(30)
        self.tur({3: '0'})
        r = self.gir('ali', 'ali-sifre').get('/api/m/1/rapor').get_json()
        firin = next(s for s in r['calisma'] if s['ad'] == 'Fırın')
        self.assertEqual(firin['sure'], 90)
        self.assertEqual(len(r['kopmalar']), 1)

    def test_gecmis_ve_saatlik_ozet(self):
        self.an = self.an.replace(hour=9, minute=59, second=0)
        for d in ('100', '110', '120', '130'):
            self.tur({1: d})
            self.ilerle(20)
        self.assertEqual(len(self.sor('SELECT * FROM tag_deger_gecmis WHERE tag_id = 1')), 4)
        o = self.sor('SELECT * FROM tag_deger_gecmis_saatlik WHERE tag_id = 1')
        self.assertEqual((o[0]['ort_deger'], o[0]['min_deger'], o[0]['maks_deger']), (110, 100, 120))
        r = self.gir('oya', 'oya-sifre').get('/api/m/1/gecmis?tagler=1&sure=3600').get_json()
        self.assertEqual([n[1] for n in r['seriler']['1']], [100, 110, 120, 130])
