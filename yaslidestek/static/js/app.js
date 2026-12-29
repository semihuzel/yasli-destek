import { api, depo } from './api.js';
import { h, haber, kok } from './dom.js';
import { girisEkrani } from './giris.js';
import { yasliBaslat } from './yasli.js';
import { yakinBaslat } from './yakin.js';
import { yonetimBaslat } from './yonetim.js';

// Davet kodu # sonrasında taşınır; sunucu kayıtlarına düşmez.
const davetEsle = location.hash.match(/^#davet=([A-Za-z0-9]{6,20})$/);
let davet = davetEsle?.[1] ?? null;
if (davet) history.replaceState(null, '', '/');

async function girildi(ben) {
  depo.yaz('ben', ben);
  if (davet) {
    if (ben.rol === 'yakin') {
      try { await api('POST', '/davet/kabul', { kod: davet }); haber('Yakınınıza bağlandınız.'); } catch (x) { haber(x.message, true); }
    } else haber('Davet kodunu kullanmak için “Bir yakınım için” türünde bir hesap açın.', true);
    davet = null;
  }
  ({ kullanici: yasliBaslat, yakin: yakinBaslat, yonetici: yonetimBaslat })[ben.rol](ben);
}

export async function cikis() {
  const abone = await (await navigator.serviceWorker?.getRegistration())?.pushManager?.getSubscription();
  await api('POST', '/cikis', { push_uc_nokta: abone?.endpoint });
  await abone?.unsubscribe();
  depo.temizle();
  location.replace('/');
}

async function basla() {
  navigator.serviceWorker?.register('/sw.js').catch(() => {});
  try {
    await girildi(await api('GET', '/ben'));
  } catch (x) {
    const ben = depo.al('ben');
    if (x.kod === 401) { depo.temizle(); girisEkrani(girildi, davet); }
    else if (x.kod === 0 && ben) girildi(ben); // çevrimdışı: yerel alarm yine çalışsın
    else kok().replaceChildren(h('main', { className: 'yukleniyor' }, h('p', {}, x.message), h('button', { onclick: () => location.reload() }, 'Tekrar dene')));
  }
}
basla();
