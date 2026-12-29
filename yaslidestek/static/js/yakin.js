import { api, depo } from './api.js';
import { konus, sesiAc, sirenBaslat, sirenDurdur } from './alarm.js';
import { alan, anahtar, h, haber, is, kok, olayListesi, once, tarih, TUR } from './dom.js';
import { hesapBolumu } from './yasli.js';

let ben;
let veri = null;
let imza = '';
let calan = new Set();
let bildirimAcik = false;

export async function yakinBaslat(kullanici) {
  ben = kullanici;
  addEventListener('pointerdown', sesiAc);
  kok().replaceChildren(h('main', { className: 'yakin' }, h('div', { id: 'durumlar' }, h('p', { className: 'bos' }, 'Yükleniyor…')), alt()));
  await aboneDurumu();
  await yenile();
  setInterval(() => { if (!document.hidden) yenile(); }, 5000);
  document.addEventListener('visibilitychange', () => { if (!document.hidden) yenile(); });
}

const acikMi = (b) => !b.test && !b.goruldu_zamani && Date.now() - new Date(b.gonderim_zamani) < 86400000;

async function yenile() {
  try { veri = await api('GET', '/izlenenler'); } catch (x) {
    if (x.kod === 401) location.reload();
    const y = document.getElementById('baglanti') ?? h('p', { id: 'baglanti', className: 'uyarilar' });
    y.textContent = 'Sunucuya ulaşılamıyor. Aşağıdaki bilgiler güncel olmayabilir.';
    document.getElementById('durumlar').prepend(y);
    imza = '';
    return;
  }
  const acik = veri.kisiler.flatMap((k) => k.bildirimler.filter((b) => acikMi(b) && b.durum !== 'kullanici_iyi').map((b) => ({ k, b })));
  const yeni = acik.filter(({ b }) => !calan.has(b.bildirim_id));
  if (yeni.length) {
    yeni.forEach(({ b }) => calan.add(b.bildirim_id));
    sirenBaslat();
    konus(`${yeni[0].k.ad} için acil durum bildirimi.`);
  }
  if (!acik.length) sirenDurdur();
  const s = JSON.stringify([veri.kisiler, bildirimAcik, Math.floor(Date.now() / 60000)]);
  if (s !== imza) { imza = s; ciz(); }
}

function ciz() {
  const kisiler = veri.kisiler;
  const acik = kisiler.flatMap((k) => k.bildirimler.filter(acikMi).map((b) => uyari(k, b)));
  document.getElementById('durumlar').replaceChildren(
    ...acik,
    h('h1', {}, kisiler.length ? 'Yakınlarınız' : 'Yakınınıza bağlanın'),
    !bildirimAcik ? h('div', { className: 'bildirim-ac' }, h('p', {}, 'Uygulama kapalıyken haber almak için telefon bildirimlerini açın.'), h('button', { onclick: is(aboneOl) }, 'Bildirimleri aç')) : '',
    ...kisiler.map(kisi));
  document.getElementById('davet').open = !kisiler.length;
}

function uyari(k, b) {
  const iyi = b.durum === 'kullanici_iyi';
  return h('article', { className: iyi ? 'alarm-kart iyi' : 'alarm-kart', role: 'alert' },
    h('h2', {}, iyi ? `${k.ad} iyi olduğunu bildirdi` : TUR[b.olay_turu]),
    h('p', { className: 'kim' }, `${k.ad} ${k.soyad}`),
    h('p', {}, tarih(b.olay_zamani), iyi ? '. Yine de aramak isteyebilirsiniz.' : ''),
    h('p', {}, b.enlem !== null ? h('a', { href: `https://www.google.com/maps?q=${b.enlem},${b.boylam}`, target: '_blank', rel: 'noopener noreferrer' }, 'Yaklaşık konumu haritada aç') : 'Konum paylaşılmadı.'),
    h('div', { className: 'yan' },
      h('a', { className: 'dugme', href: `tel:${k.telefon}` }, 'Ara'),
      h('button', { className: 'ikincil', onclick: is(async () => { sirenDurdur(); await api('POST', `/bildirimler/${b.bildirim_id}/goruldu`); await yenile(); }) }, 'Gördüm')),
    !iyi && h('small', {}, 'Bu bir olasılıktır, kesin düşme tespiti değildir. Ulaşamazsanız 112’yi arayın.'));
}

function kisi(k) {
  const c = k.cihaz;
  const kopuk = !c || Date.now() - new Date(c.son_baglanti) > 180000;
  const durum = !c ? 'Henüz cihaz bağlanmadı' : kopuk ? `Cihazdan haber yok. Son bağlantı ${once(c.son_baglanti)}` : c.izliyor ? 'Sistem açık, izleniyor' : 'Sistem kapalı';
  const son = k.bildirimler[0];
  const gecmis = h('div', {});
  return h('article', { className: 'kisi' },
    h('h2', {}, `${k.ad} ${k.soyad}`),
    h('p', { className: !kopuk && c.izliyor ? 'tamam' : 'bekliyor' }, durum),
    c && !kopuk && c.pil_durumu !== null && h('p', {}, `Pil %${c.pil_durumu}`),
    son && h('p', {}, son.test ? `Test bildirimi geldi, ${once(son.gonderim_zamani)}. Acil durum yok.` : `Son uyarı: ${TUR[son.olay_turu]}, ${once(son.olay_zamani)}`),
    h('div', { className: 'yan' },
      h('a', { className: 'dugme', href: `tel:${k.telefon}` }, 'Ara'),
      k.gecmis_izni ? h('button', { className: 'ikincil', onclick: is(async () => { gecmis.replaceChildren(olayListesi(await api('GET', `/izlenenler/${k.yakin_id}/olaylar`))); }) }, 'Geçmişi göster') : ''),
    gecmis,
    anahtar('Bildirim al', 'Kapatırsanız acil durumda size haber gelmez.', k.bildirim_izni, async (a) => { await api('PATCH', `/izlenenler/${k.yakin_id}`, { bildirim_izni: a }); await yenile(); }));
}

function alt() {
  const form = h('form', { onsubmit: is(async () => { await api('POST', '/davet/kabul', { kod: form.elements.kod.value }); form.reset(); haber('Yakınınıza bağlandınız.'); await yenile(); }) },
    alan('Davet kodu', 'kod', { autocomplete: 'off', maxLength: 20 }), h('button', { type: 'submit' }, 'Bağlan'));
  return [
    h('details', { id: 'davet' }, h('summary', {}, 'Davet koduyla bağlan'), h('p', {}, 'Yakınınız kendi uygulamasında Ayarlar’dan sizi ekler ve bir davet kodu gönderir.'), form),
    hesapBolumu(ben, async (v) => { Object.assign(ben, await api('PATCH', '/ben', v)); depo.yaz('ben', ben); })];
}

// --- Telefon bildirimleri -------------------------------------------------
async function aboneDurumu() {
  const s = await (await navigator.serviceWorker?.getRegistration())?.pushManager?.getSubscription();
  bildirimAcik = !!s && Notification.permission === 'granted';
  if (bildirimAcik) api('POST', '/push/abone', s.toJSON()).catch(() => {});
}

async function aboneOl() {
  if (!('PushManager' in window)) {
    throw new Error(/iPhone|iPad/.test(navigator.userAgent) ? 'iPhone’da önce Paylaş menüsünden “Ana Ekrana Ekle” deyin, uygulamayı oradan açın.' : 'Bu tarayıcı telefon bildirimlerini desteklemiyor.');
  }
  if (await Notification.requestPermission() !== 'granted') throw new Error('Bildirim izni verilmedi. Tarayıcı ayarlarından izin verin.');
  const { anahtar: a } = await api('GET', '/push/anahtar');
  const ham = Uint8Array.from(atob(a.replace(/-/g, '+').replace(/_/g, '/')), (x) => x.charCodeAt(0));
  const kayit = await navigator.serviceWorker.ready;
  let s;
  try { s = await kayit.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: ham }); } catch { throw new Error('Tarayıcı bildirim servisine bağlanamadı. Chrome, Edge ya da Firefox ile deneyin.'); }
  await api('POST', '/push/abone', s.toJSON());
  bildirimAcik = true;
  haber('Bildirimler açıldı.');
  await yenile();
}
