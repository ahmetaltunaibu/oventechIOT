import { h, doldur, sayi, sure, saat, tarihSaat, gunUzun, trMetin, simdi, degerYaz, gunAy } from './yardim.js';
import { ikon } from './ikonlar.js';
import { al, gonder } from './api.js';
import { bos, hataBildir, secenekler, yukleniyor, bildir } from './bilesen.js';
import { Grafik, RENKLER } from './grafik.js';

const firinOgesi = (v) => v.panel.bolumler.flatMap((b) => b.ogeler).find((o) => o.tip === 'firin') || {};
const ONCELIK = { kritik: 'Kritik', uyari: 'Uyarı', bilgi: 'Bilgi' };

/* ------------------------------------------------ trend */
export function trendSayfasi(kap, v) {
  const kayitli = [...v.tagler.values()].filter((t) => t.gecmis);
  if (!kayitli.length) { doldur(kap, bos('trend', 'Kaydedilen tag yok', 'Bir tag’in geçmişini tutmak için Ayarlar > Tag’ler bölümünde “Geçmişe kaydet” seçeneğini açın.')); return () => {}; }
  const f = firinOgesi(v), secili = new Set([f.pv, f.sv].filter((i) => kayitli.some((t) => t.id === i)));
  if (!secili.size) secili.add(kayitli[0].id);
  const renk = new Map(kayitli.map((t, i) => [t.id, RENKLER[i % RENKLER.length]]));
  let sureSn = 28800, son = null, z, istek = 0;
  const g = new Grafik({ yukseklik: 420, yakinlastir: (a, b) => { sureSn = b - a; son = b; hazir.sec(null); cek(); } });
  const tablo = h('div', { class: 'tablo-kap' }), baslik = h('p', { class: 'aralik-yazi', 'aria-live': 'polite' });
  const hazir = secenekler([[3600, '1 sa'], [10800, '3 sa'], [28800, '8 sa'], [86400, '24 sa'], [604800, '7 gün'], [2592000, '30 gün'], [7776000, '90 gün']], sureSn, (s) => { sureSn = s; son = null; cek(); }, 'Süre');
  const kaydir = (y) => { son = Math.min((son || simdi()) + y * sureSn, simdi()); if (son >= simdi() - 5) son = null; cek(); };
  const ileri = h('button', { class: 'ikonlu cerceveli', 'aria-label': 'Sonraki aralık', onclick: () => kaydir(1) }, ikon('sag'));
  const tarih = h('input', { type: 'date', 'aria-label': 'Güne git', max: trMetin(simdi()).slice(0, 10), onchange: () => { if (!tarih.value) return; sureSn = 86400; hazir.sec(86400); son = Math.min(simdi(), Math.floor(Date.parse(`${tarih.value}T00:00:00+03:00`) / 1000) + 86400); cek(); } });
  const csv = h('a', { class: 'dugme', download: '' }, ikon('indir'), 'CSV');
  const sorgu = () => { const s = son || simdi(); return `tagler=${[...secili]}&bas=${encodeURIComponent(trMetin(s - sureSn))}&son=${encodeURIComponent(trMetin(s))}`; };
  const cek = async () => {
    const no = ++istek; clearTimeout(z);
    ileri.disabled = !son; csv.href = `/api/m/${v.id}/gecmis.csv?${sorgu()}`;
    try {
      const r = await al(`/api/m/${v.id}/gecmis?${sorgu()}${f.calis ? `&durumlar=${f.calis}` : ''}`);
      if (no !== istek) return;
      const seriler = kayitli.filter((t) => secili.has(t.id)).map((t) => ({ ad: t.gorunen_ad, renk: renk.get(t.id), birim: t.birim, ondalik: t.ondalik, basamak: t.erisim !== 'read', noktalar: r.seriler[t.id] || [] }));
      g.goster({ bas: r.bas, son: r.son, seriler, alarmlar: r.alarmlar, bant: f.calis && { araliklar: r.durumlar[f.calis] || [] } });
      baslik.textContent = `${tarihSaat(r.bas)} – ${tarihSaat(r.son)}${son ? '' : ' (canlı)'}`;
      doldur(tablo, h('table', h('thead', h('tr', ['Tag', 'En düşük', 'Ortalama', 'En yüksek', 'Son'].map((x) => h('th', x)))), h('tbody', seriler.map((s) => {
        const n = s.noktalar, y = (x) => (n.length ? `${sayi(x(), s.ondalik ?? 1)} ${s.birim || ''}` : '–');
        return h('tr', h('td', h('i', { class: 'renk', style: { background: `var(${s.renk})` } }), s.ad), h('td', y(() => Math.min(...n.map((p) => p[2])))), h('td', y(() => n.reduce((a, p) => a + p[1], 0) / n.length)), h('td', y(() => Math.max(...n.map((p) => p[3])))), h('td', y(() => n.at(-1)[1])));
      }))));
    } catch (e) { hataBildir(e); }
    if (!son && no === istek) z = setTimeout(cek, 30000);
  };
  const cipler = h('div', { class: 'cipler', role: 'group', 'aria-label': 'Tag’ler' }, kayitli.map((t) => h('button', { type: 'button', class: 'cip', 'aria-pressed': String(secili.has(t.id)), style: { '--renk': `var(${renk.get(t.id)})` }, onclick: (e) => { secili[secili.has(t.id) ? 'delete' : 'add'](t.id); if (!secili.size) secili.add(t.id); e.currentTarget.setAttribute('aria-pressed', String(secili.has(t.id))); cek(); } }, t.gorunen_ad)));
  doldur(kap, h('div', { class: 'arac-satir' }, hazir, h('div', { class: 'grup' }, h('button', { class: 'ikonlu cerceveli', 'aria-label': 'Önceki aralık', onclick: () => kaydir(-1) }, ikon('sol')), ileri, tarih, csv)),
    h('section', { class: 'kart' }, h('div', { class: 'arac-satir sik' }, cipler, baslik), g.kok, h('p', { class: 'grafik-not' }, f.calis && h('span', h('i', { style: { background: 'var(--calis)' } }), 'Fırın çalışıyor'), h('span', h('i', { style: { background: 'var(--alarm)' } }), 'Alarm'), h('span', { class: 'yalniz-fare' }, 'Yakınlaştırmak için grafikte sürükleyin.'))),
    h('section', { class: 'kart dolgusuz' }, tablo));
  cek();
  return () => { istek = -1; clearTimeout(z); };
}

/* ------------------------------------------------ alarmlar */
export function alarmSayfasi(kap, v, oturum) {
  let gun = 7, imza = '';
  const icerik = h('div', yukleniyor());
  const onayla = async (id) => { try { await gonder(`/api/m/${v.id}/alarmlar/onayla`, { id }); await cek(); } catch (e) { hataBildir(e); } };
  const cek = async () => {
    try {
      const r = await al(`/api/m/${v.id}/alarmlar?gun=${gun}`);
      const aktif = r.kayitlar.filter((a) => !a.son), gecmis = r.kayitlar.filter((a) => a.son), enCok = Math.max(1, ...r.ozet.map((o) => o.adet));
      doldur(icerik,
        aktif.length ? h('section', { class: 'alarm-aktif' }, h('div', { class: 'arac-satir' }, h('h2', `${aktif.length} aktif alarm`), oturum.kumanda && aktif.some((a) => !a.onaylayan) && h('button', { class: 'dugme', onclick: () => onayla(null) }, 'Hepsini gördüm')),
          aktif.map((a) => h('article', { class: `alarm-kart ${a.oncelik}` }, ikon('alarm'), h('div', h('h3', a.mesaj), h('p', `${tarihSaat(a.bas)} itibarıyla, ${sure(a.sure)} sürüyor`), a.cozum && h('p', { class: 'cozum' }, a.cozum), a.onaylayan && h('p', { class: 'soluk' }, `${a.onaylayan} gördü (${saat(a.onay)})`)), oturum.kumanda && !a.onaylayan && h('button', { class: 'dugme', onclick: () => onayla(a.id) }, 'Gördüm'))))
          : h('section', { class: 'kart sakin' }, ikon('kalkanOk'), h('div', h('h2', 'Aktif alarm yok'), h('p', v.cevrimici ? 'Tüm korumalar normal.' : 'Makine çevrimdışı; bu bilgi son bağlantı anına ait.'))),
        h('div', { class: 'ikili' }, h('section', { class: 'kart dolgusuz' }, h('div', { class: 'kart-bas' }, h('h2', 'Geçmiş')), gecmis.length ? h('ol', { class: 'alarm-liste' }, gecmis.map((a) => h('li', h('span', { class: `nokta ${a.oncelik}`, title: ONCELIK[a.oncelik] }), h('b', a.mesaj), h('time', tarihSaat(a.bas)), h('span', sure(a.sure))))) : h('p', { class: 'kart-bos' }, 'Bu sürede kapanmış alarm yok.')),
          h('section', { class: 'kart' }, h('h2', 'En sık görülenler'), r.ozet.length ? h('ul', { class: 'cubuklar' }, r.ozet.map((o) => h('li', h('div', h('span', o.mesaj), h('b', `${o.adet} kez`)), h('i', { style: { width: `${(o.adet / enCok) * 100}%` } }), h('small', `Toplam ${sure(o.sure)}`)))) : h('p', { class: 'soluk' }, 'Kayıt yok.'))));
    } catch (e) { hataBildir(e); }
  };
  doldur(kap, h('div', { class: 'arac-satir' }, secenekler([[1, '24 saat'], [7, '7 gün'], [30, '30 gün'], [90, '90 gün']], gun, (g) => { gun = g; cek(); }, 'Süre')), icerik);
  cek();
  return v.dinle(() => { const y = JSON.stringify(v.canli.alarmlar); if (imza && y !== imza) cek(); imza = y; });
}

/* ------------------------------------------------ günlük rapor */
export function raporSayfasi(kap, v) {
  const bugun = () => trMetin(simdi()).slice(0, 10);
  let gun = bugun();
  const icerik = h('div'), g = new Grafik({ yukseklik: 260 });
  const tarih = h('input', { type: 'date', value: gun, max: gun, 'aria-label': 'Rapor günü', onchange: () => { if (tarih.value) { gun = tarih.value; cek(); } } });
  const git = (y) => { gun = trMetin(Date.parse(`${gun}T00:00:00+03:00`) / 1000 + y * 86400).slice(0, 10); tarih.value = gun; cek(); };
  const ileri = h('button', { class: 'ikonlu cerceveli', 'aria-label': 'Sonraki gün', onclick: () => git(1) }, ikon('sag'));
  const cek = async () => {
    ileri.disabled = gun >= bugun();
    try {
      const r = await al(`/api/m/${v.id}/rapor?gun=${gun}`);
      const yuzde = (t) => ((t - r.bas) / (r.bitis - r.bas)) * 100, firin = r.calisma.find((c) => c.ad === 'Fırın');
      const kopma = r.kopmalar.reduce((a, [p, q]) => a + q - p, 0), komut = Object.values(r.komutlar).reduce((a, b) => a + b, 0);
      const seritler = (l, s) => l.map(([a, b]) => h('i', { class: s, title: `${saat(a)} – ${saat(b)} (${sure(b - a)})`, style: { left: `${yuzde(a)}%`, width: `${Math.max(0.15, yuzde(b) - yuzde(a))}%` } }));
      const olcu = (ad, d, alt) => h('div', h('dt', ad), h('dd', d), alt && h('small', alt));
      const eksikKayit = !r.ilk_kayit || r.ilk_kayit > r.bas + 60, kayitYok = !r.ilk_kayit || r.ilk_kayit >= r.bitis;
      doldur(icerik, h('header', { class: 'rapor-bas' }, h('h2', `${v.makine.ad}, ${gunUzun(r.bas + 43200)}`), gun === bugun() && h('p', { class: 'soluk' }, `Gün sürüyor, ${saat(r.son)} itibarıyla.`)),
        h('dl', { class: 'olculer' }, firin && olcu('Fırın çalışması', kayitYok ? 'Kayıt yok' : sure(firin.sure), !kayitYok && `${firin.kalkis} kez çalıştırıldı`), olcu('Çalışırken ortalama', r.ozet?.calisirken_ort != null ? `${sayi(r.ozet.calisirken_ort)} °C` : '–'), olcu('En yüksek sıcaklık', r.ozet ? `${sayi(r.ozet.maks)} °C` : '–'),
          olcu('Alarm', String(r.alarmlar.length), r.alarmlar.length ? `toplam ${sure(r.alarmlar.reduce((a, x) => a + x.sure, 0))}` : null), olcu('Uzaktan komut', kayitYok ? 'Kayıt yok' : String(komut), r.komutlar.dogrulanmadi || r.komutlar.ulasmadi ? `${(r.komutlar.dogrulanmadi || 0) + (r.komutlar.ulasmadi || 0)} tanesi sonuçsuz` : null), olcu('Bağlantısız süre', kayitYok ? 'Kayıt yok' : sure(kopma))),
        h('section', { class: 'kart' }, h('h2', 'Çalışma çizelgesi'), eksikKayit && h('p', { class: 'soluk' }, r.ilk_kayit ? `Çalışma kaydı ${tarihSaat(r.ilk_kayit)} itibarıyla tutuluyor.` : 'Çalışma kaydı, makine yeni sürüme bağlandığı anda başlar.'),
          h('div', { class: 'cizelge' }, h('div', { class: 'cizelge-saat' }, h('span'), h('div', [0, 4, 8, 12, 16, 20, 24].map((s) => h('span', { style: { left: `${(s / 24) * 100}%` } }, String(s).padStart(2, '0')))), h('span')),
            !kayitYok && r.calisma.map((c) => h('div', { class: 'cizelge-satir' }, h('span', c.ad), h('div', seritler(r.kopmalar, 'kopuk'), seritler(c.araliklar, 'calis')), h('b', c.sure ? sure(c.sure) : '–'))),
            h('div', { class: 'cizelge-satir' }, h('span', 'Alarm'), h('div', seritler(r.alarmlar.map((a) => [Math.max(a.bas, r.bas), Math.min(a.son || r.son, r.son)]), 'alarm')), h('b', r.alarmlar.length || '–'))),
          r.kopmalar.length > 0 && h('p', { class: 'grafik-not' }, h('span', h('i', { class: 'kopuk' }), 'Bağlantı yok, durum bilinmiyor'))),
        firinOgesi(v).pv && h('section', { class: 'kart' }, h('h2', 'Sıcaklık'), g.kok),
        h('section', { class: 'kart dolgusuz' }, h('div', { class: 'kart-bas' }, h('h2', 'Alarmlar')), r.alarmlar.length ? h('ol', { class: 'alarm-liste' }, r.alarmlar.map((a) => h('li', h('span', { class: `nokta ${a.oncelik}` }), h('b', a.mesaj), h('time', `${saat(a.bas)} – ${a.son ? saat(a.son) : 'sürüyor'}`), h('span', sure(a.sure))))) : h('p', { class: 'kart-bos' }, 'Bu gün alarm olmadı.')));
      g.goster({ bas: r.bas, son: r.bitis, alarmlar: r.alarmlar, seriler: [{ ad: 'Sıcaklık', renk: '--isi', birim: '°C', noktalar: r.sicaklik }, { ad: 'Set', renk: '--vurgu', birim: '°C', basamak: true, noktalar: r.set }] });
    } catch (e) { hataBildir(e); }
  };
  doldur(kap, h('div', { class: 'arac-satir yazdirma' }, h('div', { class: 'grup' }, h('button', { class: 'ikonlu cerceveli', 'aria-label': 'Önceki gün', onclick: () => git(-1) }, ikon('sol')), tarih, ileri), h('button', { class: 'dugme', onclick: () => print() }, ikon('yazdir'), 'Yazdır ya da PDF')), icerik);
  cek();
  return () => {};
}

/* ------------------------------------------------ günlük */
const KOMUT_DURUM = { bekliyor: 'Gönderiliyor', gonderildi: 'Doğrulanıyor', dogrulandi: 'Makine onayladı', dogrulanmadi: 'Doğrulanmadı', ulasmadi: 'Ulaşmadı', reddedildi: 'Kilit engelledi', iptal: 'Yerine yenisi verildi' };
export function gunlukSayfasi(kap, v) {
  let gun = 3, suz = 'hepsi', veri = [];
  const liste = h('div', yukleniyor());
  const ciz = () => {
    const l = veri.filter((o) => suz === 'hepsi' || o.tip === suz), gunler = Map.groupBy ? Map.groupBy(l, (o) => trMetin(o.zaman).slice(0, 10)) : l.reduce((m, o) => { const k = trMetin(o.zaman).slice(0, 10); m.set(k, [...(m.get(k) || []), o]); return m; }, new Map());
    doldur(liste, l.length ? [...gunler].map(([, os]) => h('section', { class: 'kart dolgusuz' }, h('div', { class: 'kart-bas' }, h('h2', gunAy(os[0].zaman))), h('ol', { class: 'gunluk' }, os.map((o) => {
      const t = { veri_tipi: o.veri_tipi, ondalik: o.veri_tipi === 'float' ? 1 : 0 };
      return h('li', { class: o.tip }, h('time', saat(o.zaman)), ikon({ komut: 'panel', kopma: 'kopuk' }[o.tip] || 'kalem'), h('div', h('b', o.baslik), o.tip === 'komut' ? h('p', `${degerYaz(t, o.onceki)} → ${degerYaz(t, o.deger)} ${o.birim || ''}`) : o.tip === 'kopma' ? h('p', `${sure(o.sure)} veri gelmedi`) : o.neden && h('p', o.neden)), h('span', { class: 'kim' }, o.kim || ''), o.tip === 'komut' && h('span', { class: `sonuc ${o.durum}`, title: o.neden || '' }, KOMUT_DURUM[o.durum]));
    })))) : h('section', { class: 'kart' }, bos('gunluk', 'Kayıt yok', 'Verilen komutlar, yapılan değişiklikler ve bağlantı kopmaları burada listelenir.')));
  };
  const cek = async () => { try { veri = (await al(`/api/m/${v.id}/gunluk?gun=${gun}`)).olaylar; ciz(); } catch (e) { hataBildir(e); } };
  doldur(kap, h('div', { class: 'arac-satir' }, secenekler([['hepsi', 'Hepsi'], ['komut', 'Komutlar'], ['kopma', 'Bağlantı'], ['denetim', 'Değişiklikler']], suz, (s) => { suz = s; ciz(); }, 'Tür'), secenekler([[1, '24 saat'], [3, '3 gün'], [30, '30 gün']], gun, (g) => { gun = g; cek(); }, 'Süre')), liste);
  cek();
  return () => {};
}
export { bildir };
