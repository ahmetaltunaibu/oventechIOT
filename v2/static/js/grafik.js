import { h, saat, gunAy, tarihSaat, sayi, sure } from './yardim.js';

export const RENKLER = ['--isi', '--vurgu', '--mor', '--calis', '--alarm', '--uyari', '--metin2', '--petrol2'];
const ADIMLAR = [60, 300, 600, 900, 1800, 3600, 7200, 10800, 21600, 43200, 86400, 172800, 604800, 1209600, 2592000, 7776000];

function guzelAdim(aralik, n) {
  const kaba = aralik / n, us = 10 ** Math.floor(Math.log10(kaba)), k = kaba / us;
  return (k < 1.5 ? 1 : k < 3.5 ? 2 : k < 7.5 ? 5 : 10) * us;
}

/* veri: {bas, son, seriler:[{ad, renk(css değişkeni), birim, ondalik, basamak, noktalar:[[t,ort,min,maks]]}],
          bant:{ad, araliklar:[[a,b]]}, alarmlar:[{bas,son,mesaj}]} */
export class Grafik {
  constructor({ yukseklik = 260, yakinlastir = null, sade = false } = {}) {
    Object.assign(this, { yakinlastir, sade, veri: null, imlec: null, secim: null });
    this.tuval = h('canvas', { role: 'img' });
    this.ipucu = h('div', { class: 'grafik-ipucu', hidden: true });
    this.kok = h('div', { class: 'grafik', style: { height: `${yukseklik}px` } }, this.tuval, this.ipucu);
    new ResizeObserver(() => this.ciz()).observe(this.kok);
    const x = (e) => e.clientX - this.tuval.getBoundingClientRect().left;
    this.tuval.addEventListener('pointermove', (e) => { this.imlec = x(e); if (this.secim) this.secim[1] = this.imlec; this.ciz(); });
    this.tuval.addEventListener('pointerdown', (e) => { this.imlec = x(e); if (yakinlastir && e.pointerType === 'mouse' && e.button === 0) { this.secim = [this.imlec, this.imlec]; this.tuval.setPointerCapture(e.pointerId); } this.ciz(); });
    this.tuval.addEventListener('pointerup', () => {
      const s = this.secim; this.secim = null;
      if (s && Math.abs(s[1] - s[0]) > 12) { const [a, b] = s.map((p) => Math.round(this.zaman(p))).sort((m, n) => m - n); this.imlec = null; if (b - a >= 60) yakinlastir(a, b); }
      this.ciz();
    });
    this.tuval.addEventListener('pointerleave', () => { if (!this.secim) { this.imlec = null; this.ciz(); } });
    new MutationObserver(() => { if (this.kok.isConnected) this.ciz(); }).observe(document.documentElement, { attributeFilter: ['data-tema'] });
  }

  goster(veri) {
    this.veri = veri;
    this.tuval.setAttribute('aria-label', `Grafik: ${veri.seriler.map((s) => s.ad).join(', ')}`);
    this.ciz();
  }

  zaman(px) { const { bas, son } = this.veri, a = this.alan; return bas + Math.max(0, Math.min(1, (px - a.x) / a.w)) * (son - bas); }

  ciz() {
    if (!this.veri || !this.kok.isConnected) return;
    const W = this.kok.clientWidth, H = this.kok.clientHeight, o = devicePixelRatio || 1, t = this.tuval;
    if (!W || !H) return;
    t.width = W * o; t.height = H * o;
    const c = t.getContext('2d'), stil = getComputedStyle(document.documentElement), r = (ad) => stil.getPropertyValue(ad).trim();
    c.scale(o, o);
    c.font = '12px "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif';
    const { bas, son, seriler, bant, alarmlar = [] } = this.veri;
    const birimler = [...new Set(seriler.map((s) => s.birim || ''))].slice(0, 2);
    const bantY = bant ? 14 : 0;
    const a = this.alan = { x: 44, y: 14, w: W - 44 - (birimler.length > 1 ? 44 : 12), h: H - 14 - 24 - bantY };
    const X = (z) => a.x + ((z - bas) / (son - bas)) * a.w;

    const olcek = birimler.map((b) => {
      let lo = Infinity, hi = -Infinity;
      for (const s of seriler) if ((s.birim || '') === b) for (const n of s.noktalar) { lo = Math.min(lo, n[2]); hi = Math.max(hi, n[3]); }
      if (lo === Infinity) { lo = 0; hi = 1; }
      const pay = Math.max((hi - lo) * 0.08, 2); hi += pay; lo = lo >= 0 && lo - pay < 0 ? 0 : lo - pay;
      const adim = guzelAdim(hi - lo, Math.max(2, Math.floor(a.h / 52)));
      lo = Math.floor(lo / adim) * adim; hi = Math.ceil(hi / adim) * adim;
      return { lo, hi, adim, Y: (v) => a.y + a.h - ((v - lo) / (hi - lo)) * a.h };
    });

    c.lineWidth = 1;
    olcek.forEach((ol, i) => {
      c.textAlign = i ? 'left' : 'right'; c.textBaseline = 'middle';
      for (let v = ol.lo; v <= ol.hi + 1e-9; v += ol.adim) {
        const y = Math.round(ol.Y(v)) + 0.5;
        if (!i) { c.strokeStyle = r('--cizgi'); c.beginPath(); c.moveTo(a.x, y); c.lineTo(a.x + a.w, y); c.stroke(); }
        c.fillStyle = r('--metin2'); c.fillText(sayi(v, ol.adim < 1 ? 1 : 0), i ? a.x + a.w + 6 : a.x - 7, y);
      }
    });
    const zAdim = ADIMLAR.find((s) => (a.w / (son - bas)) * s > 62) || ADIMLAR.at(-1);
    c.textAlign = 'center'; c.textBaseline = 'alphabetic';
    for (let z = Math.ceil((bas + 10800) / zAdim) * zAdim - 10800; z <= son; z += zAdim) {
      const px = X(z); if (px < a.x + 12 || px > a.x + a.w - 10) continue;
      const gece = (z + 10800) % 86400 === 0;
      c.fillStyle = r(gece ? '--metin' : '--metin2'); c.fillText(gece || zAdim >= 86400 ? gunAy(z) : saat(z), px, H - 6);
      c.fillStyle = r('--cizgi'); c.fillRect(Math.round(px), a.y + a.h + bantY, 1, 4);
    }

    c.save(); c.beginPath(); c.rect(a.x, a.y - 6, a.w, a.h + 7 + bantY); c.clip();
    c.fillStyle = r('--alarm');
    for (const al of alarmlar) { const x0 = X(al.bas), x1 = Math.max(x0 + 1.5, X(al.son || son)); c.globalAlpha = 0.09; c.fillRect(x0, a.y, x1 - x0, a.h); c.globalAlpha = 1; c.fillRect(x0, a.y - 6, x1 - x0, 3); }
    if (bant) {
      c.fillStyle = r('--yuzey2'); c.fillRect(a.x, a.y + a.h + 6, a.w, 6);
      c.fillStyle = r('--calis'); for (const [p, q] of bant.araliklar) c.fillRect(X(p), a.y + a.h + 6, Math.max(1, X(q) - X(p)), 6);
    }
    for (const s of seriler) {
      const n = s.noktalar; if (!n.length) continue;
      const ol = olcek[Math.max(0, birimler.indexOf(s.birim || ''))], renk = r(s.renk);
      const aralar = n.slice(1).map((p, i) => p[0] - n[i][0]).sort((p, q) => p - q);
      const bosluk = Math.max(300, (aralar[Math.floor(aralar.length * 0.75)] || 0) * 3.2);
      const parcalar = [[]];
      n.forEach((p, i) => { if (i && p[0] - n[i - 1][0] > bosluk) parcalar.push([]); parcalar.at(-1).push(p); });
      for (const pr of parcalar) {
        if (!s.basamak && pr.some((p) => p[3] - p[2] > 0.5)) {
          c.globalAlpha = 0.16; c.fillStyle = renk; c.beginPath();
          pr.forEach((p, i) => c[i ? 'lineTo' : 'moveTo'](X(p[0]), ol.Y(p[3])));
          for (let i = pr.length - 1; i >= 0; i--) c.lineTo(X(pr[i][0]), ol.Y(pr[i][2]));
          c.fill(); c.globalAlpha = 1;
        }
        c.strokeStyle = renk; c.lineWidth = s.basamak ? 1.5 : 2; c.lineJoin = 'round'; c.setLineDash(s.basamak ? [6, 4] : []);
        c.beginPath();
        if (pr.length === 1) { c.fillStyle = renk; c.arc(X(pr[0][0]), ol.Y(pr[0][1]), 2.5, 0, 7); c.fill(); }
        else pr.forEach((p, i) => { if (s.basamak && i) c.lineTo(X(p[0]), ol.Y(pr[i - 1][1])); c[i ? 'lineTo' : 'moveTo'](X(p[0]), ol.Y(p[1])); });
        if (pr.length > 1) c.stroke();
        c.setLineDash([]);
      }
    }
    if (this.secim) { c.fillStyle = r('--vurgu'); c.globalAlpha = 0.18; c.fillRect(Math.min(...this.secim), a.y, Math.abs(this.secim[1] - this.secim[0]), a.h); c.globalAlpha = 1; }
    c.restore();
    if (!seriler.some((s) => s.noktalar.length)) { c.fillStyle = r('--metin2'); c.textAlign = 'center'; c.fillText('Bu aralıkta kayıt yok', a.x + a.w / 2, a.y + a.h / 2); }
    this.imlecCiz(c, r, X, olcek, birimler, a, W);
  }

  imlecCiz(c, r, X, olcek, birimler, a, W) {
    if (this.imlec == null || this.imlec < a.x || this.imlec > a.x + a.w) { this.ipucu.hidden = true; return; }
    const z = this.zaman(this.imlec), satirlar = [];
    c.strokeStyle = r('--metin2'); c.lineWidth = 1; c.beginPath(); c.moveTo(this.imlec, a.y); c.lineTo(this.imlec, a.y + a.h); c.stroke();
    for (const s of this.veri.seriler) {
      const n = s.noktalar; if (!n.length) continue;
      let lo = 0, hi = n.length - 1;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (n[m][0] < z) lo = m; else hi = m; }
      const p = s.basamak ? n[lo] : Math.abs(n[lo][0] - z) < Math.abs(n[hi][0] - z) ? n[lo] : n[hi];
      if (Math.abs(X(p[0]) - this.imlec) > 40 && !s.basamak) continue;
      const y = olcek[Math.max(0, birimler.indexOf(s.birim || ''))].Y(p[1]);
      c.fillStyle = r(s.renk); c.beginPath(); c.arc(s.basamak ? this.imlec : X(p[0]), y, 4, 0, 7); c.fill();
      satirlar.push(h('div', h('i', { style: { background: `var(${s.renk})` } }), h('span', s.ad), h('b', `${sayi(p[1], s.ondalik ?? 1)} ${s.birim || ''}`)));
    }
    for (const al of (this.veri.alarmlar || []).filter((x) => x.bas <= z && (x.son || Infinity) >= z).slice(0, 3)) satirlar.push(h('div', { class: 'alarm' }, al.mesaj));
    this.ipucu.replaceChildren(h('time', this.veri.son - this.veri.bas > 86400 ? tarihSaat(z) : saat(z)), ...satirlar);
    this.ipucu.hidden = false;
    const g = this.ipucu.offsetWidth;
    this.ipucu.style.left = `${Math.max(4, Math.min(W - g - 4, this.imlec + (this.imlec > W / 2 ? -g - 12 : 12)))}px`;
  }
}

export function kivilcim(degerler, g = 120, y = 36) {
  if (!degerler || degerler.length < 2) return null;
  const lo = Math.min(...degerler), hi = Math.max(...degerler), ar = Math.max(hi - lo, 4);
  const d = degerler.map((v, i) => `${i ? 'L' : 'M'}${((i / (degerler.length - 1)) * g).toFixed(1)} ${(y - 3 - ((v - lo) / ar) * (y - 6)).toFixed(1)}`).join('');
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('viewBox', `0 0 ${g} ${y}`); s.setAttribute('class', 'kivilcim'); s.setAttribute('aria-hidden', 'true'); s.setAttribute('preserveAspectRatio', 'none');
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('d', d); s.append(p);
  return s;
}
export { sure };
