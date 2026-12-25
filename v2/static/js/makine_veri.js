import { al, gonder } from './api.js';
import { bildir, hataBildir } from './bilesen.js';
import { degerYaz } from './yardim.js';

const BEKLEYEN = new Set(['bekliyor', 'gonderildi']);
const ESKI_SN = 60;

export class MakineVeri {
  constructor(id) { this.id = id; this.dinleyen = new Set(); this.benim = new Set(); this.canli = null; this.kopuk = false; this.acik = true; }

  async yukle() {
    const v = await al(`/api/m/${this.id}/panel`);
    Object.assign(this, { panel: v.panel, surum: v.surum, kurallar: v.kurallar, makine: v.makine, tagler: new Map(v.tagler.map((t) => [t.id, t])) });
    await this.cek();
    this.gorunur = () => { if (!document.hidden) this.simdiCek(); };
    document.addEventListener('visibilitychange', this.gorunur);
    this.planla();
    return this;
  }
  dinle(f) { this.dinleyen.add(f); if (this.canli) f(this); return () => this.dinleyen.delete(f); }
  duyur() { for (const f of [...this.dinleyen]) f(this); }
  kapat() { this.acik = false; clearTimeout(this.z); document.removeEventListener('visibilitychange', this.gorunur); this.dinleyen.clear(); }

  planla() {
    clearTimeout(this.z);
    if (!this.acik) return;
    const ms = document.hidden ? 20000 : this.canli?.komutlar.some((k) => BEKLEYEN.has(k.durum)) ? 1000 : 2500;
    this.z = setTimeout(async () => { await this.cek(); this.planla(); }, ms);
  }
  async simdiCek() { await this.cek(); this.planla(); }

  async cek() {
    if (!this.acik) return;
    try {
      const v = await al(`/api/m/${this.id}/canli`);
      if (!this.acik) return;
      this.canli = v; this.kopuk = false;
      this.sonuclariBildir();
    } catch (e) {
      if (e.kod === 401) return this.kapat();
      if (!this.canli) throw e;
      this.kopuk = true;
    }
    this.duyur();
  }

  sonuclariBildir() {
    for (const k of this.canli.komutlar) {
      if (BEKLEYEN.has(k.durum) || !this.benim.delete(k.id)) continue;
      const t = this.tagler.get(k.tag_id), ad = t?.gorunen_ad || 'Komut';
      if (k.durum === 'dogrulandi') bildir(`${ad}: ${degerYaz(t, k.deger)}${t?.birim ? ' ' + t.birim : ''}. Makine onayladı.`, 'tamam', 3000);
      else if (k.durum !== 'iptal') bildir(`${ad}: ${k.neden}.`.replace('..', '.'), 'hata', 8000);
    }
  }

  deger(tag) { return this.canli?.degerler[tag]?.[0] ?? null; }
  sayi(tag) { const v = this.deger(tag); return v == null || v === '' ? null : Number(v); }
  acikMi(tag) { return this.deger(tag) === '1'; }
  get cevrimici() { return !this.kopuk && !!this.canli?.durum.cevrimici; }
  eski(tag) { const y = this.canli?.degerler[tag]?.[1]; return !this.cevrimici || y == null || y > ESKI_SN; }
  bekleyen(tag) { return this.canli?.komutlar.findLast((k) => k.tag_id === tag && BEKLEYEN.has(k.durum)) || null; }
  kilit(tag, deger) { return this.canli?.kilitler[tag]?.find((k) => k.yazilan == null || k.yazilan === String(deger))?.mesaj || null; }

  async yaz(tag, deger) {
    try {
      const { komut } = await gonder(`/api/m/${this.id}/yaz`, { tag, deger });
      this.benim.add(komut.id);
      this.canli.komutlar.push(komut);
      this.duyur(); this.planla();
      return true;
    } catch (e) { hataBildir(e); return false; }
  }
}
