from datetime import timedelta

from . import panel, vt, zaman

HEDEF_NOKTA = 700


def acik_araliklar(c, tag_id, bas, son):
    """Bool tag'in 1 olduğu zaman aralıkları. Süren aralık, cihazın son görüldüğü ana kadar sayılır."""
    gorulme = vt.deger(c, 'SELECT c.son_gorulme FROM cihazlar c JOIN tagler t ON t.cihaz_id = c.id WHERE t.id = ?', tag_id)
    cikti = []
    for r in vt.hepsi(c, '''SELECT bas, son FROM v2_durumlar WHERE tag_id = ? AND deger = '1' AND bas < ?
                            AND COALESCE(son, '9') > ? ORDER BY bas''', tag_id, son, bas):
        a, b = max(r['bas'], bas), min(r['son'] or gorulme or r['bas'], son)
        if b > a:
            cikti.append((a, b))
    return cikti


def acik_sure(c, tag_id, bas, son):
    return sum(int((zaman.coz(b) - zaman.coz(a)).total_seconds()) for a, b in acik_araliklar(c, tag_id, bas, son))


def seri(c, tag_id, bas, son):
    """[[epoch, ort, min, maks], ...]; uzun aralıkta kovalara bölünür, tepe değerler kaybolmaz."""
    toplam = (zaman.coz(son) - zaman.coz(bas)).total_seconds()
    en_eski = vt.deger(c, 'SELECT MIN(zaman) FROM tag_deger_gecmis WHERE tag_id = ?', tag_id)
    kova = max(1, int(toplam / HEDEF_NOKTA))
    noktalar = []
    if not en_eski or bas < en_eski:
        sinir = min(son, en_eski[:13] + ':00:00') if en_eski else son
        noktalar = [[zaman.epoch(r['saat']) + 1800, r['ort_deger'], r['min_deger'], r['maks_deger']] for r in vt.hepsi(
            c, 'SELECT * FROM tag_deger_gecmis_saatlik WHERE tag_id = ? AND saat >= ? AND saat < ? ORDER BY saat',
            tag_id, bas, sinir)]
    noktalar += [[zaman.epoch(r['z']), r['o'], r['a'], r['u']] for r in vt.hepsi(
        c, '''SELECT MIN(zaman) AS z, AVG(CAST(deger AS REAL)) AS o, MIN(CAST(deger AS REAL)) AS a, MAX(CAST(deger AS REAL)) AS u
              FROM tag_deger_gecmis WHERE tag_id = ? AND zaman >= ? AND zaman <= ?
              GROUP BY CAST(strftime('%s', zaman) AS INTEGER) / ? ORDER BY z''', tag_id, bas, son, kova)]
    return [[z, round(o, 2), round(a, 2), round(u, 2)] for z, o, a, u in noktalar if o is not None]


def gun_raporu(c, m, gun):
    bas = gun + ' 00:00:00'
    ertesi = zaman.yaz(zaman.coz(bas) + timedelta(days=1))
    son = min(ertesi, zaman.simdi())
    icerik, _ = panel.getir(c, m)
    ogeler = [o for b in icerik['bolumler'] for o in b['ogeler']]
    firin = next((o for o in ogeler if o['tip'] == 'firin'), {})
    adlar = {t['id']: t['gorunen_ad'] or t['ad'] for t in vt.hepsi(c, 'SELECT id, ad, gorunen_ad FROM tagler WHERE cihaz_id = ?', m['id'])}

    def calisma(tag_id, ad):
        ar = acik_araliklar(c, tag_id, bas, son) if son > bas else []
        return {'tag': tag_id, 'ad': ad, 'araliklar': [[zaman.epoch(a), zaman.epoch(b)] for a, b in ar],
                'sure': sum(zaman.epoch(b) - zaman.epoch(a) for a, b in ar),
                'kalkis': vt.deger(c, "SELECT COUNT(*) FROM v2_durumlar WHERE tag_id = ? AND deger = '1' AND bas >= ? AND bas < ?",
                                   tag_id, bas, son)}

    satirlar = []
    for alan, ad in (('calis', 'Fırın'), ('brulor', 'Brülör')):
        if firin.get(alan):
            satirlar.append(calisma(firin[alan], ad))
    for o in ogeler:
        for alan in {'anahtar': ('tag',), 'yon': ('ileri', 'geri')}.get(o['tip'], ()):
            if o.get(alan):
                satirlar.append(calisma(o[alan], o.get('baslik') if alan == 'tag' else adlar.get(o[alan], '?')))

    sicaklik = seri(c, firin['pv'], bas, son) if firin.get('pv') and son > bas else []
    ozet = None
    if sicaklik:
        ozet = {'min': min(s[2] for s in sicaklik), 'maks': max(s[3] for s in sicaklik)}
        ar = acik_araliklar(c, firin['calis'], bas, son) if firin.get('calis') else []
        icinde = [s[1] for s in sicaklik if any(zaman.epoch(a) <= s[0] <= zaman.epoch(b) for a, b in ar)]
        ozet['calisirken_ort'] = round(sum(icinde) / len(icinde), 1) if icinde else None

    simdi = zaman.simdi()
    alarmlar = [{'mesaj': a['mesaj'], 'bas': zaman.epoch(a['olusma_zamani']), 'son': zaman.epoch(a['giderilme_zamani']),
                 'oncelik': a['oncelik'] or 'kritik',
                 'sure': int((zaman.coz(min(a['giderilme_zamani'] or simdi, son)) - zaman.coz(max(a['olusma_zamani'], bas))).total_seconds())}
                for a in vt.hepsi(c, '''SELECT * FROM alarm_kayitlari WHERE cihaz_id = ? AND olusma_zamani < ?
                                        AND COALESCE(giderilme_zamani, '9') > ? ORDER BY olusma_zamani''', m['id'], son, bas)] if son > bas else []
    kopma = vt.hepsi(c, 'SELECT * FROM v2_kopmalar WHERE cihaz_id = ? AND kopma < ? AND donus > ?', m['id'], son, bas)
    kopmalar = [[max(k['kopma'], bas), min(k['donus'], son)] for k in kopma]
    if m['son_gorulme'] and (zaman.gecen_sn(m['son_gorulme']) or 0) > 45 and m['son_gorulme'] < son:
        kopmalar.append([max(m['son_gorulme'], bas), son])
    komutlar = vt.hepsi(c, 'SELECT durum, COUNT(*) AS n FROM v2_komutlar WHERE cihaz_id = ? AND olusturma >= ? AND olusturma < ? GROUP BY durum',
                        m['id'], bas, son)
    ilk_kayit = vt.deger(c, 'SELECT MIN(d.bas) FROM v2_durumlar d JOIN tagler t ON t.id = d.tag_id WHERE t.cihaz_id = ?', m['id'])
    return {'gun': gun, 'bas': zaman.epoch(bas), 'bitis': zaman.epoch(ertesi), 'son': zaman.epoch(son), 'calisma': satirlar,
            'sicaklik': sicaklik, 'set': seri(c, firin['sv'], bas, son) if firin.get('sv') and son > bas else [], 'ozet': ozet,
            'alarmlar': alarmlar, 'kopmalar': [[zaman.epoch(a), zaman.epoch(b)] for a, b in kopmalar],
            'komutlar': {k['durum']: k['n'] for k in komutlar}, 'ilk_kayit': zaman.epoch(ilk_kayit)}
