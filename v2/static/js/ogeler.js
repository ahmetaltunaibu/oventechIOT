import { h, svg, doldur, sayi, degerYaz, sure, simdi, tarihSaat } from './yardim.js';
import { ikon } from './ikonlar.js';
import { diyalog, onayla, tutDugmesi, bildir } from './bilesen.js';
import { Grafik, RENKLER } from './grafik.js';
import { hatSemasi } from './sema.js';
import { al } from './api.js';

/* Her üretici {el, guncelle(veri), kapat?} döndürür. */
const kart = (o, sinif, ...ic) => h('section', { class: `kart ${sinif}`, 'aria-label': o.baslik || '' }, ic);
const eksik = (o) => { const el = kart(o, 'oge-eksik', h('p', `${o.baslik || 'Bu kart'} için tag seçilmemiş.`)); return { el, guncelle() {} }; };
const kisitli = (v, tag, d, kumanda) => (!kumanda ? 'İzleyici yetkisiyle kumanda edilemez.' : !v.cevrimici ? 'Makine çevrimdışı.' : v.kilit(tag, d));
const asama = (k) => (k ? (k.durum === 'bekliyor' ? 'Gönderiliyor' : 'Makine doğrulanıyor') : '');

/* ------------------------------------------------ değer girme */
export function degerGir(v, tag, { baslik, adimlar } = {}) {
  const t = v.tagler.get(tag), ond = t.ondalik ?? 0, su_an = v.sayi(tag);
  const girdi = h('input', { class: 'buyuk-girdi', inputMode: 'decimal', value: su_an == null ? '' : sayi(su_an, ond).replace(/\./g, ''), 'aria-label': 'Yeni değer' });
  const not = h('p', { class: 'girdi-not' });
  const oku = () => Number(girdi.value.trim().replace(',', '.') || NaN);
  const denetle = () => {
    const n = oku();
    const m = !Number.isFinite(n) ? 'Sayı girin.' : t.min_deger != null && n < t.min_deger ? `En az ${sayi(t.min_deger, 0)} girilebilir.` : t.maks_deger != null && n > t.maks_deger ? `En çok ${sayi(t.maks_deger, 0)} girilebilir.` : t.veri_tipi !== 'float' && !Number.isInteger(n) ? 'Tam sayı girin.' : '';
    not.textContent = m || (t.birim === 'sn/10' ? `= ${sayi(n / 10, 1)} saniye` : t.min_deger != null && t.maks_deger != null ? `İzin verilen aralık: ${sayi(t.min_deger, 0)} – ${sayi(t.maks_deger, 0)} ${t.birim || ''}` : '');
    not.classList.toggle('hatali', !!m); tamam.disabled = !!m; return !m;
  };
  const tamam = h('button', { class: 'dugme birincil', onclick: () => gonder() }, 'Makineye gönder');
  const gonder = async () => { if (!denetle()) return; tamam.disabled = true; if (await v.yaz(tag, oku())) x.kapat(); else tamam.disabled = false; };
  const adim = adimlar || (t.birim === '°C' ? [-10, -1, 1, 10] : [-10, -1, 1, 10]);
  girdi.addEventListener('input', denetle);
  girdi.addEventListener('keydown', (e) => { if (e.key === 'Enter') gonder(); });
  const x = diyalog({ baslik: baslik || t.gorunen_ad, sinif: 'dar', govde: [
    h('p', { class: 'simdiki' }, 'Makinedeki değer: ', h('b', `${degerYaz(t, v.deger(tag))} ${t.birim || ''}`)),
    h('div', { class: 'girdi-kap' }, girdi, h('span', t.birim || '')),
    h('div', { class: 'adimlar' }, adim.map((a) => h('button', { type: 'button', class: 'dugme', onclick: () => { const n = oku(); girdi.value = sayi((Number.isFinite(n) ? n : 0) + a, ond).replace(/\./g, ''); denetle(); } }, a > 0 ? `+${a}` : `−${-a}`))), not],
  dugmeler: [h('button', { class: 'dugme', onclick: () => x.kapat() }, 'Vazgeç'), tamam] });
  denetle(); girdi.select();
}

/* ------------------------------------------------ fırın */
const YAY = 300, BAS = 210;
const nokta = (d, r) => { const a = ((BAS + d - 90) * Math.PI) / 180; return [120 + r * Math.cos(a), 120 + r * Math.sin(a)]; };
const yay = (a, b, r) => { const [x0, y0] = nokta(a, r), [x1, y1] = nokta(b, r); return `M${x0.toFixed(2)} ${y0.toFixed(2)}A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`; };

function firin(o, v, { kumanda }) {
  if (!o.pv) return eksik(o);
  const maks = o.olcek_maks || 300, aci = (d) => Math.max(0, Math.min(1, d / maks)) * YAY;
  const dolu = svg('path', { class: 'halka-dolu' }), bandi = svg('path', { class: 'halka-bant' }), imi = svg('path', { class: 'halka-set' });
  const pvYazi = h('strong'), svYazi = h('b'), hal = h('p', { class: 'firin-hal', 'aria-live': 'polite' }), hizYazi = h('span'), alev = h('span', { class: 'rozet' });
  const halka = svg('svg', { viewBox: '0 0 240 218', 'aria-hidden': 'true' }, svg('path', { d: yay(0, YAY, 98), class: 'halka-yol' }), bandi, dolu, imi,
    [0, maks].map((d) => { const [x, y] = nokta(aci(d), 98); return svg('text', { x: d ? x + 2 : x - 2, y: y + 24, 'text-anchor': 'middle' }, String(d)); }));
  const setDugme = o.sv && h('button', { class: 'set-dugme', onclick: () => degerGir(v, o.sv, { baslik: 'Set sıcaklığı' }) }, h('span', 'Set'), svYazi, h('span', { class: 'set-kalem' }, ikon('kalem')));
  const calistir = o.calis && tutDugmesi({ metin: 'Fırını çalıştır', simge: 'oynat', sinif: 'calistir', is: () => v.yaz(o.calis, 1) });
  const durdur = o.calis && h('button', { class: 'dugme durdur', onclick: () => v.yaz(o.calis, 0) }, ikon('dur'), h('span', 'Fırını durdur'));
  const neden = h('p', { class: 'neden' });
  let hiz = null, son = 0;
  const hizHesapla = async () => {
    son = simdi();
    try {
      const n = (await al(`/api/m/${v.id}/gecmis?tagler=${o.pv}&sure=900`)).seriler[o.pv] || [];
      if (n.length < 4 || n.at(-1)[0] - n[0][0] < 180) { hiz = null; return; }
      const ox = n.reduce((a, p) => a + p[0], 0) / n.length, oy = n.reduce((a, p) => a + p[1], 0) / n.length;
      hiz = (n.reduce((a, p) => a + (p[0] - ox) * (p[1] - oy), 0) / n.reduce((a, p) => a + (p[0] - ox) ** 2, 0)) * 60;
    } catch { hiz = null; }
  };
  const el = kart(o, 'oge-firin', h('div', { class: 'halka' }, halka, h('div', { class: 'halka-ic' }, h('span', { class: 'pv' }, pvYazi, h('small', v.tagler.get(o.pv)?.birim || '°C')), setDugme)),
    h('div', { class: 'firin-yan' }, h('h2', o.baslik || 'Fırın'), hal, h('div', { class: 'firin-bilgi' }, hizYazi, o.brulor && alev), o.calis && h('div', { class: 'firin-dugmeler' }, calistir, durdur, neden)));
  return { el, guncelle() {
    if (simdi() - son > 60) hizHesapla();
    const pv = v.sayi(o.pv), sv = o.sv ? v.sayi(o.sv) : null, eski = v.eski(o.pv), calis = o.calis ? v.acikMi(o.calis) : null;
    const alt = o.alt ? v.sayi(o.alt) ?? 0 : 0, ust = o.ust ? v.sayi(o.ust) ?? 0 : 0;
    el.classList.toggle('eski', eski);
    pvYazi.textContent = sayi(pv, 0);
    dolu.setAttribute('d', pv > 0 ? yay(0, Math.max(0.5, aci(pv)), 98) : '');
    if (sv != null) {
      svYazi.textContent = `${sayi(sv, 0)} °C`;
      bandi.setAttribute('d', alt + ust > 0 ? yay(aci(sv - alt), Math.max(aci(sv - alt) + 0.5, aci(sv + ust)), 116) : '');
      const [x0, y0] = nokta(aci(sv), 84), [x1, y1] = nokta(aci(sv), 113); imi.setAttribute('d', `M${x0} ${y0}L${x1} ${y1}`);
      const n = kisitli(v, o.sv, null, kumanda); setDugme.disabled = !!n; setDugme.title = n || 'Set sıcaklığını değiştir';
      setDugme.classList.toggle('bekliyor', !!v.bekleyen(o.sv));
    }
    const fark = sv != null && pv != null ? sv - pv : null;
    hal.textContent = pv == null ? 'Sıcaklık okunamıyor' : eski ? 'Son okunan değer' : calis === false ? (pv > 60 ? 'Fırın duruyor, hâlâ sıcak' : 'Fırın duruyor')
      : fark == null ? '' : fark > alt + 1 ? (o.brulor && !v.acikMi(o.brulor) ? `Set değerinin ${sayi(fark, 0)} °C altında` : `Isınıyor, sete ${sayi(fark, 0)} °C var`) : fark < -(ust + 1) ? `Set değerinin ${sayi(-fark, 0)} °C üstünde` : 'Çalışma sıcaklığında';
    hal.className = `firin-hal ${!eski && calis && fark != null && fark <= alt + 1 && fark >= -(ust + 1) ? 'iyi' : !eski && calis && fark < -(ust + 1) ? 'yuksek' : ''}`;
    const dk = calis && hiz > 0.3 && fark > alt + 1 ? fark / hiz : null;
    hizYazi.textContent = eski || hiz == null ? '' : `${hiz > 0 ? '+' : ''}${sayi(hiz, 1)} °C/dk${dk && dk < 600 ? `, yaklaşık ${sure(dk * 60)}` : ''}`;
    if (o.brulor) { const y = v.acikMi(o.brulor) && !v.eski(o.brulor); doldur(alev, ikon('alev'), y ? 'Brülör yanıyor' : 'Brülör kapalı'); alev.classList.toggle('yaniyor', y); }
    if (o.calis) {
      const k = v.bekleyen(o.calis), n = kisitli(v, o.calis, calis ? 0 : 1, kumanda);
      calistir.hidden = calis; durdur.hidden = !calis;
      calistir.disabled = durdur.disabled = !!n || !!k;
      neden.textContent = asama(k) || n || ''; neden.classList.toggle('suruyor', !!k);
    }
  } };
}

/* ------------------------------------------------ ekipman */
function anahtar(o, v, { kumanda }) {
  if (!o.tag) return eksik(o);
  const durum = h('span', { class: 'ek-durum' });
  const b = h('button', { class: 'anahtar', role: 'switch', type: 'button' }, h('i'));
  const el = kart(o, 'oge-anahtar', h('div', { class: 'ek-ust' }, h('span', { class: 'ek-ikon' }, ikon(o.ikon || 'guc')), b), h('div', h('h3', o.baslik || v.tagler.get(o.tag)?.gorunen_ad), durum));
  b.addEventListener('click', async () => {
    const hedef = v.acikMi(o.tag) ? 0 : 1, n = kisitli(v, o.tag, hedef, kumanda);
    if (n) return bildir(n, 'hata');
    if (o.onay && !(await onayla({ baslik: `${o.baslik} ${hedef ? 'açılsın' : 'kapatılsın'} mı?`, mesaj: 'Komut doğrudan makineye gönderilir.', dugme: hedef ? 'Aç' : 'Kapat' }))) return;
    v.yaz(o.tag, hedef);
  });
  return { el, guncelle() {
    const acik = v.acikMi(o.tag), k = v.bekleyen(o.tag), gor = k ? k.deger === '1' : acik, eski = v.eski(o.tag), n = kisitli(v, o.tag, acik ? 0 : 1, kumanda);
    el.classList.toggle('acik', acik && !eski); el.classList.toggle('eski', eski); el.classList.toggle('kilitli', !!n && !eski);
    b.setAttribute('aria-checked', String(gor)); b.setAttribute('aria-label', `${o.baslik}: ${gor ? 'açık' : 'kapalı'}`);
    b.setAttribute('aria-disabled', String(!!n || !!k)); b.classList.toggle('bekliyor', !!k);
    durum.textContent = asama(k) || (v.cevrimici && eski ? 'Okunamıyor' : (acik ? o.acik || 'Çalışıyor' : o.kapali || 'Kapalı'));
    if (n && !k && kumanda && v.cevrimici) { doldur(durum, ikon('kilit'), h('span', n)); }
  } };
}

function yon(o, v, { kumanda }) {
  if (!o.ileri || !o.geri) return eksik(o);
  const durum = h('span', { class: 'ek-durum' });
  const git = async (tag) => { const n = kisitli(v, tag, 1, kumanda); if (n) return bildir(n, 'hata'); v.yaz(tag, 1); };
  const dugme = (m, i, is, s = '') => h('button', { type: 'button', class: s, onclick: is }, ikon(i), h('span', m));
  const bi = dugme('İleri', 'okSol', () => git(o.ileri)), bg = dugme('Geri', 'okSag', () => git(o.geri));
  const bd = dugme('Dur', 'dur', () => { for (const t of [o.ileri, o.geri]) if (v.acikMi(t) || v.bekleyen(t)) v.yaz(t, 0); }, 'dur');
  const el = kart(o, 'oge-yon', h('div', { class: 'ek-bas' }, h('span', { class: 'ek-ikon' }, ikon(o.ikon || 'konveyor')), h('div', h('h3', o.baslik || 'Hareket'), durum)), h('div', { class: 'yon-dugmeler', role: 'group' }, bi, bd, bg));
  return { el, guncelle() {
    const i = v.acikMi(o.ileri), g = v.acikMi(o.geri), k = v.bekleyen(o.ileri) || v.bekleyen(o.geri), eski = v.eski(o.ileri);
    el.classList.toggle('acik', (i || g) && !eski); el.classList.toggle('eski', eski);
    bi.setAttribute('aria-pressed', String(i)); bg.setAttribute('aria-pressed', String(g));
    bi.disabled = !!k || i || !!kisitli(v, o.ileri, 1, kumanda); bg.disabled = !!k || g || !!kisitli(v, o.geri, 1, kumanda);
    bd.disabled = !kumanda || !v.cevrimici || !(i || g || k);
    durum.textContent = asama(k) || (i && g ? 'İki yön birden açık görünüyor' : i ? 'İleri çalışıyor' : g ? 'Geri çalışıyor' : 'Duruyor') + (!k && (i || g) && kumanda && v.cevrimici ? '. Yön değiştirmek için önce durdurun.' : '');
  } };
}

function ayar(o, v, { kumanda }) {
  const t = v.tagler.get(o.tag); if (!t) return eksik(o);
  const d = h('strong'), alt = h('span', { class: 'ek-durum' });
  const el = h('button', { class: 'kart oge-ayar', type: 'button', onclick: () => degerGir(v, o.tag, { baslik: o.baslik }) }, h('h3', o.baslik || t.gorunen_ad), h('div', { class: 'okuma' }, d, h('small', t.birim || '')), alt, ikon('kalem', 'kose'));
  return { el, guncelle() {
    const k = v.bekleyen(o.tag), n = kisitli(v, o.tag, null, kumanda), eski = v.eski(o.tag);
    d.textContent = degerYaz(t, k ? k.deger : v.deger(o.tag)); el.disabled = !!n || !!k; el.title = n || 'Değiştir'; el.classList.toggle('eski', eski);
    alt.textContent = asama(k) || (t.birim === 'sn/10' && v.sayi(o.tag) != null ? `= ${sayi(v.sayi(o.tag) / 10, 1)} saniye` : '');
  } };
}

function deger(o, v) {
  const t = v.tagler.get(o.tag); if (!t) return eksik(o);
  const d = h('strong');
  const el = kart(o, 'oge-deger', h('h3', o.baslik || t.gorunen_ad), h('div', { class: 'okuma' }, d, h('small', t.birim || '')));
  return { el, guncelle() { d.textContent = degerYaz(t, v.deger(o.tag)); el.classList.toggle('eski', v.eski(o.tag)); } };
}

function durum(o, v) {
  const t = v.tagler.get(o.tag); if (!t) return eksik(o);
  const d = h('span', { class: 'ek-durum' });
  const el = kart(o, 'oge-durum', h('span', { class: 'lamba' }), h('div', h('h3', o.baslik || t.gorunen_ad), d));
  return { el, guncelle() {
    const a = v.acikMi(o.tag), eski = v.eski(o.tag);
    d.textContent = v.deger(o.tag) == null ? 'Veri yok' : a ? o.acik || 'Açık' : o.kapali || 'Kapalı';
    el.classList.toggle('eski', eski); el.dataset.hal = eski ? '' : o.saglam != null && o.saglam !== '' ? (v.deger(o.tag) === o.saglam ? 'iyi' : 'kotu') : a ? 'iyi' : '';
  } };
}

function koruma(o, v) {
  const bas = h('p', { class: 'koruma-ozet' }), liste = h('ul', { class: 'koruma-liste' });
  const satir = new Map(v.kurallar.map((k) => [k.id, h('li', ikon('ok'), h('span', k.mesaj))]));
  liste.append(...satir.values());
  const el = kart(o, 'oge-koruma', h('div', { class: 'koruma-bas' }, h('h2', o.baslik || 'Koruma zinciri'), bas), v.kurallar.length ? liste : h('p', { class: 'soluk' }, 'Alarm kuralı tanımlanmamış.'));
  return { el, guncelle() {
    const acik = new Set(v.canli.alarmlar.map((a) => a.mesaj)); let n = 0, bilinmez = 0;
    for (const k of v.kurallar) {
      const e = satir.get(k.id), kotu = acik.has(k.mesaj), eski = v.eski(k.tag_id);
      n += kotu; bilinmez += eski;
      e.className = kotu ? 'kotu' : eski ? 'bilinmez' : '';
      e.replaceChild(ikon(kotu ? 'alarm' : eski ? 'eksi' : 'ok'), e.firstChild);
    }
    bas.textContent = n ? `${n} koruma devrede` : bilinmez ? 'Güncel durum bilinmiyor' : `${v.kurallar.length} korumanın hepsi normal`;
    bas.className = `koruma-ozet ${n ? 'kotu' : bilinmez ? '' : 'iyi'}`;
  } };
}

function grafik(o, v) {
  const tagler = (o.tagler || []).map((i) => v.tagler.get(i)).filter(Boolean); if (!tagler.length) return eksik(o);
  const g = new Grafik({ yukseklik: 270 });
  const el = kart(o, 'oge-grafik', h('div', { class: 'grafik-bas' }, h('h2', o.baslik || 'Trend'), h('div', { class: 'aciklama' }, tagler.map((t, i) => h('span', h('i', { style: { background: `var(${RENKLER[i]})` } }), t.gorunen_ad))), h('a', { href: `/m/${v.id}/trend`, 'data-ic': '' }, 'Trende git')), g.kok);
  const calis = v.panel.bolumler.flatMap((b) => b.ogeler).find((x) => x.tip === 'firin')?.calis;
  let son = 0;
  const cek = async () => {
    son = simdi();
    try {
      const r = await al(`/api/m/${v.id}/gecmis?tagler=${tagler.map((t) => t.id)}&sure=${o.sure || 10800}${calis ? `&durumlar=${calis}` : ''}`);
      g.goster({ bas: r.bas, son: r.son, alarmlar: r.alarmlar, bant: calis && { araliklar: r.durumlar[calis] || [] }, seriler: tagler.map((t, i) => ({ ad: t.gorunen_ad, renk: RENKLER[i], birim: t.birim, ondalik: t.ondalik, basamak: t.erisim !== 'read', noktalar: r.seriler[t.id] || [] })) });
    } catch { /* sonraki turda yeniden denenir; bağlantı uyarısını sayfa başlığı gösterir */ }
  };
  return { el, guncelle() { if (simdi() - son > 30) cek(); } };
}

function sema(o, v) {
  const s = hatSemasi(o);
  return { el: kart(o, 'oge-sema', h('h2', o.baslik || 'Hat görünümü'), s), guncelle() { s.guncelle(v); } };
}
const notu = (o) => ({ el: kart(o, 'oge-not', o.baslik && h('h3', o.baslik), h('p', o.metin || '')), guncelle() {} });

const URET = { firin, sema, anahtar, yon, ayar, deger, durum, koruma, grafik, not: notu };
export const ogeUret = (o, v, sec) => (URET[o.tip] || eksik)(o, v, sec);
export const sonVeri = (v) => (v.canli?.durum.son ? tarihSaat(v.canli.durum.son) : null);
