"""Sahadaki ESP32'nin yerine geçen sahte cihaz; yalnız yerel denemeler için.

    python araclar/simulator.py http://localhost:5080 <cihaz_kimlik>

Firmware 2.1.0 ile aynı sırayı izler: yazılacakları al, uygula, oku, gönder.
"""
import json
import math
import random
import sys
import time
import urllib.request

adres, kimlik = sys.argv[1].rstrip('/'), sys.argv[2]
if not adres.startswith(('http://localhost', 'http://127.0.0.1')):
    sys.exit('Simülatör yalnız yerel sunucuya bağlanır; canlı makinenin verisini bozmasın.')


def iste(yol, veri=None):
    r = urllib.request.Request(f'{adres}/esp32/{kimlik}{yol}', json.dumps(veri).encode() if veri is not None else None,
                               {'Content-Type': 'application/json'})
    with urllib.request.urlopen(r, timeout=15) as y:
        return json.load(y)


for _ in range(20):
    try:
        tagler = {t['id']: t for t in iste('/tagler')['tagler']}
        break
    except OSError:
        time.sleep(1)
else:
    sys.exit('Sunucuya ulaşılamadı.')
ad = {t['ad']: i for i, t in tagler.items()}
deger = {i: 0.0 for i in tagler}
for isim, v in {'SICAKLIK': 168, 'SET SICAKLIK': 200, 'RUN BİTİ': 1, 'HAVA PERDESİ1': 1, 'HAVA PERDESİ2': 1, 'LAMBA': 1,
                'KONVEYÖR İLERİ': 1, 'SİLKLON FAN': 1, 'FAZ SIRASI RÖLESİ ALARM': 1, 'PANO ACİL STOP': 1, 'MANUEL KABİN ACİL STOP': 1,
                'ALT HİSTERİSİS SICAKLIK': 10, 'ÜST HİSTERİSİS SICAKLIK': 10, 'PATLAÇ AKTİF SÜRESİ': 10, 'PATLAÇ PASİF SÜRESİ': 2500}.items():
    if isim in ad:
        deger[ad[isim]] = v
al = lambda isim: deger.get(ad.get(isim), 0)
isitiyor = True
basla = time.time()
while True:
    try:
        for i, v in iste('/yazilacaklar')['yazilacaklar'].items():
            deger[int(i)] = float(v)
            print('yazildi', i, v, flush=True)
        t, s = al('SICAKLIK'), al('SET SICAKLIK')
        isitiyor = bool(al('RUN BİTİ')) and (t < s - al('ALT HİSTERİSİS SICAKLIK') or (isitiyor and t < s + al('ÜST HİSTERİSİS SICAKLIK') / 3))
        deger[ad['SICAKLIK']] = max(20, t + (0.55 if isitiyor else -0.12 - (t - 20) * 0.0006) + random.uniform(-.15, .15))
        ariza = 90 < (time.time() - basla) % 480 < 170  # alarm akışı görülsün diye arada bir brülör arızası
        deger[ad['BRULÖR ALARM']] = int(ariza)
        deger[ad['BRULÖR ÇALIŞIYOR']] = int(isitiyor and not ariza)
        govde = {'degerler': {str(i): (str(int(v)) if tagler[i]['veri_tipi'] != 'float' else f'{v:.2f}') for i, v in deger.items()},
                 'modbus_saglikli': True, 'modbus_hata_sayisi': 0, 'wifi_rssi': int(-63 + 4 * math.sin(time.time() / 40))}
        for i, v in iste('/xchange', govde)['yazilacaklar'].items():
            deger[int(i)] = float(v)
    except OSError as e:
        print('baglanti:', e, flush=True)
    time.sleep(5)
