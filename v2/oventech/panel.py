"""Makinenin tag listesinden kullanılabilir bir kumanda paneli üretir."""
import json
import re

from . import vt, zaman

OGE_TIPLERI = {'firin', 'sema', 'anahtar', 'yon', 'ayar', 'deger', 'durum', 'koruma', 'grafik', 'not'}
_ASCII = str.maketrans('çğıöşüâî', 'cgiosuai')
_DUZELT = {'silklon': 'siklon', 'brulör': 'brülör', 'acilstop': 'acil stop', 'anafan': 'ana fan', 'biti': '', 'run': 'fırın çalışma'}


def kucuk(s):
    return s.replace('İ', 'i').replace('I', 'ı').lower()


def sade(s):
    return kucuk(s).translate(_ASCII)


def guzel_ad(ad):
    kelimeler = re.sub(r'(\D)(\d)$', r'\1 \2', kucuk(ad)).split()
    s = ' '.join(k for k in (_DUZELT.get(k, k) for k in kelimeler) if k) or kucuk(ad)
    ilk = {'i': 'İ', 'ı': 'I'}.get(s[0], s[0].upper())
    return ilk + s[1:]


def karsit_mi(a, b):
    a, b = sade(a), sade(b)
    for x, y in (('ileri', 'geri'), ('yukari', 'asagi'), ('sag', 'sol')):
        if (x in a and y in b and a.replace(x, '') == b.replace(y, '')) or \
                (y in a and x in b and a.replace(y, '') == b.replace(x, '')):
            return True
    return False


def tag_onerisi(t):
    ad, tip = sade(t['ad']), t['veri_tipi']
    o = {'gorunen_ad': guzel_ad(t['ad']), 'birim': None, 'ondalik': None, 'min_deger': None, 'maks_deger': None}
    if tip == 'bool':
        return o
    o['ondalik'] = 1 if tip == 'float' else 0
    yazilir = t['erisim'] in ('write', 'readwrite')
    if 'sicaklik' in ad or 'isi' in ad.split():
        o['birim'] = '°C'
        if yazilir:
            o['min_deger'], o['maks_deger'] = (0, 50) if 'histerisis' in ad or 'histerezis' in ad else (0, 300)
    elif 'sure' in ad:
        o['birim'] = 'sn/10'
        if yazilir:
            o['min_deger'], o['maks_deger'] = 0, 32000
    elif 'basinc' in ad:
        o['birim'] = 'bar'
    elif 'nem' in ad.split():
        o['birim'] = '%'
    elif 'hiz' in ad.split():
        o['birim'] = '%'
    return o


def ikon_bul(ad):
    a = sade(ad)
    for ikon, parcalar in (('lamba', ('lamba', 'aydinlatma', 'isik')), ('perde', ('hava perdesi', 'perde')),
                           ('siklon', ('siklon', 'silklon')), ('patlac', ('patlac', 'puls')),
                           ('kabin', ('kabin',)), ('alev', ('brulor', 'alev', 'yakici')),
                           ('konveyor', ('konveyor', 'zincir', 'bant', 'tahrik')), ('fan', ('fan', 'aspirator')),
                           ('pompa', ('pompa',)), ('vana', ('vana', 'valf')), ('motor', ('motor',))):
        if any(p in a for p in parcalar):
            return ikon
    return 'guc'


def uret(c, cihaz):
    cid = cihaz['id']
    tagler = vt.hepsi(c, 'SELECT * FROM tagler WHERE cihaz_id = ? ORDER BY id', cid)
    # v1 sayfalarında kumanda edilmeyen yazılabilir tag'ler (ör. servis bitleri) panele konmaz.
    v1_kullanilan = set()
    v1_var = False
    for s in c.execute('SELECT elementler FROM sayfalar WHERE cihaz_id = ?', (cid,)).fetchall():
        for el in json.loads(s['elementler'] or '[]'):
            v1_var = True
            v1_kullanilan.add(el.get('tag_id'))
    alarmli = {r[0] for r in c.execute('SELECT DISTINCT tag_id FROM alarm_kurallari WHERE cihaz_id = ? AND aktif = 1', (cid,))}

    def goster(t):
        return not v1_var or t['id'] in v1_kullanilan

    boollar = [t for t in tagler if t['veri_tipi'] == 'bool']
    sayilar = [t for t in tagler if t['veri_tipi'] != 'bool']
    yazilir = lambda t: t['erisim'] in ('write', 'readwrite')
    ad = lambda t: sade(t['ad'])
    bul = lambda liste, *p: next((t for t in liste if all(x in ad(t) for x in p)), None)
    tid = lambda t: t['id'] if t else None

    pv = next((t for t in sayilar if 'sicaklik' in ad(t) and not yazilir(t)), None)
    sv = next((t for t in sayilar if yazilir(t) and 'set' in ad(t).split() and 'sicaklik' in ad(t)), None)
    calis = next((t for t in boollar if yazilir(t) and goster(t) and
                  ({'run', 'calis', 'start'} & set(ad(t).split()))), None)
    brulor = bul([t for t in boollar if not yazilir(t)], 'brulor', 'calis')
    alt = next((t for t in sayilar if yazilir(t) and 'alt' in ad(t).split() and 'hister' in ad(t)), None)
    ust = next((t for t in sayilar if yazilir(t) and 'ust' in ad(t).split() and 'hister' in ad(t)), None)

    kullanilan, bolumler = set(), []
    if pv:
        kullanilan |= {tid(x) for x in (pv, sv, calis, brulor) if x}
        ust_bolum = [{'tip': 'firin', 'gen': 5, 'baslik': 'Fırın sıcaklığı', 'pv': tid(pv), 'sv': tid(sv),
                      'calis': tid(calis), 'brulor': tid(brulor), 'alt': tid(alt), 'ust': tid(ust), 'olcek_maks': 300},
                     {'tip': 'grafik', 'gen': 7, 'baslik': 'Son 3 saat', 'tagler': [x for x in (tid(pv), tid(sv)) if x],
                      'sure': 10800}]
        bolumler.append({'baslik': '', 'ogeler': ust_bolum})

    ekipman = [t for t in boollar if yazilir(t) and goster(t) and t['id'] not in kullanilan]
    ogeler, ciftler = [], {}
    for t in ekipman:
        es = next((d for d in ekipman if d['id'] != t['id'] and karsit_mi(t['ad'], d['ad'])), None)
        if es:
            if es['id'] not in ciftler:
                ileri, geri = (t, es) if any(x in ad(t) for x in ('ileri', 'yukari', 'sag')) else (es, t)
                kok = re.sub(r'\b(ileri|yukarı|sağ)\b', '', kucuk(ileri['ad'])).strip()
                ogeler.append({'tip': 'yon', 'gen': 6, 'baslik': guzel_ad(kok or 'Hareket'), 'ileri': ileri['id'],
                               'geri': geri['id'], 'ikon': ikon_bul(kok)})
            ciftler[t['id']] = True
        else:
            ogeler.append({'tip': 'anahtar', 'gen': 3, 'baslik': t['gorunen_ad'] or guzel_ad(t['ad']),
                           'tag': t['id'], 'ikon': ikon_bul(t['ad'])})
    if ogeler:
        ogeler.sort(key=lambda o: o['tip'] == 'yon')
        bolumler.append({'baslik': 'Ekipman kumandası', 'ogeler': ogeler})

    if pv and ogeler:
        e = lambda *p: tid(bul(ekipman, *p))
        yon = next((o for o in ogeler if o['tip'] == 'yon'), {})
        bolumler.insert(1, {'baslik': '', 'ogeler': [
            {'tip': 'sema', 'gen': 7, 'baslik': 'Hat görünümü', 'pv': tid(pv), 'sv': tid(sv), 'calis': tid(calis),
             'brulor': tid(brulor), 'perde1': e('perde', '1'), 'perde2': e('perde', '2'), 'ileri': yon.get('ileri'),
             'geri': yon.get('geri'), 'siklon': e('lklon') or e('siklon'), 'patlac': e('patlac'),
             'kabin': e('kabin'), 'lamba': e('lamba')},
            {'tip': 'koruma', 'gen': 5, 'baslik': 'Koruma zinciri'}]})
    elif alarmli:
        bolumler.append({'baslik': '', 'ogeler': [{'tip': 'koruma', 'gen': 12, 'baslik': 'Koruma zinciri'}]})

    ayarlar = [t for t in sayilar if yazilir(t) and goster(t) and t['id'] not in kullanilan]
    if ayarlar:
        bolumler.append({'baslik': 'Proses ayarları', 'ogeler': [
            {'tip': 'ayar', 'gen': 3, 'baslik': t['gorunen_ad'] or guzel_ad(t['ad']), 'tag': t['id']} for t in ayarlar]})
    kalan = [t for t in tagler if not yazilir(t) and t['id'] not in kullanilan and t['id'] not in alarmli]
    if kalan:
        bolumler.append({'baslik': 'İzlenen değerler', 'ogeler': [
            {'tip': 'durum' if t['veri_tipi'] == 'bool' else 'deger', 'gen': 3,
             'baslik': t['gorunen_ad'] or guzel_ad(t['ad']), 'tag': t['id']} for t in kalan]})
    return {'bolumler': bolumler}


def temizle(icerik, tag_idleri):
    """Tarayıcıdan gelen paneli doğrular; tanınmayan tip/alan ve yabancı tag'leri atar."""
    if not isinstance(icerik, dict) or not isinstance(icerik.get('bolumler'), list):
        raise ValueError('Panel biçimi geçersiz.')
    tag_alanlari = ('pv', 'sv', 'calis', 'brulor', 'alt', 'ust', 'ileri', 'geri', 'tag', 'perde1', 'perde2',
                    'siklon', 'patlac', 'kabin', 'lamba')
    metinler = {'baslik': 60, 'ikon': 20, 'acik': 24, 'kapali': 24, 'metin': 600, 'saglam': 1}
    sonuc = []
    for b in icerik['bolumler'][:20]:
        ogeler = []
        for o in (b.get('ogeler') or [])[:60]:
            if not isinstance(o, dict) or o.get('tip') not in OGE_TIPLERI:
                continue
            y = {'tip': o['tip'], 'gen': max(2, min(12, int(o.get('gen') or 3)))}
            for k, uzunluk in metinler.items():
                if isinstance(o.get(k), str) and o[k].strip():
                    y[k] = o[k].strip()[:uzunluk]
            for k in tag_alanlari:
                if o.get(k) in tag_idleri:
                    y[k] = o[k]
            if isinstance(o.get('tagler'), list):
                y['tagler'] = [t for t in o['tagler'] if t in tag_idleri][:6]
            if o.get('sure'):
                y['sure'] = max(900, min(604800, int(o['sure'])))
            if o.get('olcek_maks'):
                y['olcek_maks'] = max(10, min(2000, float(o['olcek_maks'])))
            if o.get('onay'):
                y['onay'] = True
            ogeler.append(y)
        sonuc.append({'baslik': str(b.get('baslik') or '')[:60], 'ogeler': ogeler})
    return {'bolumler': sonuc}


def kaydet(c, cihaz_id, icerik, kim):
    c.execute('''INSERT INTO v2_paneller (cihaz_id, icerik, surum, guncelleyen, guncelleme) VALUES (?,?,1,?,?)
                 ON CONFLICT(cihaz_id) DO UPDATE SET icerik = excluded.icerik, surum = surum + 1,
                 guncelleyen = excluded.guncelleyen, guncelleme = excluded.guncelleme''',
              (cihaz_id, json.dumps(icerik, ensure_ascii=False), kim, zaman.simdi()))


def getir(c, cihaz):
    p = vt.tek(c, 'SELECT * FROM v2_paneller WHERE cihaz_id = ?', cihaz['id'])
    if p:
        return json.loads(p['icerik']), p['surum']
    return uret(c, cihaz), 0
