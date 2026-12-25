"""Gerçek bir v1 yedeği varsa geçişi onunla dener: OVENTECH_YEDEK=<dosya.db>"""
import json
import os
import unittest

from tests.taban import Taban

YEDEK = os.environ.get('OVENTECH_YEDEK')


@unittest.skipUnless(YEDEK, 'OVENTECH_YEDEK verilmedi')
class GercekYedek(Taban):
    kaynak_db = YEDEK

    def test_gecis(self):
        import sqlite3
        v1 = sqlite3.connect(f'file:{YEDEK}?mode=ro&immutable=1', uri=True)
        for tablo in ('projeler', 'cihazlar', 'tagler', 'kullanicilar', 'sayfalar', 'alarm_kayitlari', 'tag_deger_gecmis', 'medya'):
            self.assertEqual(v1.execute(f'SELECT COUNT(*) FROM {tablo}').fetchone()[0],
                             self.sor(f'SELECT COUNT(*) AS n FROM {tablo}')[0]['n'], tablo)
        kolon = 'id, ad, modbus_adres, veri_tipi, erisim'
        for kimlik, cid in v1.execute('SELECT cihaz_kimlik, id FROM cihazlar').fetchall():
            yeni = self.esp.get(f'/esp32/{kimlik}/tagler').get_json()['tagler']
            eski = v1.execute(f'SELECT {kolon} FROM tagler WHERE cihaz_id = ? ORDER BY ad', (cid,)).fetchall()
            self.assertEqual([tuple(t[k.strip()] for k in kolon.split(',')) for t in yeni], eski)
        print(json.dumps(json.loads(self.sor('SELECT icerik FROM v2_paneller')[0]['icerik']), ensure_ascii=True)[:3000])
        print([(k['tag_id'], k['yazilan'], k['kosul_tag_id'], ascii(k['mesaj'])) for k in self.sor('SELECT * FROM v2_kilitler')])
