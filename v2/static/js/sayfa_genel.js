import { h, doldur, sayi, sure, tarihSaat, simdi } from './yardim.js';
import { ikon } from './ikonlar.js';
import { al, gonder, degistir, sil, iste } from './api.js';
import { bos, bildir, form, hataBildir, onayla, yukleniyor } from './bilesen.js';
import { kivilcim } from './grafik.js';

/* ------------------------------------------------ genel bakış */
export function genelSayfasi(kap, oturum, { yenile, git }) {
  let z, acik = true;
  const liste = h('div', yukleniyor()), ozet = h('p', { class: 'sayfa-alt' });
  const hal = (m) => (m.alarmlar.length ? ['alarm', `${m.alarmlar.length} aktif alarm`] : !m.durum.cevrimici ? ['kopuk', m.durum.son ? `Çevrimdışı, son veri ${tarihSaat(m.durum.son)}` : 'Henüz bağlanmadı'] : m.calis === '1' ? ['calis', 'Çalışıyor'] : m.calis === '0' ? ['bekle', 'Duruyor'] : ['calis', 'Bağlı']);
  const kart = (m) => {
    const [s, y] = hal(m), eski = !m.durum.cevrimici;
    return h('a', { class: `makine-kart ${s}`, href: `/m/${m.id}/panel`, 'data-ic': '' },
      h('div', { class: 'mk-ust' }, h('div', h('h3', m.ad), m.konum && h('p', m.konum)), h('span', { class: `hal ${s}` }, h('i'), y)),
      m.firin && h('div', { class: `mk-orta ${eski ? 'eski' : ''}` }, h('div', { class: 'okuma' }, h('strong', sayi(m.pv, 0)), h('small', '°C')), h('div', { class: 'mk-set' }, h('span', 'Set'), h('b', `${sayi(m.sv, 0)} °C`)), kivilcim(m.iz)),
      m.alarmlar.length ? h('ul', { class: 'mk-alarm' }, m.alarmlar.slice(0, 3).map((a) => h('li', ikon('alarm'), a.mesaj)), m.alarmlar.length > 3 && h('li', `ve ${m.alarmlar.length - 3} alarm daha`)) : m.calisma_sn != null && m.durum.son && h('p', { class: 'mk-alt' }, 'Bugün ', h('b', sure(m.calisma_sn)), ' çalıştı'));
  };
  const cek = async () => {
    try {
      const { makineler } = await al('/api/genel'); if (!acik) return;
      const alarm = makineler.reduce((a, m) => a + m.alarmlar.length, 0), bagli = makineler.filter((m) => m.durum.cevrimici).length;
      ozet.textContent = makineler.length ? `${makineler.length} makine, ${bagli} bağlı, ${alarm ? `${alarm} aktif alarm` : 'aktif alarm yok'}` : '';
      const gruplar = oturum.projeler.map((p) => [p, makineler.filter((m) => m.proje_id === p.id)]).filter(([, l]) => l.length || oturum.platform);
      doldur(liste, makineler.length ? gruplar.map(([p, l]) => h('section', { class: 'bolum' }, oturum.platform && h('h2', { class: 'bolum-baslik' }, p.ad), l.length ? h('div', { class: 'makine-izgara' }, l.map(kart)) : h('p', { class: 'soluk' }, 'Bu müşteride makine yok.'))) : h('section', { class: 'kart' }, bos('konveyor', 'Görüntülenecek makine yok', oturum.yonetir ? 'İlk makineyi ekleyerek başlayın.' : 'Yöneticinizden size makine erişimi vermesini isteyin.')));
    } catch (e) { if (acik) hataBildir(e); }
    if (acik) z = setTimeout(cek, document.hidden ? 30000 : 5000);
  };
  const ekle = () => form({ baslik: 'Makine ekle', alanlar: [oturum.platform && { ad: 'proje_id', etiket: 'Müşteri', tip: 'secim', secenekler: oturum.projeler.map((p) => [p.id, p.ad]) }, { ad: 'ad', etiket: 'Makine adı', ornek: 'Toz boya fırını 2' }, { ad: 'konum', etiket: 'Konum' }, { ad: 'kaynak', etiket: 'Şablon', tip: 'secim', secenekler: [[null, 'Boş başla'], ...oturum.makineler.map((m) => [m.id, `${oturum.projeler.length > 1 ? `${oturum.projeler.find((p) => p.id === m.proje_id)?.ad} · ` : ''}${m.ad} makinesinden kopyala`])], ipucu: 'Tag’ler, alarmlar, kilitler ve panel kopyalanır; geçmiş veri kopyalanmaz.' }, { ad: 'cihaz_kimlik', etiket: 'Var olan cihaz kimliği', ipucu: 'Yeni cihazda boş bırakın, otomatik üretilir.' }].filter(Boolean), kaydet: async (d) => { const r = await gonder('/api/makine', d); await yenile(); bildir('Makine eklendi. Cihaz kimliği Ayarlar sayfasında.', 'tamam'); git(`/m/${r.id}/ayar`); } });
  doldur(kap, h('header', { class: 'sayfa-bas' }, h('div', h('h1', 'Genel bakış'), ozet), oturum.yonetir && h('button', { class: 'dugme', onclick: ekle }, ikon('arti'), 'Makine ekle')), liste);
  cek();
  return () => { acik = false; clearTimeout(z); };
}

/* ------------------------------------------------ kullanıcılar */
const ROL = [['operator', 'Operatör'], ['izleyici', 'İzleyici'], ['tasarimci', 'Yönetici']];
const ROL_ACIKLAMA = 'İzleyici yalnız bakar. Operatör kumanda eder. Yönetici her şeyi düzenler ve tüm makineleri görür.';
export function kullaniciSayfasi(kap, oturum) {
  let proje = oturum.projeler[0]?.id;
  const icerik = h('div', yukleniyor());
  const cek = async () => {
    try {
      const r = await al(`/api/kullanicilar?proje=${proje}`);
      const duzenle = (k) => form({ baslik: k ? k.ad_soyad : 'Kullanıcı ekle', deger: k || { rol: 'operator', makineler: r.makineler.map((m) => m.id) }, alanlar: [!k && { ad: 'kullanici_adi', etiket: 'Kullanıcı adı' }, { ad: 'ad_soyad', etiket: 'Ad soyad' }, { ad: 'sifre', etiket: k ? 'Yeni şifre' : 'Şifre', tip: 'sifre', ipucu: k ? 'Değişmeyecekse boş bırakın' : 'En az 6 karakter' }, { ad: 'rol', etiket: 'Yetki', tip: 'secim', secenekler: ROL, ipucu: ROL_ACIKLAMA }, { ad: 'makineler', etiket: 'Görebileceği makineler', tip: 'coklu', secenekler: r.makineler.map((m) => [m.id, m.ad]), goster: (d) => d.rol !== 'tasarimci' }].filter(Boolean), kaydet: async (d) => { d.proje_id = proje; if (k) await degistir(`/api/kullanici/${k.id}`, d); else await gonder('/api/kullanici', d); await cek(); bildir('Kullanıcı kaydedildi.', 'tamam'); } });
      doldur(icerik, h('section', { class: 'kart dolgusuz' }, h('div', { class: 'kart-bas' }, h('div', h('h2', r.proje.ad), h('p', { class: 'soluk' }, `${r.kullanicilar.length} kullanıcı`)), h('button', { class: 'dugme birincil', onclick: () => duzenle() }, ikon('arti'), 'Kullanıcı ekle')),
        h('div', { class: 'tablo-kap' }, h('table', h('thead', h('tr', ['Ad', 'Yetki', 'Makineler', 'Son giriş', ''].map((x) => h('th', x)))), h('tbody', r.kullanicilar.map((k) => h('tr', h('td', h('b', k.ad_soyad), h('small', k.kullanici_adi)), h('td', ROL.find(([x]) => x === k.rol)?.[1] || k.rol), h('td', k.rol === 'tasarimci' ? 'Hepsi' : r.makineler.filter((m) => k.makineler.includes(m.id)).map((m) => m.ad).join(', ') || 'Hiçbiri'), h('td', k.son_giris ? tarihSaat(k.son_giris) : 'Kayıt yok'), h('td', { class: 'islem' }, h('button', { class: 'ikonlu', 'aria-label': `${k.ad_soyad}: düzenle`, onclick: () => duzenle(k) }, ikon('kalem')), k.id !== r.ben && h('button', { class: 'ikonlu', 'aria-label': `${k.ad_soyad}: sil`, onclick: async () => { if (await onayla({ baslik: `${k.ad_soyad} silinsin mi?`, mesaj: 'Bu kişi artık giriş yapamaz. Verdiği komutlar günlükte kalır.', dugme: 'Sil', tehlikeli: true })) try { await sil(`/api/kullanici/${k.id}`); cek(); } catch (e) { hataBildir(e); } } }, ikon('cop')))))))))); 
    } catch (e) { hataBildir(e); }
  };
  const sec = oturum.platform && h('select', { 'aria-label': 'Müşteri', onchange: (e) => { proje = Number(e.target.value); cek(); } }, oturum.projeler.map((p) => h('option', { value: p.id }, p.ad)));
  doldur(kap, h('header', { class: 'sayfa-bas' }, h('h1', 'Kullanıcılar'), sec), icerik);
  if (proje) cek(); else doldur(icerik, bos('kisi', 'Önce bir müşteri ekleyin'));
  return () => {};
}

/* ------------------------------------------------ platform: projeler ve yedek */
export function projeSayfasi(kap, oturum, { yenile }) {
  const icerik = h('div', yukleniyor());
  const dosyaSec = (kabul, is) => { const d = h('input', { type: 'file', accept: kabul, onchange: () => d.files[0] && is(d.files[0]) }); d.click(); };
  const cek = async () => {
    try {
      const { projeler } = await al('/api/projeler');
      const duzenle = (p) => form({ baslik: p ? 'Müşteriyi düzenle' : 'Müşteri ekle', deger: p || {}, alanlar: [!p && { ad: 'kod', etiket: 'Kısa kod', ornek: 'telsar' }, { ad: 'ad', etiket: 'Firma adı' }, !p && { ad: 'kaynak', etiket: 'Şablon', tip: 'secim', secenekler: [[null, 'Boş başla'], ...projeler.map((x) => [x.id, `${x.ad} makinelerini kopyala`])], ipucu: 'Makineler tag, alarm, kilit ve panelleriyle kopyalanır. Kullanıcılar ve geçmiş veri kopyalanmaz.' }].filter(Boolean), kaydet: async (d) => { if (p) await degistir(`/api/proje/${p.id}`, d); else await gonder('/api/proje', d); await yenile(); cek(); } });
      const logo = (p) => dosyaSec('image/png,image/jpeg,image/webp', async (f) => { const v = new FormData(); v.append('dosya', f); try { await iste(`/api/proje/${p.id}/logo`, { yontem: 'POST', form: v }); await yenile(); cek(); bildir('Logo kaydedildi.', 'tamam'); } catch (e) { hataBildir(e); } });
      doldur(icerik, h('section', { class: 'kart dolgusuz' }, h('div', { class: 'kart-bas' }, h('h2', 'Müşteriler'), h('button', { class: 'dugme birincil', onclick: () => duzenle() }, ikon('arti'), 'Müşteri ekle')), h('div', { class: 'tablo-kap' }, h('table', h('thead', h('tr', ['Firma', 'Makine', 'Kullanıcı', 'Logo', ''].map((x) => h('th', x)))), h('tbody', projeler.map((p) => h('tr', h('td', h('b', p.ad), h('small', p.kod)), h('td', String(p.makine)), h('td', String(p.kullanici)), h('td', p.logo_medya_id ? h('img', { class: 'logo-kucuk', src: `/api/medya/${p.logo_medya_id}`, alt: p.ad }) : '–'), h('td', { class: 'islem' }, h('button', { class: 'dugme kucuk', onclick: () => logo(p) }, 'Logo'), h('button', { class: 'ikonlu', 'aria-label': 'Düzenle', onclick: () => duzenle(p) }, ikon('kalem')), h('button', { class: 'ikonlu', 'aria-label': 'Sil', onclick: async () => { const o = await onayla({ baslik: `${p.ad} silinsin mi?`, mesaj: `${p.makine} makine, ${p.kullanici} kullanıcı ve tüm geçmiş kalıcı olarak silinir.`, dugme: 'Kalıcı olarak sil', tehlikeli: true, yazdir: p.kod }); if (o) try { await sil(`/api/proje/${p.id}`, { onay: o }); await yenile(); cek(); } catch (e) { hataBildir(e); } } }, ikon('cop'))))))))),
      h('section', { class: 'kart' }, h('h2', 'Yedekleme'), h('div', { class: 'tehlike-satir' }, h('div', h('b', 'Yedek indir'), h('p', 'Tüm müşteriler, kullanıcılar ve geçmiş tek dosyada.')), h('a', { class: 'dugme', href: '/yedek/indir', download: '' }, ikon('indir'), 'İndir')),
        h('div', { class: 'tehlike-satir' }, h('div', h('b', 'Yedekten geri yükle'), h('p', 'Sunucudaki her şey seçtiğiniz dosyayla değişir. Dosya önce denetlenir, eski hali sunucuda saklanır.')), h('button', { class: 'dugme tehlike-cizgi', onclick: () => dosyaSec('.db', async (f) => { if (!await onayla({ baslik: 'Yedek geri yüklensin mi?', mesaj: `Tüm veriler “${f.name}” dosyasındaki hale döner.`, dugme: 'Geri yükle', tehlikeli: true, yazdir: 'GERİ YÜKLE' })) return; const v = new FormData(); v.append('dosya', f); try { await iste('/yedek/yukle', { yontem: 'POST', form: v }); bildir('Yedek geri yüklendi.', 'tamam'); await yenile(); cek(); } catch (e) { hataBildir(e); } }) }, ikon('yukle'), 'Dosya seç'))));
    } catch (e) { hataBildir(e); }
  };
  doldur(kap, h('header', { class: 'sayfa-bas' }, h('h1', 'Müşteriler ve yedek')), icerik);
  cek();
  return () => {};
}

/* ------------------------------------------------ PLC profilleri */
const TUR = [['coil', 'Bit, okunur ve yazılır (coil)'], ['discrete_input', 'Bit, yalnız okunur (discrete input)'], ['holding_register', 'Sayı, okunur ve yazılır (holding register)'], ['input_register', 'Sayı, yalnız okunur (input register)']];
const SAYMA = [['onluk', 'Onluk (0–9)'], ['sekizli', 'Sekizli (0–7), Delta X ve Y gibi']];
const VTIP = [['bool', 'Bit'], ['int', 'Tam sayı (16 bit)'], ['uint', 'Pozitif tam sayı (16 bit)'], ['float', 'Ondalıklı (32 bit)'], ['dint', 'Tam sayı (32 bit)'], ['udint', 'Pozitif tam sayı (32 bit)']];
export function plcSayfasi(kap) {
  const icerik = h('div', yukleniyor());
  const ornek = (b) => `${b.onek}10 → ${b.adres_tabani + (b.sayi_sistemi === 'sekizli' ? 8 : 10)}`;
  const kaldir = async (baslik, mesaj, yol) => { if (await onayla({ baslik, mesaj, dugme: 'Sil', tehlikeli: true })) try { await sil(yol); await cek(); } catch (e) { hataBildir(e); } };
  const profilForm = (p) => form({ baslik: p ? 'PLC profilini düzenle' : 'PLC profili ekle', deger: p || {}, alanlar: [{ ad: 'marka', etiket: 'Marka', ornek: 'Siemens' }, { ad: 'ad', etiket: 'Profil adı', ornek: 'Siemens S7-1200' }, { ad: 'aciklama', etiket: 'Açıklama', tip: 'uzun' }], kaydet: async (d) => { if (p) await degistir(`/api/plc-profil/${p.id}`, d); else await gonder('/api/plc-profil', d); await cek(); bildir('PLC profili kaydedildi.', 'tamam'); } });
  const bolgeForm = (p, b) => form({ baslik: b ? `${b.onek} adres kuralı` : 'Adres kuralı ekle', deger: b || { adres_tabani: 0 }, alanlar: [{ ad: 'onek', etiket: 'Harf', ornek: 'D', ipucu: 'PLC’deki adresin baştaki harfi. X21 için X.' }, { ad: 'adres_tabani', etiket: 'Başlangıç adresi', tip: 'sayi', ipucu: 'Bu bölgenin 0 numarasının Modbus adresi. PLC kılavuzunda yazar.' }, { ad: 'sayi_sistemi', etiket: 'Sayma şekli', tip: 'secim', secenekler: SAYMA }, { ad: 'modbus_fonksiyon', etiket: 'Bölge türü', tip: 'secim', secenekler: TUR }, { ad: 'varsayilan_veri_tipi', etiket: 'Veri tipi', tip: 'secim', secenekler: VTIP }, { ad: 'guven_notu', etiket: 'Not', ornek: 'Sahada doğrulandı' }], kaydet: async (d) => { if (b) await degistir(`/api/plc-profil/${p.id}/bolge/${b.id}`, d); else await gonder(`/api/plc-profil/${p.id}/bolge`, d); await cek(); bildir('Adres kuralı kaydedildi.', 'tamam'); } });
  const kart = (p) => h('section', { class: 'kart dolgusuz' },
    h('div', { class: 'kart-bas' }, h('div', h('h2', p.ad), h('p', { class: 'soluk' }, [p.aciklama, p.makine ? `${p.makine} makine kullanıyor.` : 'Kullanan makine yok.'].filter(Boolean).join(' '))),
      h('div', { class: 'islem' }, h('button', { class: 'dugme kucuk', onclick: () => bolgeForm(p) }, ikon('arti'), 'Adres kuralı'), h('button', { class: 'ikonlu', 'aria-label': `${p.ad}: düzenle`, onclick: () => profilForm(p) }, ikon('kalem')), h('button', { class: 'ikonlu', 'aria-label': `${p.ad}: sil`, onclick: () => kaldir(`${p.ad} silinsin mi?`, 'Profil ve adres kuralları silinir.', `/api/plc-profil/${p.id}`) }, ikon('cop')))),
    p.bolgeler.length ? h('div', { class: 'tablo-kap genis' }, h('table', h('thead', h('tr', ['Harf', 'Örnek', 'Tür', 'Kullanan tag', 'Not', ''].map((x) => h('th', x)))), h('tbody', p.bolgeler.map((b) => h('tr', h('td', h('b', b.onek)), h('td', { class: 'tek-satir' }, ornek(b)), h('td', TUR.find(([x]) => x === b.modbus_fonksiyon)?.[1] || b.modbus_fonksiyon), h('td', String(b.tag)), h('td', b.guven_notu || '–'), h('td', { class: 'islem' }, h('button', { class: 'ikonlu', 'aria-label': `${b.onek} kuralı: düzenle`, onclick: () => bolgeForm(p, b) }, ikon('kalem')), h('button', { class: 'ikonlu', 'aria-label': `${b.onek} kuralı: sil`, onclick: () => kaldir(`${b.onek} kuralı silinsin mi?`, 'Bu harfle yeni tag eklenemez.', `/api/plc-profil/${p.id}/bolge/${b.id}`) }, ikon('cop')))))))) : h('p', { class: 'kart-bos' }, 'Henüz adres kuralı yok.'));
  const cek = async () => { try { const { profiller } = await al('/api/plc-profilleri'); doldur(icerik, profiller.length ? profiller.map(kart) : h('section', { class: 'kart' }, bos('cip', 'PLC profili yok', 'Tag adreslerini X21, D100 gibi yazabilmek için bir profil ekleyin.'))); } catch (e) { hataBildir(e); } };
  doldur(kap, h('header', { class: 'sayfa-bas' }, h('div', h('h1', 'PLC profilleri'), h('p', { class: 'sayfa-alt' }, 'Tag eklerken yazılan X21, D100 gibi adreslerin Modbus karşılığı. Makine başka marka PLC kullanıyorsa gerekir.')), h('button', { class: 'dugme', onclick: () => profilForm() }, ikon('arti'), 'Profil ekle')), icerik);
  cek();
  return () => {};
}
export { simdi };
