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

/** Ölçüm kaydını inceler: en sert çarpmanın önü ve arkasındaki dört ölçü. */
export function incele(iz) {
  if (iz.length < 20) return null;
  const g = iz.map(([, x, y, z]) => Math.hypot(x, y, z));
  const k = g.indexOf(Math.max(...g));
  const tk = iz[k][0];
  const arasi = (a, b) => iz.map((o, i) => i).filter((i) => iz[i][0] >= tk + a && iz[i][0] < tk + b);
  const ort = (l) => [1, 2, 3].map((e) => l.reduce((s, i) => s + iz[i][e], 0) / l.length);
  const sonra = arasi(1000, 3000);
  const sakin = arasi(-3000, -300).filter((i) => g[i] > 0.8 && g[i] < 1.2);
  const o = { hiz: (iz.length - 1) * 1000 / (iz.at(-1)[0] - iz[0][0]), dip: Math.min(...arasi(-1000, 1).map((i) => g[i])), tepe: g[k],
    tamam: iz.at(-1)[0] >= tk + 3000 && sonra.length >= 10, oynama: null, aci: null };
  if (sonra.length) {
    const m = sonra.reduce((s, i) => s + g[i], 0) / sonra.length;
    o.oynama = Math.sqrt(sonra.reduce((s, i) => s + (g[i] - m) ** 2, 0) / sonra.length);
    if (sakin.length) {
      const [a, b] = [ort(sakin), ort(sonra)];
      const c = (a[0] * b[0] + a[1] * b[1] + a[2] * b[2]) / (Math.hypot(...a) * Math.hypot(...b));
      o.aci = (Math.acos(Math.max(-1, Math.min(1, c))) * 180) / Math.PI;
    }
  }
  return o;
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
