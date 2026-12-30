import { api, depo } from './api.js';
import { cikis } from './app.js';
import { dinle, dinlemeyiBirak, konus, sesiAc, sesliYanitVar, sesSeviyesi, sirenBaslat, sirenDurdur } from './alarm.js';
import { alan, anahtar, bildirimMetni, h, haber, is, kok, olayListesi, once, sor, TUR } from './dom.js';
import { gizlilikGoster } from './gizlilik.js';
import { aktif, durum, durumGonder, hemenGonder, izlemeyiBaslat, izlemeyiDurdur, nobetBaslat, olayBaslat, olayIptal, olcumYap, OLCUM_SN } from './nobet.js';
import { incele, ornekDusme, Tespit } from './tespit.js';

let ben;
let sayfa = 'ana';
let yakinlar = depo.al('yakinlar', []);

export function yasliBaslat(kullanici) {
  ben = kullanici;
  sesSeviyesi(ben.ses_seviyesi);
  addEventListener('pointerdown', sesiAc);
  nobetBaslat(ben, yenile);
  setInterval(alarmCiz, 200);
  yakinlariAl().catch(() => {});
  ciz();
}

async function yakinlariAl() {
  yakinlar = await api('GET', '/yakinlar');
  depo.yaz('yakinlar', yakinlar);
  if (sayfa === 'ana') yenile();
}

function ciz() {
  const icerik = h('main', { className: `yasli ${sayfa}` });
  const sekme = (ad, etiket) => h('button', { 'aria-current': sayfa === ad ? 'page' : null, onclick: () => { sayfa = ad; ciz(); } }, etiket);
  kok().replaceChildren(icerik, h('nav', { 'aria-label': 'Ana menü' }, sekme('ana', 'Ana ekran'), sekme('gecmis', 'Geçmiş'), sekme('ayarlar', 'Ayarlar')));
  scrollTo(0, 0);
  ({ ana, gecmis, ayarlar })[sayfa](icerik);
}

// --- Ana ekran ------------------------------------------------------------
let sonCizim = '';
let kritikUyarildi = false;
function yenile() {
  if (durum.pil !== null && durum.pil <= durum.esikler.kritik_pil && !durum.sarjda) {
    if (!kritikUyarildi) { kritikUyarildi = true; konus('Telefonun pili azaldı. Lütfen şarja takın.'); }
  } else kritikUyarildi = false;
  document.documentElement.dataset.izliyor = durum.izliyor && durum.sensor !== false ? 'evet' : 'hayir';
  if (sayfa !== 'ana') return;
  const m = document.querySelector('main.ana');
  if (!m) return;
  const imza = JSON.stringify([durum.izliyor, durum.sensor, durum.cevrimici, durum.pil, durum.sarjda, yakinlar, uzunHareketsiz()]);
  if (imza === sonCizim) return;
  sonCizim = imza;
  ana(m);
}
const uzunHareketsiz = () => durum.izliyor && durum.sensor && Date.now() - durum.sonHareket > 10 * 60000;

function ana(m) {
  const calisiyor = durum.izliyor && durum.sensor !== false;
  const uyarilar = [];
  if (durum.izliyor && durum.sensor === false) uyarilar.push('Hareket sensöründen veri gelmiyor. Düşme algılanamaz, yardım düğmesi çalışır.');
  if (!durum.cevrimici) uyarilar.push('İnternet yok. Sesli alarm çalışır ama yakınlarınıza haber gidemez.');
  if (durum.pil !== null && durum.pil <= durum.esikler.kritik_pil && !durum.sarjda) uyarilar.push(`Pil yüzde ${durum.pil}. Telefonu şarja takın.`);
  if (!yakinlar.some((y) => y.bagli && y.bildirim_izni)) uyarilar.push('Haber verilecek yakınınız yok. Ayarlar’dan ekleyin ve daveti kabul etmesini isteyin.');
  if (uzunHareketsiz()) uyarilar.push('Telefon 10 dakikadır kıpırdamadı. Üzerinizde mi?');

  m.replaceChildren(
    h('header', {},
      h('h1', {}, calisiyor ? 'Sistem açık' : 'Sistem kapalı'),
      h('p', {}, calisiyor ? 'Hareketiniz izleniyor. Bu ekran açık kalsın, telefon üzerinizde olsun.' : 'Düşmeyi algılaması için sistemi başlatın.'),
      h('button', { className: 'ikincil', onclick: is(async () => { if (durum.izliyor) izlemeyiDurdur(); else { await izlemeyiBaslat(); konus('Sistem açıldı.'); } }) }, durum.izliyor ? 'Sistemi durdur' : 'Sistemi başlat')),
    uyarilar.length ? h('ul', { className: 'uyarilar', role: 'status' }, uyarilar.map((u) => h('li', {}, u))) : '',
    h('button', { className: 'acil', onclick: () => olayBaslat('acil_yardim') }, h('strong', {}, 'Acil yardım'), h('span', {}, 'Dokunun, yakınlarınıza haber gitsin')),
    h('dl', { className: 'gosterge' },
      h('div', {}, h('dt', {}, 'Pil'), h('dd', {}, durum.pil === null ? 'Bilinmiyor' : `%${durum.pil}${durum.sarjda ? ', şarjda' : ''}`)),
      h('div', {}, h('dt', {}, 'Bağlantı'), h('dd', {}, durum.cevrimici ? 'Var' : 'Yok')),
      h('div', {}, h('dt', {}, 'Ses'), h('dd', {}, `%${ben.ses_seviyesi}`))));
}

// --- Alarm ekranı ---------------------------------------------------------
let tatbikat = null;
let ekran = { imza: '', olay: null };

function alarmCiz() {
  const kutu = document.getElementById('alarm');
  const o = tatbikat ?? aktif();
  if (!o) {
    if (ekran.olay) {
      sirenDurdur(); dinlemeyiBirak(); kutu.hidden = true; kok().inert = false;
      ekran = { imza: '', olay: null };
      if (sayfa === 'gecmis') ciz();
    }
    return;
  }
  const kalan = Math.max(0, o.sure - (Date.now() - o.baslangic) / 1000);
  if (tatbikat && o.asama === 'sayim' && kalan === 0) tatbikatBitti();
  const bildirimler = o.sunucu?.bildirimler ?? [];
  const imza = JSON.stringify([o.istemci ?? o.sunucuId, o.asama, o.tur, o.asama === 'doldu' && [o.gonderildi, durum.cevrimici, o.sunucu?.durum, bildirimler]]);
  if (imza !== ekran.imza) {
    const yeni = ekran.olay !== o;
    const asamaDegisti = yeni || ekran.asama !== o.asama;
    ekran = { ...ekran, imza, olay: o, asama: o.asama };
    kutu.hidden = false;
    kok().inert = true;
    kutu.className = o.asama;
    (o.asama === 'sayim' ? sayimEkrani : sonucEkrani)(kutu, o, bildirimler);
    if (asamaDegisti) { sesVer(o); kutu.querySelector('button')?.focus(); }
    const gorenler = bildirimler.filter((b) => b.goruldu_zamani).map((b) => b.ad).join(', ');
    if (gorenler && gorenler !== ekran.gorenler) { ekran.gorenler = gorenler; konus(`${gorenler} bildirimi gördü.`); }
  }
  if (o.asama === 'sayim') {
    kutu.querySelector('.sayi').textContent = Math.ceil(kalan);
    kutu.querySelector('.dolum').style.transform = `scaleY(${kalan / o.sure})`;
  }
}

function sesVer(o) {
  if (o.asama === 'sayim') {
    sirenBaslat();
    konus(o.tatbikat ? 'Bu bir tatbikattır. İyiyseniz yeşil düğmeye basın.'
      : o.tur === 'acil_yardim' ? 'Yakınlarınıza haber veriliyor. Yanlışlıkla bastıysanız yeşil düğmeye basın.'
        : 'İyi misiniz? İyiyseniz yeşil düğmeye basın. Yanıt vermezseniz yakınlarınıza haber verilecek.');
    if (depo.al('sesliYanit')) dinle(iyiyim, hemenGonder);
  } else {
    sirenDurdur();
    dinlemeyiBirak();
    konus(o.tatbikat ? 'Tatbikat bitti.' : durum.cevrimici ? 'Yakınlarınıza haber gönderiliyor.' : 'İnternet yok. Yakınınızı telefonla arayın.');
  }
}

const iyiyim = () => { if (tatbikat) { tatbikat = null; haber('Tatbikat bitti. Alarmı siz kapattınız.'); } else olayIptal('Kullanıcı iyi olduğunu bildirdi'); };

function sayimEkrani(kutu, o) {
  kutu.replaceChildren(
    h('div', { className: 'dolum' }),
    h('div', { className: 'icerik' },
      o.tatbikat && h('p', { className: 'tatbikat' }, 'Tatbikat. Gerçek acil durum değil.'),
      h('h2', { id: 'alarm-baslik' }, o.tur === 'acil_yardim' ? 'Yardım çağrılıyor' : 'İyi misiniz?'),
      h('p', { className: 'sayi', 'aria-hidden': 'true' }, ''),
      h('p', {}, o.tur === 'acil_yardim' ? 'Süre bitince yakınlarınıza haber gider.' : `${TUR[o.tur]}. Yanıt vermezseniz yakınlarınıza haber gider.`),
      h('button', { className: 'iyiyim', onclick: iyiyim }, o.tur === 'acil_yardim' ? 'Vazgeç, iyiyim' : 'İyiyim'),
      !o.tatbikat && h('button', { className: 'hemen', onclick: hemenGonder }, 'Hemen haber ver')));
}

function sonucEkrani(kutu, o, bildirimler) {
  const hata = !durum.cevrimici && !o.gonderildi;
  const kimseYok = o.sunucu?.durum === 'bildirim_hatasi';
  const goruldu = bildirimler.some((b) => b.goruldu_zamani);
  const ulasti = goruldu || bildirimler.some((b) => ['gonderildi', 'iletildi'].includes(b.gonderim_durumu));
  const baslik = o.tatbikat ? 'Tatbikat bitti' : hata ? 'Haber gönderilemedi' : kimseYok ? 'Kimseye ulaşılamadı' : goruldu ? 'Yakınınız gördü' : ulasti ? 'Yakınlarınıza haber verildi' : o.gonderildi ? 'Henüz kimse görmedi' : 'Haber gönderiliyor';
  kutu.replaceChildren(h('div', { className: 'icerik' },
    h('h2', { id: 'alarm-baslik' }, baslik),
    o.tatbikat && h('p', {}, o.sonuc),
    hata && h('p', {}, 'İnternet yok. Bağlantı gelince yeniden denenecek. Beklemeden telefonla arayın.'),
    o.gonderildi && !ulasti && !kimseYok && h('p', {}, 'Yakınınızın telefon bildirimleri kapalı. Beklemeden arayın.'),
    kimseYok && h('p', {}, 'Bağlı yakınınız yok. Aşağıdaki düğmelerle arayın.'),
    !hata && bildirimler.length ? h('ul', { className: 'teslim' }, bildirimler.map((b) => h('li', { className: b.goruldu_zamani ? 'goruldu' : '' }, bildirimMetni(b)))) : '',
    !o.tatbikat && h('div', { className: 'ara' }, yakinlar.slice(0, 3).map((y) => h('a', { href: `tel:${y.telefon}` }, `${y.ad} kişisini ara`)), h('a', { href: 'tel:112' }, '112’yi ara')),
    h('button', { className: 'iyiyim', onclick: o.tatbikat ? () => { tatbikat = null; } : iyiyim }, o.tatbikat ? 'Kapat' : 'İyiyim, yardım gerekmiyor')));
}

/** Tatbikat: örnek hareketi gerçek algılayıcıdan geçirir, sonunda yalnızca TEST bildirimi yollar. */
function tatbikatBaslat() {
  const t = new Tespit(durum.esikler);
  if (!ornekDusme().some((o) => t.ekle(...o))) throw new Error('Örnek hareket şu anki eşiklerle algılanmadı. Yöneticiye haber verin.');
  sesiAc();
  tatbikat = { istemci: 'tatbikat', tatbikat: true, tur: 'olasi_dusme', asama: 'sayim', baslangic: Date.now(), sure: durum.esikler.iptal_suresi_sn, sonuc: 'Test bildirimi gönderiliyor.' };
}
async function tatbikatBitti() {
  const t = tatbikat;
  t.asama = 'doldu';
  try { t.sonuc = testSonucu((await api('POST', '/test-bildirimi')).ulasan); } catch (x) { t.sonuc = x.message; }
  t.istemci = 'tatbikat-sonuc';
}
const testSonucu = (n) => (n ? `Test bildirimi ${n} yakınınıza gönderildi.` : 'Bağlı yakınınız yok, test bildirimi kimseye gitmedi.');

// --- Algılama ölçümü ------------------------------------------------------
const SEVIYE = { dusuk: 'Düşük: yalnızca sert düşmeler', orta: 'Orta: önerilen', yuksek: 'Yüksek: yumuşak düşmeler de' };
async function hassasiyetSec(hassasiyet) {
  await ayarKaydet({ hassasiyet });
  await durumGonder();
  haber('Hassasiyet kaydedildi.');
}

function olcumEkrani() {
  const govde = h('div', { className: 'metin' });
  const d = h('dialog', {}, h('h2', {}, 'Algılama ölçümü'), govde, h('button', { className: 'ikincil', onclick: () => d.close() }, 'Kapat'));
  let sayac;
  d.addEventListener('close', () => { clearInterval(sayac); d.remove(); });
  const basla = is(async () => {
    try {
      const iz = await olcumYap(() => {
        const bitis = Date.now() + OLCUM_SN * 1000;
        const kalan = h('p', { className: 'kod' }, String(OLCUM_SN));
        govde.replaceChildren(h('p', {}, 'Kayıt başladı. 2 saniye dik tutun, telefonu yastığın üstüne bırakın, süre bitene kadar dokunmayın.'), kalan);
        sayac = setInterval(() => { kalan.textContent = String(Math.max(0, Math.ceil((bitis - Date.now()) / 1000))); }, 200);
      });
      navigator.vibrate?.(200);
      if (d.open) sonuc(iz);
    } catch (x) { ilk(); throw x; } finally { clearInterval(sayac); }
  });
  const ilk = () => govde.replaceChildren(
    h('p', {}, 'Telefonu dik tutup yatağa ya da kalın bir yastığa bırakın. Kendiniz düşmeyi denemeyin.'),
    h('p', {}, 'Ölçüm sırasında alarm çalmaz ve kimseye haber gitmez.'), h('button', { onclick: basla }, 'Ölçümü başlat'));
  const sonuc = (iz) => {
    const o = incele(iz);
    const seviyeler = durum.seviyeler ?? {};
    const algilar = (s) => { const t = new Tespit(seviyeler[s]); return iz.map((x) => t.ekle(...x)).some(Boolean); };
    const e = seviyeler[ben.hassasiyet] ?? durum.esikler;
    const yakalayan = Object.keys(SEVIYE).find((s) => seviyeler[s] && algilar(s));
    const simdiki = seviyeler[ben.hassasiyet] ? algilar(ben.hassasiyet) : false;
    const sayi = (n) => n.toLocaleString('tr-TR', { maximumFractionDigits: 2 });
    const satir = (ad, deger, gereken, gecti) => h('li', {}, h('strong', {}, `${gecti ? 'Yeterli' : 'Yetersiz'}: ${ad}`), h('small', {}, `Ölçülen ${deger}, gereken ${gereken}`));
    const indir = (tur) => {
      const csv = ['t_ms,ivme_x,ivme_y,ivme_z', ...iz.map(([t, ...v]) => [t - iz[0][0], ...v.map((x) => x.toFixed(4))].join(','))].join('\n');
      const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }));
      h('a', { href: url, download: `${tur}_${depo.al('seri', 'telefon')}_${Date.now()}.csv` }).click();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    };
    govde.replaceChildren(
      h('p', { className: simdiki ? 'tamam' : 'bekliyor' }, simdiki ? 'Bu hareket şu anki ayarla algılanıyor.' : 'Bu hareket şu anki ayarla algılanmıyor.'),
      !o.tamam ? h('p', {}, 'Telefon düştükten sonra 3 saniye kayıt alınamadı. Daha erken bırakıp yeniden deneyin.') : '',
      h('ul', { className: 'liste' },
        satir('serbest düşme', `${sayi(o.dip)} g`, `en çok ${sayi(e.serbest_dusme_g)} g`, o.dip < e.serbest_dusme_g),
        satir('çarpma', `${sayi(o.tepe)} g`, `en az ${sayi(e.carpma_g)} g`, o.tepe >= e.carpma_g),
        o.oynama !== null ? satir('sonrasında hareketsizlik', `${sayi(o.oynama)} g`, `en çok ${sayi(e.hareketsizlik_std_g)} g`, o.oynama < e.hareketsizlik_std_g) : '',
        o.aci !== null ? satir('duruş değişimi', `${Math.round(o.aci)} derece`, `en az ${Math.round(e.durus_acisi)} derece`, o.aci >= e.durus_acisi) : ''),
      h('small', {}, `Sensör hızı saniyede ${Math.round(o.hiz)} ölçüm.`),
      !simdiki && yakalayan ? h('button', { onclick: is(async () => { await hassasiyetSec(yakalayan); d.close(); if (sayfa === 'ayarlar') ciz(); }) }, `Hassasiyeti “${SEVIYE[yakalayan].split(':')[0]}” yap`) : '',
      !simdiki && !yakalayan ? h('p', {}, 'Hiçbir hassasiyet bunu düşme saymıyor. “Yetersiz” yazan satır nedenini gösterir.') : '',
      h('button', { onclick: basla }, 'Yeniden ölç'),
      h('details', {}, h('summary', {}, 'Kaydı bilgisayarda incelemek için indir'),
        h('div', { className: 'yan' }, h('button', { className: 'ikincil', onclick: () => indir('dusme') }, 'Düşme olarak'), h('button', { className: 'ikincil', onclick: () => indir('gunluk') }, 'Günlük hareket olarak'))));
  };
  ilk();
  document.body.append(d);
  d.showModal();
}

// --- Geçmiş ---------------------------------------------------------------
async function gecmis(m) {
  m.replaceChildren(h('h1', {}, 'Geçmiş'), h('p', { className: 'bos' }, 'Yükleniyor…'));
  try { m.lastChild.replaceWith(olayListesi(await api('GET', '/olaylar'))); } catch (x) { m.lastChild.textContent = x.message; }
}

// --- Ayarlar --------------------------------------------------------------
async function ayarKaydet(v) { Object.assign(ben, await api('PATCH', '/ben', v)); depo.yaz('ben', ben); sesSeviyesi(ben.ses_seviyesi); sonCizim = ''; }

function ayarlar(m) {
  const sesYazi = h('output', {}, `%${ben.ses_seviyesi}`);
  const sesDegis = (d) => is(async () => {
    await ayarKaydet({ ses_seviyesi: Math.max(20, Math.min(100, ben.ses_seviyesi + d)) });
    sesYazi.textContent = `%${ben.ses_seviyesi}`;
    konus('Ses böyle duyulacak.');
  });
  const kisiler = h('div', {});
  const cihazlar = h('div', {});
  m.replaceChildren(
    h('h1', {}, 'Ayarlar'),
    h('section', {}, h('h2', {}, 'Haber verilecek yakınlar'), kisiler),
    h('section', {}, h('h2', {}, 'Deneme'),
      h('p', {}, 'Yakınlarınıza “test” yazılı bir bildirim gider. Acil durum kaydı oluşmaz.'),
      h('button', { onclick: is(async () => haber(testSonucu((await api('POST', '/test-bildirimi')).ulasan))) }, 'Test bildirimi gönder'),
      h('button', { className: 'ikincil', onclick: is(async () => tatbikatBaslat()) }, 'Tatbikat yap')),
    h('section', {}, h('h2', {}, 'Düşme algılama'),
      h('label', { className: 'alan' }, h('span', {}, 'Hassasiyet'),
        h('select', { onchange: (e) => hassasiyetSec(e.target.value).catch((x) => haber(x.message, true)) },
          Object.entries(SEVIYE).map(([v, y]) => h('option', { value: v, selected: ben.hassasiyet === v }, y)))),
      h('p', {}, 'Yüksek seçerseniz yumuşak düşmeler daha çok yakalanır, otururken ya da uzanırken yanlış alarm da artar.'),
      h('button', { className: 'ikincil', onclick: olcumEkrani }, 'Telefonumda ölçüm yap')),
    h('section', {}, h('h2', {}, 'Ses'),
      h('div', { className: 'ses' }, h('button', { 'aria-label': 'Sesi azalt', onclick: sesDegis(-20) }, '−'), sesYazi, h('button', { 'aria-label': 'Sesi artır', onclick: sesDegis(20) }, '+')),
      sesliYanitVar && anahtar('Sesli yanıt', 'Alarmda “İyiyim” diyerek kapatabilirsiniz. Mikrofon yalnızca alarm sırasında açılır, konuşmanız tarayıcının ses tanıma servisine gidebilir.', depo.al('sesliYanit'), async (a) => {
        if (a) (await navigator.mediaDevices.getUserMedia({ audio: true }).catch(() => { throw new Error('Mikrofon izni verilmedi.'); })).getTracks().forEach((t) => t.stop());
        depo.yaz('sesliYanit', a);
      })),
    h('section', {}, h('h2', {}, 'İzinler'),
      anahtar('Konumumu paylaş', 'Yalnızca uyarı anında, yalnızca yakınlarınızla.', ben.konum_izni, async (a) => {
        if (a) await new Promise((t, r) => navigator.geolocation.getCurrentPosition(t, () => r(new Error('Konum izni verilmedi. Tarayıcı ayarlarından izin verin.'))));
        await ayarKaydet({ konum_izni: a });
      }),
      h('label', { className: 'alan' }, h('span', {}, 'Uzun süre hareketsiz kalırsam sor'),
        h('select', { onchange: (e) => ayarKaydet({ hareketsizlik_dk: Number(e.target.value) }).then(() => haber('Kaydedildi.'), (x) => haber(x.message, true)) },
          [[0, 'Kapalı'], [30, '30 dakika'], [60, '1 saat'], [120, '2 saat'], [240, '4 saat']].map(([v, y]) => h('option', { value: v, selected: ben.hareketsizlik_dk === v }, y))))),
    h('section', {}, h('h2', {}, 'Cihazlar'), cihazlar),
    hesapBolumu(ben, ayarKaydet));
  kisiListesi(kisiler);
  cihazListesi(cihazlar);
}

async function kisiListesi(yer) {
  try { await yakinlariAl(); } catch (x) { yer.replaceChildren(h('p', { className: 'bos' }, x.message)); return; }
  const tekrar = () => kisiListesi(yer);
  const form = h('form', { hidden: yakinlar.length > 0, onsubmit: is(async () => {
    const v = Object.fromEntries(new FormData(form));
    v.gecmis_izni = form.elements.gecmis_izni.checked;
    const y = await api('POST', '/yakinlar', v);
    await tekrar();
    davetGoster(v.ad, y.davet_kodu);
  }) },
  alan('Adı', 'ad', { maxLength: 60 }), alan('Telefonu', 'telefon', { type: 'tel' }), alan('Yakınlığı', 'iliski_turu', { required: false, maxLength: 30, placeholder: 'Kızım, komşum' }),
  h('label', { className: 'onay' }, h('input', { type: 'checkbox', name: 'gecmis_izni' }), h('span', {}, 'Geçmişimi görebilsin')),
  h('button', { type: 'submit' }, 'Yakını ekle'));
  yer.replaceChildren(
    ...yakinlar.map((y) => h('article', { className: 'kisi' },
      h('h3', {}, y.ad), h('p', {}, [y.iliski_turu, y.telefon].filter(Boolean).join(', ')),
      h('p', { className: y.bagli ? 'tamam' : 'bekliyor' }, y.bagli ? (y.bildirim_izni ? 'Bağlı, bildirim alıyor' : 'Bağlı, bildirimleri kapalı') : 'Daveti henüz kabul etmedi, bildirim gitmez'),
      y.bagli && anahtar('Geçmişimi görebilsin', '', y.gecmis_izni, (a) => api('PATCH', `/yakinlar/${y.yakin_id}`, { gecmis_izni: a })),
      h('div', { className: 'yan' },
        !y.bagli && h('button', { onclick: is(async () => davetGoster(y.ad, (await api('POST', `/yakinlar/${y.yakin_id}/davet`)).davet_kodu)) }, 'Davet gönder'),
        h('button', { className: 'ikincil', onclick: () => kisiDuzenle(y, tekrar) }, 'Düzenle'),
        h('button', { className: 'ikincil', onclick: is(async () => {
          if (await sor(`${y.ad} silinsin mi?`, 'Artık acil durumda bu kişiye haber gitmez.', 'Sil')) { await api('DELETE', `/yakinlar/${y.yakin_id}`); await tekrar(); }
        }) }, 'Sil')))),
    yakinlar.length ? h('button', { onclick: (e) => { form.hidden = false; e.target.remove(); form.querySelector('input').focus(); } }, 'Başka yakın ekle') : h('p', {}, 'Düşme ya da acil durumda haber verilecek kişiyi ekleyin.'),
    form);
}

function kisiDuzenle(y, bitti) {
  const form = h('form', { onsubmit: is(async () => { await api('PATCH', `/yakinlar/${y.yakin_id}`, Object.fromEntries(new FormData(form))); d.close(); await bitti(); }) },
    alan('Adı', 'ad', { value: y.ad }), alan('Telefonu', 'telefon', { type: 'tel', value: y.telefon }), alan('Yakınlığı', 'iliski_turu', { value: y.iliski_turu, required: false }),
    h('div', { className: 'yan' }, h('button', { type: 'submit' }, 'Kaydet'), h('button', { type: 'button', className: 'ikincil', onclick: () => d.close() }, 'Vazgeç')));
  const d = h('dialog', {}, h('h2', {}, 'Yakını düzenle'), form);
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
}

function davetGoster(ad, kod) {
  const url = `${location.origin}/#davet=${kod}`;
  const metin = `${ben.ad} sizi Yaşlı Destek’te yakını olarak ekledi. Acil durumda haber almak için açın:`;
  const d = h('dialog', {}, h('h2', {}, `${ad} için davet`),
    h('p', {}, 'Bu bağlantıyı yalnızca ona gönderin. Açıp hesap oluşturunca bağlanırsınız. 7 gün geçerlidir.'),
    h('p', { className: 'kod' }, kod),
    h('div', { className: 'yan' },
      h('button', { onclick: is(async () => {
        if (navigator.share) await navigator.share({ text: metin, url }).catch(() => {});
        else { await navigator.clipboard.writeText(`${metin} ${url}`); haber('Davet kopyalandı.'); }
      }) }, navigator.share ? 'Daveti paylaş' : 'Daveti kopyala'),
      h('button', { className: 'ikincil', onclick: () => d.close() }, 'Kapat')));
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
}

async function cihazListesi(yer) {
  let liste;
  try { liste = await api('GET', '/cihazlar'); } catch (x) { yer.replaceChildren(h('p', { className: 'bos' }, x.message)); return; }
  const tekrar = () => cihazListesi(yer);
  const form = h('form', { hidden: true, onsubmit: is(async () => {
    const y = await api('POST', '/cihazlar', { cihaz_turu: 'esp32', seri_no: form.elements.seri_no.value });
    await tekrar();
    const d = h('dialog', {}, h('h2', {}, 'Cihaz anahtarı'), h('p', {}, 'Bu anahtarı cihazın gizli.h dosyasına yazın. Yalnızca bir kez gösterilir.'), h('p', { className: 'kod uzun' }, y.anahtar), h('button', { onclick: () => d.close() }, 'Yazdım, kapat'));
    d.addEventListener('close', () => d.remove());
    document.body.append(d);
    d.showModal();
  }) }, alan('Cihaza bir ad verin', 'seri_no', { maxLength: 50, placeholder: 'Bileklik' }), h('button', { type: 'submit' }, 'Cihazı ekle'));
  yer.replaceChildren(
    ...liste.map((c) => h('article', { className: 'kisi' },
      h('h3', {}, c.cihaz_turu === 'telefon' ? (c.cihaz_id === depo.al('cihaz') ? 'Bu telefon' : 'Telefon') : c.seri_no),
      h('p', {}, c.son_baglanti ? `Son bağlantı ${once(c.son_baglanti)}${c.pil_durumu === null ? '' : `, pil %${c.pil_durumu}`}` : 'Henüz bağlanmadı'),
      c.sensor_tamam === 0 && c.cihaz_turu === 'esp32' && h('p', { className: 'bekliyor' }, 'Sensör yanıt vermiyor, kabloyu kontrol edin'),
      h('button', { className: 'ikincil', onclick: is(async () => {
        if (await sor('Cihazın erişimi kesilsin mi?', 'Kayıp ya da kullanılmayan cihazlar için. Cihaz artık bildirim gönderemez.', 'Erişimi kes')) { await api('DELETE', `/cihazlar/${c.cihaz_id}`); await tekrar(); }
      }) }, 'Erişimi kes'))),
    h('button', { className: 'ikincil', onclick: (e) => { form.hidden = false; e.target.remove(); } }, 'ESP32 cihazı ekle'), form);
}

/** Yaşlı kullanıcı ve yakın ekranlarında ortak hesap bölümü. */
export function hesapBolumu(kisi, kaydet) {
  const bilgi = h('form', { onsubmit: is(async () => { await kaydet(Object.fromEntries(new FormData(bilgi))); haber('Bilgileriniz kaydedildi.'); }) },
    alan('Ad', 'ad', { value: kisi.ad }), alan('Soyad', 'soyad', { value: kisi.soyad }), alan('Telefon', 'telefon', { type: 'tel', value: kisi.telefon }), h('button', { type: 'submit' }, 'Bilgileri kaydet'));
  const parola = h('form', { onsubmit: is(async () => { await api('POST', '/ben/parola', Object.fromEntries(new FormData(parola))); parola.reset(); haber('Parolanız değişti. Diğer cihazlardaki oturumlar kapandı.'); }) },
    alan('Şimdiki parola', 'eski', { type: 'password', autocomplete: 'current-password' }), alan('Yeni parola', 'yeni', { type: 'password', autocomplete: 'new-password', minLength: 8 }), h('button', { type: 'submit' }, 'Parolayı değiştir'));
  const sil = h('form', { onsubmit: is(async () => {
    if (!await sor('Hesap tümüyle silinsin mi?', 'Yakınlarınız, cihazlarınız ve geçmişiniz de silinir. Geri alınamaz.', 'Hesabımı sil')) return;
    await api('DELETE', '/ben', { parola: sil.elements.parola.value });
    depo.temizle();
    location.replace('/');
  }) }, alan('Onaylamak için parolanız', 'parola', { type: 'password', autocomplete: 'current-password' }), h('button', { type: 'submit', className: 'tehlike' }, 'Hesabımı sil'));
  return h('section', {}, h('h2', {}, 'Hesap ve gizlilik'), h('p', {}, kisi.eposta),
    h('details', {}, h('summary', {}, 'Bilgilerimi düzenle'), bilgi),
    h('details', {}, h('summary', {}, 'Parolamı değiştir'), parola),
    h('details', {}, h('summary', {}, 'Hesabımı sil'), sil),
    h('div', { className: 'yan' },
      h('button', { className: 'ikincil', onclick: gizlilikGoster }, 'Aydınlatma metni'),
      h('a', { className: 'dugme ikincil', href: '/api/ben/veri', download: '' }, 'Verilerimi indir'),
      h('button', { className: 'ikincil', onclick: is(cikis) }, 'Çıkış yap')));
}
