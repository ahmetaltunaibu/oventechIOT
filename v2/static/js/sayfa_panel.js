import { h, doldur } from './yardim.js';
import { ikon, ikonAdlari } from './ikonlar.js';
import { al, degistir } from './api.js';
import { form, bildir, hataBildir, onayla, bos } from './bilesen.js';
import { ogeUret } from './ogeler.js';

const TIPLER = {
  firin: 'Fırın (sıcaklık halkası ve çalıştırma)', sema: 'Hat görünümü', anahtar: 'Ekipman anahtarı', yon: 'İki yönlü hareket', ayar: 'Ayar değeri',
  deger: 'Okunan değer', durum: 'Durum göstergesi', koruma: 'Koruma zinciri', grafik: 'Grafik', not: 'Not',
};
const VARSAYILAN_GEN = { firin: 5, sema: 7, grafik: 7, koruma: 5, yon: 6, not: 6 };

export function panelSayfasi(kap, v, oturum) {
  let birimler = [], duzen = false, taslak = null, birak = null, suruklenen = null;
  const sec = { kumanda: oturum.kumanda };

  const ciz = () => {
    birak?.(); birimler = [];
    const panel = duzen ? taslak : v.panel;
    const bolumler = panel.bolumler.map((b, bi) => {
      const izgara = h('div', { class: 'izgara' }, b.ogeler.map((o, oi) => {
        const u = ogeUret(o, v, sec); birimler.push(u);
        const hucre = h('div', { class: 'hucre', style: { '--gen': o.gen }, 'data-dar': o.gen <= 3 ? '' : null }, u.el);
        if (duzen) duzenle(hucre, b, bi, o, oi);
        return hucre;
      }));
      if (duzen) {
        izgara.append(h('button', { class: 'oge-ekle', onclick: () => ogeEkle(b) }, ikon('arti'), 'Kart ekle'));
        izgara.addEventListener('dragover', (e) => e.preventDefault());
        izgara.addEventListener('drop', (e) => { e.preventDefault(); if (suruklenen && e.target === izgara) tasi(suruklenen, bi, b.ogeler.length); });
      }
      return h('section', { class: 'bolum' }, duzen ? h('div', { class: 'bolum-duzen' }, h('input', { value: b.baslik, placeholder: 'Bölüm başlığı (isteğe bağlı)', 'aria-label': 'Bölüm başlığı', oninput: (e) => { b.baslik = e.target.value; } }),
        h('button', { class: 'ikonlu', title: 'Yukarı taşı', disabled: !bi, onclick: () => { taslak.bolumler.splice(bi - 1, 0, ...taslak.bolumler.splice(bi, 1)); ciz(); } }, ikon('yukari')),
        h('button', { class: 'ikonlu', title: 'Bölümü sil', onclick: async () => { if (!b.ogeler.length || await onayla({ baslik: 'Bölüm silinsin mi?', mesaj: `İçindeki ${b.ogeler.length} kart da panelden kalkar. Kaydetmeden önce vazgeçebilirsiniz.`, dugme: 'Sil', tehlikeli: true })) { taslak.bolumler.splice(bi, 1); ciz(); } } }, ikon('cop'))) : b.baslik && h('h2', { class: 'bolum-baslik' }, b.baslik), izgara);
    });
    doldur(kap, duzen && cubuk(), !duzen && oturum.yonetir && h('div', { class: 'panel-arac' }, h('button', { class: 'dugme kucuk', onclick: basla }, ikon('kalem'), 'Paneli düzenle')),
      bolumler, duzen && h('button', { class: 'dugme', onclick: () => { taslak.bolumler.push({ baslik: '', ogeler: [] }); ciz(); } }, ikon('arti'), 'Bölüm ekle'),
      !duzen && !panel.bolumler.length && bos('panel', 'Panel boş', oturum.yonetir ? 'Ayarlar sayfasından tag ekleyin, sonra paneli düzenleyin.' : 'Yöneticiniz henüz bir panel hazırlamamış.'));
    kap.classList.toggle('duzenleniyor', duzen);
    birak = v.dinle(() => { for (const u of birimler) u.guncelle(); });
  };

  const basla = () => { taslak = structuredClone(v.panel); duzen = true; ciz(); };
  const cubuk = () => h('div', { class: 'duzen-cubuk' }, h('p', h('b', 'Panel düzenleniyor. '), 'Kartları sürükleyin ya da oklarla taşıyın.'), h('div',
    h('button', { class: 'dugme', onclick: async () => { try { taslak = (await al(`/api/m/${v.id}/panel/oneri`)).panel; ciz(); bildir('Tag listesine göre yeni düzen hazırlandı. Kaydedene kadar kimse görmez.'); } catch (e) { hataBildir(e); } } }, 'Otomatik düzen'),
    h('button', { class: 'dugme', onclick: () => { duzen = false; ciz(); } }, 'Vazgeç'),
    h('button', { class: 'dugme birincil', onclick: async (e) => {
      e.target.disabled = true;
      try { const r = await degistir(`/api/m/${v.id}/panel`, { panel: taslak, surum: v.surum }); v.panel = taslak; v.surum = r.surum; duzen = false; ciz(); bildir('Panel kaydedildi.', 'tamam'); } catch (er) { hataBildir(er); e.target.disabled = false; }
    } }, 'Kaydet')));

  const tasi = ([kb, ko], hb, ho) => { const [o] = taslak.bolumler[kb].ogeler.splice(ko, 1); if (kb === hb && ko < ho) ho--; taslak.bolumler[hb].ogeler.splice(ho, 0, o); suruklenen = null; ciz(); };

  function duzenle(hucre, b, bi, o, oi) {
    hucre.firstChild.inert = true;
    hucre.draggable = true;
    hucre.addEventListener('dragstart', () => { suruklenen = [bi, oi]; hucre.classList.add('suruklenen'); });
    hucre.addEventListener('dragend', () => hucre.classList.remove('suruklenen'));
    hucre.addEventListener('dragover', (e) => { e.preventDefault(); hucre.classList.add('hedef'); });
    hucre.addEventListener('dragleave', () => hucre.classList.remove('hedef'));
    hucre.addEventListener('drop', (e) => { e.preventDefault(); e.stopPropagation(); if (suruklenen) tasi(suruklenen, bi, oi); });
    const d = (i, t, is, kapali) => h('button', { class: 'ikonlu', title: t, 'aria-label': `${o.baslik || TIPLER[o.tip]}: ${t}`, disabled: kapali, onclick: is }, ikon(i));
    hucre.append(h('div', { class: 'hucre-arac' }, d('sol', 'Öne al', () => tasi([bi, oi], bi, oi - 1), !oi), d('sag', 'Sona al', () => tasi([bi, oi], bi, oi + 2), oi === b.ogeler.length - 1),
      d('eksi', 'Daralt', () => { o.gen = Math.max(2, o.gen - 1); ciz(); }, o.gen <= 2), d('arti', 'Genişlet', () => { o.gen = Math.min(12, o.gen + 1); ciz(); }, o.gen >= 12),
      d('ayar', 'Özellikler', () => ogeForm(o, (y) => { for (const k of Object.keys(o)) delete o[k]; Object.assign(o, y); ciz(); })), d('cop', 'Kaldır', () => { b.ogeler.splice(oi, 1); ciz(); })));
  }

  const ogeEkle = (b) => form({ baslik: 'Kart ekle', dugme: 'Devam', alanlar: [{ ad: 'tip', etiket: 'Kart türü', tip: 'secim', secenekler: Object.entries(TIPLER), varsayilan: 'anahtar' }],
    kaydet: ({ tip }) => { setTimeout(() => ogeForm({ tip, gen: VARSAYILAN_GEN[tip] || 3 }, (o) => { b.ogeler.push(o); ciz(); })); } });

  function ogeForm(o, bitti) {
    const tagler = [...v.tagler.values()], yaz = (t) => t.erisim !== 'read', bool = (t) => t.veri_tipi === 'bool';
    const tag = (ad, etiket, f, zorunlu) => ({ ad, etiket, tip: 'secim', secenekler: [[null, zorunlu ? 'Seçin' : 'Yok'], ...tagler.filter(f).map((t) => [t.id, t.gorunen_ad])], zorunlu });
    const A = { firin: [tag('pv', 'Ölçülen sıcaklık', (t) => !bool(t), true), tag('sv', 'Set sıcaklığı', (t) => !bool(t) && yaz(t)), tag('calis', 'Çalıştır/durdur biti', (t) => bool(t) && yaz(t)), tag('brulor', 'Brülör çalışıyor', bool), tag('alt', 'Alt histerezis', (t) => !bool(t)), tag('ust', 'Üst histerezis', (t) => !bool(t)), { ad: 'olcek_maks', etiket: 'Halka üst ölçeği (°C)', tip: 'sayi' }],
      sema: [tag('pv', 'Fırın sıcaklığı', (t) => !bool(t)), ...[['brulor', 'Brülör'], ['perde1', 'Hava perdesi 1'], ['perde2', 'Hava perdesi 2'], ['ileri', 'Konveyör ileri'], ['geri', 'Konveyör geri'], ['siklon', 'Siklon fan'], ['patlac', 'Patlaçlar'], ['kabin', 'Manuel kabin'], ['lamba', 'Lamba']].map(([a, e]) => tag(a, e, bool))],
      anahtar: [tag('tag', 'Kumanda edilen tag', (t) => bool(t) && yaz(t), true), { ad: 'ikon', etiket: 'Simge', tip: 'secim', secenekler: Object.entries(ikonAdlari) }, { ad: 'acik', etiket: 'Açıkken yazı', ornek: 'Çalışıyor' }, { ad: 'kapali', etiket: 'Kapalıyken yazı', ornek: 'Kapalı' }, { ad: 'onay', etiket: 'Her seferinde onay iste', tip: 'kutu' }],
      yon: [tag('ileri', 'İleri biti', (t) => bool(t) && yaz(t), true), tag('geri', 'Geri biti', (t) => bool(t) && yaz(t), true)],
      ayar: [tag('tag', 'Ayar tag’i', (t) => !bool(t) && yaz(t), true)], deger: [tag('tag', 'Tag', (t) => !bool(t), true)],
      durum: [tag('tag', 'Tag', bool, true), { ad: 'acik', etiket: '1 iken yazı', ornek: 'Açık' }, { ad: 'kapali', etiket: '0 iken yazı', ornek: 'Kapalı' }, { ad: 'saglam', etiket: 'Renk', tip: 'secim', secenekler: [[null, '1 iken yeşil'], ['1', '1 normal, 0 arıza'], ['0', '0 normal, 1 arıza']] }],
      grafik: [{ ad: 'tagler', etiket: 'Çizilecek tag’ler', tip: 'coklu', secenekler: tagler.filter((t) => t.gecmis).map((t) => [t.id, t.gorunen_ad]), ipucu: 'Yalnız geçmişi kaydedilen tag’ler listelenir.' }, { ad: 'sure', etiket: 'Süre', tip: 'secim', secenekler: [[3600, '1 saat'], [10800, '3 saat'], [28800, '8 saat'], [86400, '24 saat']], varsayilan: 10800 }],
      koruma: [], not: [{ ad: 'metin', etiket: 'Metin', tip: 'uzun' }] }[o.tip];
    form({ baslik: TIPLER[o.tip], dugme: 'Tamam', deger: o, alanlar: [{ ad: 'baslik', etiket: 'Başlık', ornek: 'Boşsa tag adı kullanılır' }, ...A], kaydet: (d) => {
      const eksikAlan = A.find((a) => a.zorunlu && !d[a.ad]); if (eksikAlan) throw new Error(`${eksikAlan.etiket} seçin.`);
      const y = { tip: o.tip, gen: o.gen }; for (const [k, x] of Object.entries(d)) if (x != null && x !== '' && x !== false) y[k] = x;
      if (y.olcek_maks) y.olcek_maks = Number(String(y.olcek_maks).replace(',', '.')) || 300;
      if (!y.baslik && y.tag) y.baslik = v.tagler.get(y.tag).gorunen_ad;
      bitti(y);
    } });
  }
  ciz();
  return () => birak?.();
}
