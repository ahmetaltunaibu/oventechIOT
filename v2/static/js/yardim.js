export function h(ad, oz, ...cocuk) {
  const e = document.createElement(ad);
  if (oz && (oz instanceof Node || typeof oz !== 'object' || Array.isArray(oz))) { cocuk.unshift(oz); oz = null; }
  for (const [k, v] of Object.entries(oz || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else if (k === 'class') e.className = v;
    else if (k === 'style') for (const [s, d] of Object.entries(v)) e.style.setProperty(s, d);
    else if (k in e && k !== 'list' && k !== 'form' && !k.startsWith('aria')) e[k] = v;
    else e.setAttribute(k, v === true ? '' : v);
  }
  ekle(e, cocuk);
  return e;
}
export function ekle(e, cocuk) {
  for (const c of [cocuk].flat(9)) if (c != null && c !== false) e.append(c);
  return e;
}
export function doldur(e, ...cocuk) { e.replaceChildren(); return ekle(e, cocuk); }
const NS = 'http://www.w3.org/2000/svg';
export function svg(ad, oz = {}, ...cocuk) {
  const e = document.createElementNS(NS, ad);
  for (const [k, v] of Object.entries(oz)) if (v != null && v !== false) e.setAttribute(k, v);
  for (const c of cocuk.flat(9)) if (c != null && c !== false) e.append(c);
  return e;
}

const TZ = 'Europe/Istanbul';
const bicim = (o) => { const f = new Intl.DateTimeFormat('tr-TR', { timeZone: TZ, ...o }); return (t) => f.format(t * 1000); };
export const saat = bicim({ hour: '2-digit', minute: '2-digit' });
export const saatSn = bicim({ hour: '2-digit', minute: '2-digit', second: '2-digit' });
export const gunAy = bicim({ day: 'numeric', month: 'short' });
export const gunUzun = bicim({ day: 'numeric', month: 'long', year: 'numeric', weekday: 'long' });
export const tarihSaat = (t) => (t == null ? '' : `${gunAy(t)} ${saat(t)}`);
export const trMetin = (t) => new Date((t + 10800) * 1000).toISOString().slice(0, 19).replace('T', ' ');
export const simdi = () => Math.floor(Date.now() / 1000);

export function sure(sn) {
  if (sn == null) return '–';
  sn = Math.max(0, Math.round(sn));
  if (sn < 60) return `${sn} sn`;
  const dk = Math.floor(sn / 60), sa = Math.floor(dk / 60), g = Math.floor(sa / 24);
  if (dk < 60) return `${dk} dk`;
  if (sa < 24) return dk % 60 ? `${sa} sa ${dk % 60} dk` : `${sa} sa`;
  return sa % 24 ? `${g} gün ${sa % 24} sa` : `${g} gün`;
}
export function sayi(v, ondalik = 1) {
  const n = Number(v);
  if (v == null || v === '' || !Number.isFinite(n)) return '–';
  return n.toLocaleString('tr-TR', { minimumFractionDigits: ondalik, maximumFractionDigits: ondalik });
}
export const degerYaz = (tag, v) => (tag?.veri_tipi === 'bool' ? (v == null ? '–' : v === '1' ? 'Açık' : 'Kapalı') : sayi(v, tag?.ondalik ?? 0));
export function sakla(k, v) {
  try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch { return null; }
}
