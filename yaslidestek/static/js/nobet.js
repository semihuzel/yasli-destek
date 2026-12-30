// Telefon sensörü ve olay kuyruğu. Olaylar localStorage'da durur: sayfa yenilense ya da
// internet kesilse de geri sayım ve bildirim isteği kaybolmaz.
import { api, depo } from './api.js';
import { Tespit } from './tespit.js';

export const durum = {
  izliyor: false, sensor: null, cevrimici: navigator.onLine, pil: null, sarjda: false, sonHareket: Date.now(),
  esikler: depo.al('esikler', { iptal_suresi_sn: 20, acil_suresi_sn: 5, kritik_pil: 15 }),
};
let ben;
let degisti = () => {};
let tespit;
let sonOrnek = 0;
let sonIz = 0;
let iz = [];
let kilit = null;
let olaylar = depo.al('olaylar', []);
let esitleniyor = false;
let konum = null;
let olcum = null; // ölçüm sırasında ham örnekler; bu sırada alarm verilmez

const kaydet = () => depo.yaz('olaylar', olaylar.map(({ sunucu, ...o }) => o));
export const aktif = () => olaylar.find((o) => o.asama !== 'iptal') ?? null;

// --- Olay -----------------------------------------------------------------
export function olayBaslat(tur) {
  const a = aktif();
  if (a?.asama === 'sayim') {
    if (tur === 'acil_yardim' && a.tur !== tur) { a.tur = tur; a.baslangic = Date.now(); a.sure = durum.esikler.acil_suresi_sn; bitir(); }
    return;
  }
  if (a) { if (tur !== 'acil_yardim') return; a.asama = 'iptal'; a.birak = true; }
  const kimlik = crypto.randomUUID?.() ?? Array.from(crypto.getRandomValues(new Uint8Array(16)), (x) => x.toString(16)).join('');
  olaylar.push({
    istemci: kimlik, tur, baslangic: Date.now(), asama: 'sayim',
    sure: tur === 'acil_yardim' ? durum.esikler.acil_suresi_sn : durum.esikler.iptal_suresi_sn,
    iz: tur === 'olasi_dusme' ? iz.slice() : [],
  });
  konum = null;
  if (ben.konum_izni) navigator.geolocation?.getCurrentPosition((k) => { konum = { enlem: k.coords.latitude, boylam: k.coords.longitude }; }, () => {}, { timeout: 8000, maximumAge: 120000, enableHighAccuracy: true });
  bitir();
}
export function olayIptal(neden) {
  const a = aktif();
  if (!a) return;
  a.asama = 'iptal';
  a.neden = neden;
  bitir();
}
export function hemenGonder() {
  const a = aktif();
  if (a?.asama === 'sayim') { a.asama = 'doldu'; bitir(); }
}
function bitir() { kaydet(); degisti(); esitle(); }

export async function esitle() {
  if (esitleniyor) return;
  esitleniyor = true;
  try {
    for (const o of [...olaylar]) await birini(o);
    if (!olaylar.length) {
      const s = await api('GET', '/olaylar/aktif'); // ESP32 cihazından gelen alarm telefonda da görünsün
      if (s && !olaylar.length) {
        const sayim = s.durum === 'geri_sayim';
        olaylar.push({ sunucuId: s.olay_id, tur: s.olay_turu, sunucu: s, asama: sayim ? 'sayim' : 'doldu', gonderildi: !sayim, uzak: true,
          sure: s.kalan_sn, baslangic: Date.now() });
        kaydet();
      }
    }
    durum.cevrimici = true;
  } catch (x) {
    if (x.kod === 0) durum.cevrimici = false;
    else if (x.kod === 401) location.reload();
  } finally { esitleniyor = false; degisti(); }
}

async function birini(o) {
  const cikar = () => { olaylar = olaylar.filter((x) => x !== o); kaydet(); };
  try {
    if (!o.sunucuId) {
      const iptal = o.asama === 'iptal' && !o.birak;
      const y = await api('POST', '/olaylar', { tur: o.tur, istemci_id: o.istemci, gecen_sn: Math.min(86400, Math.max(0, Math.floor((Date.now() - o.baslangic) / 1000))),
        cihaz_id: depo.al('cihaz') ?? undefined, ornekler: o.iz, iptal, neden: o.neden, ...konum });
      o.sunucuId = y.olay_id;
      o.sunucu = y;
      delete o.iz;
      kaydet();
    }
    const yol = `/olaylar/${o.sunucuId}`;
    if (o.birak) { if (!o.gonderildi) await api('POST', `${yol}/gonder`, { ...konum }); return cikar(); }
    if (o.asama === 'iptal') { await api('POST', `${yol}/iptal`, { neden: o.neden }); return cikar(); }
    if (o.asama === 'doldu' && !o.gonderildi) {
      o.sunucu = await api('POST', `${yol}/gonder`, { ...konum });
      o.gonderildi = true;
      kaydet();
    } else o.sunucu = await api('GET', yol);
    if (['iptal_edildi', 'kullanici_iyi'].includes(o.sunucu.durum) && o.asama !== 'iptal') return cikar();
    if (o.sunucu.durum.startsWith('bildirim') && o.asama === 'sayim') { o.asama = 'doldu'; o.gonderildi = true; kaydet(); }
  } catch (x) {
    // Kayıt silinmiş ya da geçersizse kuyruğu tıkamasın.
    if ([400, 404].includes(x.kod)) return cikar();
    throw x;
  }
}

// --- Sensör ---------------------------------------------------------------
function hareket(e) {
  const a = e.accelerationIncludingGravity;
  if (!a || a.x === null) return;
  const t = performance.now();
  const [x, y, z] = [a.x, a.y, a.z].map((v) => v / 9.80665);
  sonOrnek = t;
  if (olcum) { olcum.push([Math.round(t), x, y, z]); return; }
  if (!durum.sensor) { durum.sensor = true; degisti(); }
  if (t - sonIz >= 100) {
    const o = iz.at(-1);
    if (o && Math.hypot(x - o[0], y - o[1], z - o[2]) > 0.06) durum.sonHareket = Date.now();
    sonIz = t;
    iz.push([x, y, z].map((v) => Math.max(-32, Math.min(32, Math.round(v * 1000) / 1000))));
    if (iz.length > 100) iz.shift();
  }
  if (tespit.ekle(t, x, y, z)) olayBaslat('olasi_dusme');
}

async function sensorIzni() {
  if (!('DeviceMotionEvent' in window)) { durum.sensor = false; throw new Error('Bu cihazda hareket sensörü yok. Yardım düğmesi yine çalışır.'); }
  if (DeviceMotionEvent.requestPermission && await DeviceMotionEvent.requestPermission() !== 'granted') {
    throw new Error('Hareket izni verilmedi. Düşmeyi algılamak için izin verin.');
  }
}

export const OLCUM_SN = 12;
/** Alarm vermeden ham hareket kaydı alır; sonucu ölçüm ekranı yorumlar. */
export async function olcumYap(basladi) {
  await sensorIzni();
  await telefonuKaydet().catch(() => {});
  await durumGonder();
  olcum = [];
  if (!durum.izliyor) addEventListener('devicemotion', hareket);
  basladi();
  await new Promise((r) => setTimeout(r, OLCUM_SN * 1000));
  const kayit = olcum;
  olcum = null;
  if (!durum.izliyor) removeEventListener('devicemotion', hareket);
  else { tespit = new Tespit(durum.esikler); durum.sonHareket = Date.now(); }
  if (kayit.length < 20) throw new Error('Sensörden veri gelmedi. Ekran açık kalmalı; tarayıcının hareket sensörü iznini kontrol edin.');
  return kayit;
}

export async function izlemeyiBaslat() {
  await sensorIzni();
  tespit = new Tespit(durum.esikler);
  durum.izliyor = true;
  durum.sensor = null;
  durum.sonHareket = Date.now();
  sonOrnek = performance.now();
  addEventListener('devicemotion', hareket);
  ekraniAcikTut();
  await telefonuKaydet().catch(() => {});
  degisti();
  durumGonder();
}
export function izlemeyiDurdur() {
  removeEventListener('devicemotion', hareket);
  durum.izliyor = false;
  durum.sensor = null;
  iz = [];
  kilit?.release();
  kilit = null;
  degisti();
  durumGonder();
}
async function ekraniAcikTut() {
  try { kilit = await navigator.wakeLock?.request('screen'); } catch { kilit = null; }
}

async function telefonuKaydet() {
  if (depo.al('cihaz')) return;
  let seri = depo.al('seri');
  if (!seri) { seri = `telefon-${Math.random().toString(36).slice(2, 10)}`; depo.yaz('seri', seri); }
  depo.yaz('cihaz', (await api('POST', '/cihazlar', { cihaz_turu: 'telefon', seri_no: seri })).cihaz_id);
}

export async function durumGonder() {
  const cihaz = depo.al('cihaz');
  if (!cihaz) return;
  try {
    const y = await api('POST', '/cihaz/durum', { cihaz_id: cihaz, pil: durum.pil, sensor_tamam: !!durum.sensor, izliyor: durum.izliyor && !!durum.sensor });
    durum.esikler = y.esikler;
    durum.seviyeler = y.seviyeler;
    if (tespit) tespit.esik = y.esikler;
    depo.yaz('esikler', y.esikler);
    durum.cevrimici = true;
  } catch (x) {
    if (x.kod === 0) durum.cevrimici = false;
    if (x.kod === 404) localStorage.removeItem('yd.cihaz'); // cihaz listeden kaldırılmış
  }
  degisti();
}

export function nobetBaslat(kullanici, geri) {
  ben = kullanici;
  degisti = geri;
  navigator.getBattery?.().then((p) => {
    const oku = () => { durum.pil = Math.round(p.level * 100); durum.sarjda = p.charging; degisti(); };
    p.addEventListener('levelchange', oku);
    p.addEventListener('chargingchange', oku);
    oku();
  });
  addEventListener('online', () => esitle());
  addEventListener('offline', () => { durum.cevrimici = false; degisti(); });
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState !== 'visible') return;
    sonOrnek = performance.now();
    if (durum.izliyor) ekraniAcikTut();
    esitle();
  });
  setInterval(() => {
    const a = aktif();
    if (a?.asama === 'sayim' && Date.now() - a.baslangic >= a.sure * 1000) { a.asama = 'doldu'; bitir(); }
    if (!durum.izliyor || document.hidden) return;
    const veri = performance.now() - sonOrnek < 4000;
    if (!veri && durum.sensor !== false) { durum.sensor = false; degisti(); durumGonder(); }
    if (ben.hareketsizlik_dk && durum.sensor && !a && Date.now() - durum.sonHareket > ben.hareketsizlik_dk * 60000) {
      durum.sonHareket = Date.now();
      olayBaslat('hareketsizlik');
    }
  }, 250);
  let tur = 0;
  setInterval(() => { if (olaylar.length || ++tur % 5 === 0) esitle(); }, 1000);
  setInterval(() => { if (durum.izliyor) durumGonder(); }, 60000);
  esitle();
}
