import { h, doldur } from './yardim.js';
import { ikon } from './ikonlar.js';

let kutu;
export function bildir(mesaj, tur = 'bilgi', ms = 4500) {
  if (!kutu?.isConnected) document.body.append(kutu = h('div', { class: 'bildirimler', role: 'status', 'aria-live': 'polite' }));
  const e = h('div', { class: `bildirim ${tur}` }, ikon({ tamam: 'ok', hata: 'alarm' }[tur] || 'bilgi'), h('span', mesaj));
  // Açık <dialog> üst katmandadır; bildirim onun altında kalmasın.
  const d = [...document.querySelectorAll('dialog[open]')].pop();
  (d || document.body).append(kutu);
  kutu.append(e);
  setTimeout(() => e.remove(), ms);
}
export const hataBildir = (e) => { if (e?.name !== 'AbortError' && e?.kod !== 401) bildir(e?.message || 'Beklenmeyen bir hata oluştu.', 'hata', 6500); };

export function diyalog({ baslik, govde, dugmeler = [], sinif = '' }) {
  const d = h('dialog', { class: `diyalog ${sinif}`, 'aria-label': baslik });
  const kapat = () => d.close();
  d.append(h('div', { class: 'diyalog-bas' }, h('h2', baslik), h('button', { class: 'ikonlu', type: 'button', 'aria-label': 'Kapat', onclick: kapat }, ikon('carpi'))),
    h('div', { class: 'diyalog-govde' }, govde), dugmeler.length ? h('div', { class: 'diyalog-alt' }, dugmeler) : '');
  d.addEventListener('close', () => d.remove());
  d.addEventListener('mousedown', (e) => { if (e.target === d) kapat(); });
  document.body.append(d);
  d.showModal();
  return { d, kapat };
}

export function onayla({ baslik, mesaj, dugme = 'Onayla', tehlikeli = false, yazdir = null }) {
  return new Promise((coz) => {
    let sonuc = null;
    const girdi = yazdir && h('input', { autocomplete: 'off', 'aria-label': `${yazdir} yazın` });
    const tamam = h('button', { class: `dugme ${tehlikeli ? 'tehlike' : 'birincil'}`, disabled: !!yazdir, onclick: () => { sonuc = girdi ? girdi.value.trim() : true; x.kapat(); } }, dugme);
    girdi?.addEventListener('input', () => { tamam.disabled = girdi.value.trim() !== yazdir; });
    const x = diyalog({ baslik, sinif: 'dar', govde: [h('p', mesaj), yazdir && h('label', { class: 'alan' }, h('span', 'Onaylamak için ', h('b', yazdir), ' yazın'), girdi)], dugmeler: [h('button', { class: 'dugme', onclick: () => x.kapat() }, 'Vazgeç'), tamam] });
    x.d.addEventListener('close', () => coz(sonuc));
  });
}

/* alan: {ad, etiket, tip: metin|sayi|sifre|secim|kutu|coklu|uzun, secenekler:[[deger,etiket]], ipucu, goster(deger)} */
export function form({ baslik, alanlar, deger = {}, kaydet, dugme = 'Kaydet', sinif = '' }) {
  const g = {}, satirlar = {};
  const oku = () => Object.fromEntries(alanlar.map((a) => {
    const e = g[a.ad];
    if (a.tip === 'kutu') return [a.ad, e.checked];
    if (a.tip === 'coklu') return [a.ad, [...e.querySelectorAll('input:checked')].map((x) => a.secenekler[x.value][0])];
    if (a.tip === 'secim') return [a.ad, a.secenekler[e.selectedIndex]?.[0] ?? null];
    return [a.ad, e.value.trim()];
  }));
  const tazele = () => { const v = oku(); for (const a of alanlar) if (a.goster) satirlar[a.ad].hidden = !a.goster(v); };
  const hata = h('p', { class: 'form-hata', role: 'alert', hidden: true });
  const f = h('form', { class: 'form', novalidate: true, oninput: tazele }, alanlar.map((a) => {
    const v = deger[a.ad] ?? a.varsayilan;
    let e;
    if (a.tip === 'secim') {
      e = h('select', a.secenekler.map(([, y]) => h('option', y)));
      e.selectedIndex = Math.max(0, a.secenekler.findIndex(([d]) => d === (v ?? null)));
    } else if (a.tip === 'kutu') e = h('input', { type: 'checkbox', checked: !!v });
    else if (a.tip === 'coklu') e = h('div', { class: 'coklu' }, a.secenekler.map(([d, y], i) => h('label', h('input', { type: 'checkbox', value: i, checked: (v || []).includes(d) }), y)));
    else if (a.tip === 'uzun') e = h('textarea', { rows: 3, value: v ?? '' });
    else e = h('input', { type: a.tip === 'sifre' ? 'password' : 'text', inputMode: a.tip === 'sayi' ? 'decimal' : 'text', value: v ?? '', autocomplete: a.tip === 'sifre' ? 'new-password' : 'off', placeholder: a.ornek || '' });
    g[a.ad] = e;
    const kap = a.tip === 'coklu' ? 'div' : 'label';
    return satirlar[a.ad] = h(kap, { class: `alan ${a.tip === 'kutu' ? 'kutu' : ''} ${a.yarim ? 'yarim' : ''}` }, a.tip === 'kutu' ? [e, h('span', a.etiket)] : [h('span', a.etiket), e], a.ipucu && h('small', a.ipucu));
  }), hata);
  const gonder = h('button', { class: 'dugme birincil', type: 'button' }, dugme);
  const x = diyalog({ baslik, sinif, govde: f, dugmeler: [h('button', { class: 'dugme', type: 'button', onclick: () => x.kapat() }, 'Vazgeç'), gonder] });
  const calis = async (e) => {
    e.preventDefault();
    gonder.disabled = true; hata.hidden = true;
    try { await kaydet(oku()); x.kapat(); } catch (er) { hata.textContent = er.message; hata.hidden = false; hata.scrollIntoView({ block: 'nearest' }); } finally { gonder.disabled = false; }
  };
  f.append(h('button', { type: 'submit', hidden: true }));
  f.addEventListener('submit', calis);
  gonder.addEventListener('click', calis);
  tazele();
  return x;
}

/* Basılı tutarak çalışan düğme: yanlış dokunuş makineyi başlatmasın. Klavyede Enter/Boşluk basılı tutulur. */
export function tutDugmesi({ metin, simge, sinif = '', ms = 900, is }) {
  const b = h('button', { class: `dugme tut ${sinif}`, type: 'button', style: { '--ms': `${ms}ms` }, title: 'Basılı tutun' }, h('span', { class: 'dolum' }), ikon(simge), h('span', { class: 'yazi' }, metin));
  const yazi = b.querySelector('.yazi');
  let z, ipucu;
  const basla = (e) => {
    if (b.disabled || z || (e.type === 'keydown' && !['Enter', ' '].includes(e.key))) return;
    if (e.type === 'keydown') e.preventDefault();
    b.classList.add('basili');
    z = setTimeout(() => { z = null; b.classList.remove('basili'); navigator.vibrate?.(40); is(); }, ms);
  };
  const birak = () => {
    if (!z) return;
    clearTimeout(z); z = null; b.classList.remove('basili');
    yazi.textContent = 'Basılı tutun'; clearTimeout(ipucu); ipucu = setTimeout(() => { yazi.textContent = metin; }, 1600);
  };
  b.addEventListener('pointerdown', basla); b.addEventListener('keydown', basla);
  for (const o of ['pointerup', 'pointerleave', 'pointercancel', 'keyup', 'blur']) b.addEventListener(o, birak);
  b.addEventListener('contextmenu', (e) => e.preventDefault());
  return b;
}

export const bos = (simge, baslik, metin, ek) => h('div', { class: 'bos' }, ikon(simge), h('h3', baslik), metin && h('p', metin), ek);
export const yukleniyor = () => h('div', { class: 'yukleniyor', role: 'status' }, 'Yükleniyor');
export function secenekler(liste, secili, is, etiket) {
  const e = h('div', { class: 'secenekler', role: 'group', 'aria-label': etiket });
  const ciz = (s) => doldur(e, liste.map(([d, y]) => h('button', { type: 'button', 'aria-pressed': String(d === s), onclick: () => { ciz(d); is(d); } }, y)));
  ciz(secili);
  e.sec = ciz;
  return e;
}
