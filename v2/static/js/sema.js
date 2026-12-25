import { svg, sayi } from './yardim.js';

const s = svg;
/* Boya hattının şematik kesiti. Yalnız panelde eşlenmiş parçalar çizilir, her parça gerçek tag durumunu gösterir. */
export function hatSemasi(o) {
  const parca = {};
  const g = (ad, ...c) => (parca[ad] = s('g', { class: `parca ${ad}` }, c));
  const yazi = (x, y, m, a = 'middle') => s('text', { x, y, 'text-anchor': a }, m);
  const isi = s('rect', { x: 270, y: 104, width: 330, height: 122, class: 'isi-dolgu' });
  const deger = s('text', { x: 435, y: 214, class: 'sema-deger', 'text-anchor': 'middle' }, '–');
  const perde = (x) => [0, 1, 2].map((i) => s('path', { d: `M${x + i * 7} 100V228`, class: 'hava' }));
  const askilar = s('g', { class: 'askilar' }, Array.from({ length: 16 }, (_, i) => {
    const x = -90 + i * 60;
    return [s('path', { d: `M${x} 86v14`, class: 'cizgi' }), s('rect', { x: x - 11, y: 100, width: 22, height: 40, rx: 2, class: 'urun' })];
  }));
  const kok = s('svg', { viewBox: '0 0 720 300', class: 'sema', role: 'img', 'aria-label': 'Hattın şematik görünümü' },
    s('defs', {}, s('clipPath', { id: 'hat-kirp' }, s('rect', { x: 86, y: 60, width: 626, height: 100 }))),
    s('path', { d: 'M8 262H712', class: 'zemin' }),
    isi, s('path', { d: 'M270 96H600M270 234H600', class: 'duvar' }), yazi(435, 254, 'Fırın'),
    (o.ileri || o.geri) && g('konveyor', s('g', { 'clip-path': 'url(#hat-kirp)' }, askilar), s('path', { d: 'M86 84H712', class: 'ray' }), s('path', { d: 'M650 58h34m-9-7 9 7-9 7', class: 'yon-ok' })),
    deger,
    o.brulor && g('brulor', s('path', { d: 'M405 96V62h60v34', class: 'govde' }), s('path', { d: 'M435 66c2 8 9 9 9 17a9 9 0 0 1-18 0c0-4 2-6 4-8 1 3 2 4 3 4 2-5-1-9 2-13z', class: 'alev' }), yazi(435, 50, 'Brülör')),
    o.perde1 && g('perde1', s('rect', { x: 243, y: 88, width: 24, height: 10, rx: 2, class: 'govde' }), perde(248), yazi(255, 254, 'Perde 1')),
    o.perde2 && g('perde2', s('rect', { x: 603, y: 88, width: 24, height: 10, rx: 2, class: 'govde' }), perde(608), yazi(615, 254, 'Perde 2')),
    o.kabin && g('kabin', s('path', { d: 'M96 234V70h112v164', class: 'govde bos' }), s('path', { d: 'M96 234h112', class: 'duvar' }), yazi(152, 254, 'Manuel kabin')),
    o.lamba && g('lamba', s('path', { d: 'M120 78h64l14 60h-92z', class: 'isik' }), s('rect', { x: 124, y: 73, width: 56, height: 6, rx: 3, class: 'govde' })),
    o.siklon && g('siklon', s('path', { d: 'M22 120h48v44l-17 46H39l-17-46z', class: 'govde' }), s('path', { d: 'M28 134h36M28 148h36M33 164h26', class: 'girdap' }), s('path', { d: 'M70 130h26', class: 'boru' }), yazi(46, 254, 'Siklon')),
    o.patlac && g('patlac', s('rect', { x: 26, y: 106, width: 40, height: 9, rx: 2, class: 'govde' }), [34, 46, 58].map((x) => s('path', { d: `M${x} 104v-12`, class: 'puls' })), yazi(46, 82, 'Patlaç')));

  const hal = (ad, acik, eski) => parca[ad]?.setAttribute('class', `parca ${ad} ${acik ? 'acik' : ''} ${eski ? 'eski' : ''}`);
  kok.guncelle = (v) => {
    for (const ad of ['brulor', 'perde1', 'perde2', 'kabin', 'lamba', 'siklon', 'patlac']) if (o[ad]) hal(ad, v.acikMi(o[ad]) && !v.eski(o[ad]), v.eski(o[ad]));
    const i = o.ileri && v.acikMi(o.ileri), ge = o.geri && v.acikMi(o.geri), eski = v.eski(o.ileri || o.geri);
    if (parca.konveyor) parca.konveyor.setAttribute('class', `parca konveyor ${!eski && i ? 'ileri' : !eski && ge ? 'geri' : ''} ${eski ? 'eski' : ''}`);
    const pv = o.pv ? v.sayi(o.pv) : null;
    deger.textContent = pv == null ? '–' : `${sayi(pv, 0)} °C`;
    isi.style.opacity = pv == null || v.eski(o.pv) ? 0 : Math.max(0, Math.min(0.85, (pv - 25) / 230));
  };
  return kok;
}
