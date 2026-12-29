// Eşik tabanlı düşme şüphesi algılayıcısı. firmware/yasli_destek/tespit.h ile aynı mantık.
export const VARSAYILAN = { serbest_dusme_g: 0.5, carpma_g: 2.5, durus_acisi: 45, hareketsizlik_std_g: 0.15 };

export class Tespit {
  constructor(esik = {}) {
    this.esik = { ...VARSAYILAN, ...esik };
    this.ref = null;
    this.dusmeT = null;
    this.carpmaT = null;
  }

  /** İvme g cinsinden, zaman ms. Düşme şüphesi oluştuğunda bir kez true döner. */
  ekle(t, x, y, z) {
    const e = this.esik;
    const g = Math.hypot(x, y, z);
    if (!this.ref) { this.ref = [x, y, z]; this.onceki = t; }
    const dt = t - this.onceki;
    this.onceki = t;

    if (this.carpmaT === null) {
      if (g < e.serbest_dusme_g) this.dusmeT = t;
      else if (g > 0.8 && g < 1.2) {
        const k = Math.min(1, dt / 1000);
        this.ref = [x, y, z].map((v, i) => this.ref[i] + (v - this.ref[i]) * k);
      }
      if (this.dusmeT !== null && t - this.dusmeT > 1000) this.dusmeT = null;
      if (this.dusmeT !== null && g >= e.carpma_g) {
        this.carpmaT = t;
        this.dusmeT = null;
        this.n = 0;
        this.top = [0, 0, 0, 0, 0];
      }
      return false;
    }

    const gecen = t - this.carpmaT;
    if (gecen < 1000) return false;
    if (gecen < 3000) {
      this.n++;
      [x, y, z, g, g * g].forEach((v, i) => { this.top[i] += v; });
      return false;
    }
    this.carpmaT = null;
    if (this.n < 10) return false;
    const [mx, my, mz, ort, kare] = this.top.map((v) => v / this.n);
    const std = Math.sqrt(Math.max(0, kare - ort * ort));
    const [rx, ry, rz] = this.ref;
    const carpim = Math.hypot(mx, my, mz) * Math.hypot(rx, ry, rz);
    if (carpim <= 0) return false;
    const c = Math.max(-1, Math.min(1, (mx * rx + my * ry + mz * rz) / carpim));
    return std < e.hareketsizlik_std_g && (Math.acos(c) * 180) / Math.PI >= e.durus_acisi;
  }
}

/** Tatbikat için örnek düşme hareketi: ayakta durma, serbest düşme, çarpma, yatay hareketsizlik. */
export function ornekDusme() {
  const iz = [];
  for (let t = 0; t < 6000; t += 20) {
    if (t < 2000) iz.push([t, 0, 1, 0]);
    else if (t < 2300) iz.push([t, 0.1, 0.2, 0.1]);
    else if (t < 2360) iz.push([t, 2.5, 1, 1.5]);
    else iz.push([t, 0.98, 0.1, 0.1]);
  }
  return iz;
}
