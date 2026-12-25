export class ApiHatasi extends Error {
  constructor(mesaj, kod) { super(mesaj); this.kod = kod; }
}
let oturumBitti = () => {};
export const oturumBitince = (f) => { oturumBitti = f; };

export async function iste(yol, { yontem = 'GET', veri, form, sinyal } = {}) {
  const basliklar = { 'X-Oventech': '1' };
  if (veri !== undefined) basliklar['Content-Type'] = 'application/json';
  let r;
  try {
    r = await fetch(yol, { method: yontem, headers: basliklar, body: form || (veri !== undefined ? JSON.stringify(veri) : undefined), signal: sinyal || AbortSignal.timeout(form ? 300000 : 20000) });
  } catch (e) {
    if (e.name === 'AbortError') throw e;
    throw new ApiHatasi('Sunucuya ulaşılamıyor. İnternet bağlantınızı denetleyin.', 0);
  }
  const v = await r.json().catch(() => null);
  if (!r.ok) {
    if (r.status === 401 && yol !== '/api/giris') oturumBitti();
    throw new ApiHatasi(v?.hata || `Sunucu hatası (${r.status}).`, r.status);
  }
  return v;
}
export const al = (y, s) => iste(y, s);
export const gonder = (y, veri = {}) => iste(y, { yontem: 'POST', veri });
export const degistir = (y, veri = {}) => iste(y, { yontem: 'PUT', veri });
export const sil = (y, veri = {}) => iste(y, { yontem: 'DELETE', veri });
