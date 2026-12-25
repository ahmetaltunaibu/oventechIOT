import { h, svg, doldur, sakla, tarihSaat } from './yardim.js';
import { ikon } from './ikonlar.js';
import { al, gonder, oturumBitince } from './api.js';
import { bildir, bos, diyalog, form, hataBildir, yukleniyor } from './bilesen.js';
import { MakineVeri } from './makine_veri.js';
import { panelSayfasi } from './sayfa_panel.js';
import { trendSayfasi, alarmSayfasi, raporSayfasi, gunlukSayfasi } from './sayfa_makine.js';
import { ayarSayfasi } from './sayfa_ayar.js';
import { genelSayfasi, kullaniciSayfasi, plcSayfasi, projeSayfasi } from './sayfa_genel.js';

const kok = document.getElementById('uygulama');
let oturum = null, veri = null, birak = [], sira = 0;
const SEKMELER = [['panel', 'Panel', panelSayfasi], ['trend', 'Trend', trendSayfasi], ['alarm', 'Alarmlar', alarmSayfasi], ['rapor', 'Rapor', raporSayfasi], ['gunluk', 'Günlük', gunlukSayfasi], ['ayar', 'Ayarlar', ayarSayfasi]];

const temizle = () => { for (const f of birak.splice(0)) f?.(); };
const makineKapat = () => { veri?.kapat(); veri = null; };
export const git = (yol, degis) => { history[degis ? 'replaceState' : 'pushState'](null, '', yol); ciz(); };
const oturumYenile = async () => { oturum = await al('/api/oturum'); };

document.addEventListener('click', (e) => {
  const a = e.target.closest('a[data-ic]');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button) return;
  e.preventDefault(); document.querySelector('dialog[open]')?.close();
  if (a.pathname !== location.pathname) { git(a.pathname); scrollTo(0, 0); }
});
addEventListener('popstate', ciz);
oturumBitince(() => { if (!oturum) return; oturum = null; temizle(); makineKapat(); girisCiz('Oturumunuz kapandı. Tekrar giriş yapın.'); });

/* ------------------------------------------------ giriş */
function girisCiz(mesaj) {
  document.title = 'Giriş · Oventech';
  const hata = h('p', { class: 'form-hata', role: 'alert', hidden: !mesaj }, mesaj || '');
  const ad = h('input', { name: 'username', autocomplete: 'username', autocapitalize: 'none', spellcheck: false, required: true });
  const sifre = h('input', { name: 'password', type: 'password', autocomplete: 'current-password', required: true });
  const b = h('button', { class: 'dugme birincil genis' }, 'Giriş yap');
  const halka = svg('svg', { viewBox: '0 0 400 400', class: 'giris-halka', 'aria-hidden': 'true' }, svg('circle', { cx: 200, cy: 200, r: 150 }), svg('circle', { cx: 200, cy: 200, r: 150, class: 'dolan', pathLength: 100 }));
  doldur(kok, h('main', { class: 'giris' }, h('section', { class: 'giris-marka' }, halka, h('div', h('img', { src: '/static/ikon/logo.svg', alt: '', width: 52, height: 52 }), h('h1', 'Fırınınız nerede olursa olsun, elinizin altında.'), h('p', 'Oventech uzaktan izleme ve kumanda'))),
    h('form', { class: 'giris-form', onsubmit: async (e) => {
      e.preventDefault(); b.disabled = true; hata.hidden = true;
      try { await gonder('/api/giris', { kullanici: ad.value, sifre: sifre.value }); await oturumYenile(); if (location.pathname === '/giris') history.replaceState(null, '', '/'); await ciz(); } catch (er) { hata.textContent = er.message; hata.hidden = false; b.disabled = false; sifre.select(); }
    } }, h('img', { class: 'giris-logo', src: '/static/ikon/logo.svg', alt: 'Oventech', width: 56, height: 56 }), h('h2', 'Giriş yapın'), h('label', { class: 'alan' }, h('span', 'Kullanıcı adı'), ad), h('label', { class: 'alan' }, h('span', 'Şifre'), sifre), hata, b)));
  ad.focus();
}

/* ------------------------------------------------ kabuk */
const koyuMu = () => { const t = document.documentElement.dataset.tema; return t ? t === 'koyu' : matchMedia('(prefers-color-scheme: dark)').matches; };
function hesap() {
  const x = diyalog({ baslik: oturum.kullanici.ad_soyad, sinif: 'dar', govde: h('div', { class: 'menu' }, h('p', { class: 'soluk' }, oturum.kullanici.rol_adi),
    h('button', { onclick: () => { const t = koyuMu() ? 'acik' : 'koyu'; document.documentElement.dataset.tema = t; sakla('tema', t); x.kapat(); } }, ikon(koyuMu() ? 'gunes' : 'ay'), koyuMu() ? 'Açık görünüm' : 'Koyu görünüm'),
    h('button', { onclick: () => { x.kapat(); document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen?.().catch(() => {}); } }, ikon('tam'), 'Tam ekran'),
    'Notification' in window && h('button', { onclick: async () => { const i = await Notification.requestPermission(); bildir(i === 'granted' ? 'Oventech açıkken yeni alarmlar bildirim olarak gelir.' : 'Bildirim izni verilmedi. Tarayıcı ayarlarından açabilirsiniz.'); } }, ikon('alarm'), 'Alarm bildirimlerini aç'),
    !oturum.platform && h('button', { onclick: () => { x.kapat(); form({ baslik: 'Şifre değiştir', alanlar: [{ ad: 'eski', etiket: 'Mevcut şifre', tip: 'sifre' }, { ad: 'yeni', etiket: 'Yeni şifre', tip: 'sifre', ipucu: 'En az 6 karakter' }, { ad: 'tekrar', etiket: 'Yeni şifre (tekrar)', tip: 'sifre' }], kaydet: async (d) => { if (d.yeni !== d.tekrar) throw new Error('Yeni şifreler aynı değil.'); await gonder('/api/sifre', d); bildir('Şifre değişti.', 'tamam'); } }); } }, ikon('kilit'), 'Şifre değiştir'),
    h('button', { onclick: async () => { try { await gonder('/api/cikis'); } catch { /* çerez yine de düşecek */ } oturum = null; temizle(); makineKapat(); x.kapat(); history.replaceState(null, '', '/'); girisCiz(); } }, ikon('cikis'), 'Çıkış yap')) });
}

// Birden çok müşteride aynı adlı makine olabilir; yanlış makineye kumanda edilmesin diye müşteri adı da yazılır.
const musteri = (m) => (oturum.projeler.length > 1 ? oturum.projeler.find((p) => p.id === m.proje_id)?.ad : null);
const bag = (href, simge, metin, secili, ek) => h('a', { href, 'data-ic': '', 'aria-current': secili ? 'page' : null }, ikon(simge), h('span', metin), ek);
function kabuk(yol, mid, icerik) {
  const p = oturum.projeler.find((x) => x.id === (veri?.makine?.proje_id ?? oturum.projeler[0]?.id));
  const logo = p?.logo_medya_id && (!oturum.platform || mid) && h('img', { class: 'firma-logo', src: `/api/medya/${p.logo_medya_id}`, alt: p.ad });
  const yonetim = [oturum.yonetir && bag('/kullanicilar', 'kisi', 'Kullanıcılar', yol === '/kullanicilar'), oturum.platform && bag('/platform', 'bina', 'Müşteriler ve yedek', yol === '/platform'), oturum.platform && bag('/plc', 'cip', 'PLC profilleri', yol === '/plc')].filter(Boolean);
  const daha = () => { const x = diyalog({ baslik: 'Menü', sinif: 'dar', govde: h('div', { class: 'menu' }, bag('/genel', 'genel', 'Genel bakış'), mid && [bag(`/m/${mid}/gunluk`, 'gunluk', 'Günlük'), oturum.yonetir && bag(`/m/${mid}/ayar`, 'ayar', 'Makine ayarları')], yonetim.map((e) => e.cloneNode(true)), h('button', { onclick: () => { x.kapat(); hesap(); } }, ikon('kisi'), 'Hesap ve görünüm')) }); };
  doldur(kok, h('a', { class: 'atla', href: '#icerik' }, 'İçeriğe geç'),
    h('nav', { class: 'yan', 'aria-label': 'Ana menü' }, h('a', { class: 'marka', href: '/genel', 'data-ic': '' }, h('img', { src: '/static/ikon/logo.svg', alt: '', width: 34, height: 34 }), h('b', 'Oventech')),
      bag('/genel', 'genel', 'Genel bakış', yol === '/genel'), oturum.makineler.length > 0 && h('h2', 'Makineler'), h('div', { class: 'yan-makineler' }, oturum.makineler.map((m) => bag(`/m/${m.id}/panel`, 'konveyor', [m.ad, musteri(m) && h('small', musteri(m))], m.id === mid))), yonetim.length > 0 && h('h2', 'Yönetim'), yonetim,
      h('div', { class: 'yan-alt' }, logo && h('div', { class: 'logo-zemin' }, logo), h('button', { class: 'yan-hesap', onclick: hesap }, h('span', { class: 'harf' }, oturum.kullanici.ad_soyad[0].toLocaleUpperCase('tr')), h('span', h('b', oturum.kullanici.ad_soyad), h('small', oturum.kullanici.rol_adi))))),
    h('main', { id: 'icerik', class: 'govde', tabIndex: -1 }, icerik),
    h('nav', { class: 'alt', 'aria-label': 'Makine menüsü' }, mid ? [['panel', 'Panel'], ['trend', 'Trend'], ['alarm', 'Alarmlar'], ['rapor', 'Rapor']].map(([k, a]) => bag(`/m/${mid}/${k}`, k, a, yol === `/m/${mid}/${k}`)) : [bag('/genel', 'genel', 'Genel bakış', yol === '/genel'), oturum.makineler[0] && bag(`/m/${oturum.makineler[0].id}/panel`, 'panel', 'Panel')], h('button', { onclick: daha }, ikon('daha'), h('span', 'Menü'))));
}

/* ------------------------------------------------ makine çerçevesi */
let gorulenAlarm = null;
function alarmBildir(v) {
  const simdiki = new Set(v.canli.alarmlar.map((a) => a.id));
  if (gorulenAlarm?.m === v.id) for (const a of v.canli.alarmlar) if (!gorulenAlarm.s.has(a.id)) {
    bildir(a.mesaj, 'hata', 10000);
    if (document.hidden && 'Notification' in window && Notification.permission === 'granted') navigator.serviceWorker?.ready.then((r) => r.showNotification(`${v.makine.ad}: ${a.mesaj}`, { icon: '/static/ikon/ikon-192.png', tag: `alarm-${a.id}` })).catch(() => {});
  }
  gorulenAlarm = { m: v.id, s: simdiki };
}
function makineCercevesi(sekme) {
  const v = veri, durum = h('div', { class: 'baglanti' }), serit = h('div', { class: 'seritler', 'aria-live': 'polite' }), govde = h('div', { class: 'sekme-govde' });
  const secici = oturum.makineler.length > 1 ? h('select', { class: 'makine-sec', 'aria-label': 'Makine', onchange: (e) => git(`/m/${e.target.value}/${sekme}`) }, oturum.makineler.map((m) => h('option', { value: m.id, selected: m.id === v.id }, [musteri(m), m.ad].filter(Boolean).join(' · ')))) : null;
  const alarmSayi = h('span', { class: 'sayac', hidden: true });
  const ust = h('header', { class: 'makine-bas' }, h('div', { class: 'makine-ad' }, h('h1', { class: secici ? 'gizli-dar' : '' }, v.makine.ad), secici, h('p', [musteri(v.makine), v.makine.konum].filter(Boolean).join(', '))), durum);
  const sekmeler = h('nav', { class: 'sekmeler', 'aria-label': 'Makine sayfaları' }, SEKMELER.filter(([k]) => k !== 'ayar' || oturum.yonetir).map(([k, a]) => h('a', { href: `/m/${v.id}/${k}`, 'data-ic': '', 'aria-current': k === sekme ? 'page' : null }, a, k === 'alarm' && alarmSayi)));
  let serImza = '';
  birak.push(v.dinle(() => {
    const d = v.canli.durum, n = v.canli.alarmlar.length;
    alarmBildir(v);
    alarmSayi.hidden = !n; alarmSayi.textContent = n;
    document.title = `${n ? `(${n}) ` : ''}${v.makine.ad} · Oventech`;
    const plc = d.plc_saglikli === 0;
    const wifi = d.wifi == null ? '' : d.wifi >= -60 ? 'güçlü' : d.wifi >= -72 ? 'orta' : 'zayıf';
    doldur(durum, h('span', { class: `hal ${v.cevrimici ? (plc ? 'uyari' : 'calis') : 'kopuk'}` }, h('i'), v.kopuk ? 'Sunucuya ulaşılamıyor' : !d.cevrimici ? 'Çevrimdışı' : plc ? 'PLC okunamıyor' : 'Bağlı'), v.cevrimici && h('span', { class: 'soluk' }, `Son veri ${d.sn_once} sn önce`), v.cevrimici && wifi && h('span', { class: 'soluk gizli-dar', title: `${d.wifi} dBm` }, `WiFi ${wifi}`));
    const im = JSON.stringify([v.kopuk, d.cevrimici, d.son && !d.cevrimici && d.son, plc && d.plc_mesaj, v.canli.alarmlar.map((a) => a.id), v.canli.panel_surum !== v.surum]);
    if (im === serImza) return; serImza = im;
    doldur(serit, v.kopuk ? h('div', { class: 'serit kopuk' }, ikon('kopuk'), h('p', h('b', 'Sunucuya ulaşılamıyor. '), 'Aşağıdaki değerler güncel değil, yeniden bağlanılıyor.'))
      : !d.cevrimici && h('div', { class: 'serit kopuk' }, ikon('kopuk'), h('p', h('b', d.son ? `Makine bağlı değil, son veri ${tarihSaat(d.son)}. ` : 'Makine henüz bağlanmadı. '), d.son ? 'Aşağıdaki değerler o ana ait, kumanda kapalı.' : 'Cihaz kimliği Ayarlar sayfasında.')),
    v.cevrimici && plc && h('div', { class: 'serit uyari' }, ikon('cip'), h('p', h('b', `Cihaz bağlı ama ${d.plc_hata} değer PLC’den okunamıyor. `), d.plc_mesaj || '')),
    n > 0 && sekme !== 'alarm' && h('a', { class: 'serit alarm', href: `/m/${v.id}/alarm`, 'data-ic': '' }, ikon('alarm'), h('p', h('b', v.canli.alarmlar[0].mesaj), n > 1 && ` ve ${n - 1} alarm daha`), ikon('sag')),
    v.surum && v.canli.panel_surum > v.surum && !document.querySelector('.duzenleniyor') && h('button', { class: 'serit bilgi', onclick: () => { makineKapat(); ciz(); } }, ikon('bilgi'), h('p', 'Panel düzeni değişti. Yeni hali için dokunun.')));
  }));
  birak.push(SEKMELER.find(([k]) => k === sekme)[2](govde, v, sekme === 'ayar' ? { git, yenile: async () => { try { await oturumYenile(); const p = await al(`/api/m/${v.id}/panel`); v.panel = p.panel; v.surum = p.surum; v.kurallar = p.kurallar; v.makine = p.makine; v.tagler = new Map(p.tagler.map((t) => [t.id, t])); } catch (e) { hataBildir(e); } } } : oturum));
  return [ust, sekmeler, serit, govde];
}

/* ------------------------------------------------ yönlendirme */
async function ciz() {
  const no = ++sira;
  if (!oturum) { try { await oturumYenile(); } catch (e) { if (e.kod === 401) return girisCiz(); return doldur(kok, h('main', { class: 'tek' }, bos('kopuk', 'Sunucuya ulaşılamıyor', e.message, h('button', { class: 'dugme birincil', onclick: () => ciz() }, 'Tekrar dene')))); } }
  if (no !== sira) return;
  temizle();
  let yol = location.pathname;
  if (yol === '/' || yol === '/giris' || yol === '/login') { yol = oturum.makineler.length === 1 && !oturum.platform ? `/m/${oturum.makineler[0].id}/panel` : '/genel'; history.replaceState(null, '', yol); }
  const m = yol.match(/^\/m\/(\d+)\/(\w+)$/), arac = { git, yenile: oturumYenile };
  if (m && SEKMELER.some(([k]) => k === m[2]) && (m[2] !== 'ayar' || oturum.yonetir)) {
    const id = Number(m[1]);
    if (veri?.id !== id) {
      makineKapat(); kabuk(yol, id, yukleniyor());
      const v = new MakineVeri(id);
      try { await v.yukle(); } catch (e) { v.kapat(); if (no === sira && e.kod !== 401) kabuk('', null, bos('konveyor', 'Makine açılamadı', e.message, h('a', { class: 'dugme', href: '/genel', 'data-ic': '' }, 'Genel bakışa dön'))); return; }
      if (no !== sira) return v.kapat();
      veri = v;
    }
    const c = h('div'); kabuk(yol, id, c); ekleSira(c, makineCercevesi(m[2]));
    return;
  }
  makineKapat();
  const c = h('div');
  const s = { '/genel': ['Genel bakış', genelSayfasi], '/kullanicilar': oturum.yonetir && ['Kullanıcılar', kullaniciSayfasi], '/platform': oturum.platform && ['Müşteriler ve yedek', projeSayfasi], '/plc': oturum.platform && ['PLC profilleri', plcSayfasi] }[yol];
  kabuk(yol, null, c);
  if (!s) { document.title = 'Oventech'; doldur(c, bos('bilgi', 'Sayfa bulunamadı', '', h('a', { class: 'dugme', href: '/genel', 'data-ic': '' }, 'Genel bakışa dön'))); return; }
  document.title = `${s[0]} · Oventech`;
  birak.push(s[1](c, oturum, arac));
}
const ekleSira = (c, l) => c.append(...l);

ciz();
if ('serviceWorker' in navigator && (location.protocol === 'https:' || location.hostname === 'localhost')) navigator.serviceWorker.register('/sw.js').catch(() => {});
