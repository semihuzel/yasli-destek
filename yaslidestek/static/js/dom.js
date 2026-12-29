/** Güvenli DOM kurucu: metinler her zaman metin düğümü olur, HTML olarak yorumlanmaz. */
export function h(etiket, oz = {}, ...cocuk) {
  const el = document.createElement(etiket);
  for (const [k, v] of Object.entries(oz || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k.startsWith('on')) el.addEventListener(k.slice(2), v);
    else if (k in el && k !== 'list' && k !== 'form') el[k] = v;
    else el.setAttribute(k, v === true ? '' : v);
  }
  el.append(...cocuk.flat(Infinity).filter((c) => c !== null && c !== undefined && c !== false));
  return el;
}

export const kok = () => document.getElementById('uygulama');

let zaman;
export function haber(metin, hata = false) {
  const el = document.getElementById('haber');
  el.textContent = metin;
  el.className = hata ? 'acik hata' : 'acik';
  clearTimeout(zaman);
  zaman = setTimeout(() => { el.className = ''; }, 6000);
}

/** Düğmeyi iş bitene kadar kilitler, hatayı kullanıcıya gösterir. */
export function is(fn) {
  return async (e) => {
    e.preventDefault();
    const d = e.submitter || e.currentTarget;
    d.disabled = true;
    try { await fn(e); } catch (x) { haber(x.message, true); } finally { d.disabled = false; }
  };
}

export function alan(etiket, ad, oz = {}) {
  return h('label', { className: 'alan' }, h('span', {}, etiket), h('input', { name: ad, required: true, ...oz }));
}

export function anahtar(etiket, aciklama, acik, degisti) {
  const kutu = h('input', { type: 'checkbox', role: 'switch', checked: !!acik });
  kutu.addEventListener('change', async () => {
    kutu.disabled = true;
    try { await degisti(kutu.checked); } catch (x) { kutu.checked = !kutu.checked; haber(x.message, true); } finally { kutu.disabled = false; }
  });
  return h('label', { className: 'anahtar' }, h('span', {}, h('strong', {}, etiket), aciklama && h('small', {}, aciklama)), kutu);
}

export function sor(baslik, metin, evet) {
  return new Promise((coz) => {
    const d = h('dialog', {}, h('h2', {}, baslik), h('p', {}, metin),
      h('div', { className: 'yan' },
        h('button', { className: 'tehlike', onclick: () => d.close('evet') }, evet),
        h('button', { className: 'ikincil', onclick: () => d.close() }, 'Vazgeç')));
    d.addEventListener('close', () => { d.remove(); coz(d.returnValue === 'evet'); });
    document.body.append(d);
    d.showModal();
  });
}

export const tarih = (iso) => new Date(iso).toLocaleString('tr-TR', { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' });

export function once(iso, simdi = Date.now()) {
  const dk = Math.floor((simdi - new Date(iso)) / 60000);
  if (dk < 2) return 'az önce';
  if (dk < 60) return `${dk} dakika önce`;
  if (dk < 1440) return `${Math.floor(dk / 60)} saat önce`;
  return `${Math.floor(dk / 1440)} gün önce`;
}

export const TUR = { olasi_dusme: 'Olası düşme algılandı', acil_yardim: 'Acil yardım istendi', hareketsizlik: 'Uzun süredir hareket yok' };
export const DURUM = {
  geri_sayim: 'Kullanıcının yanıtı bekleniyor', iptal_edildi: 'Kullanıcı tarafından iptal edildi',
  bildirim_gonderildi: 'Bildirim gönderildi', bildirim_hatasi: 'Kimseye ulaşılamadı', kullanici_iyi: 'Sonradan iyi olduğunu bildirdi',
};

export function olayListesi(olaylar) {
  if (!olaylar.length) return h('p', { className: 'bos' }, 'Henüz kayıt yok. Bir uyarı olduğunda burada görünür.');
  return h('ul', { className: 'liste' }, olaylar.map((o) => h('li', {},
    h('strong', {}, (o.ad ? `${o.ad} ${o.soyad}: ` : '') + TUR[o.olay_turu]),
    h('span', { className: `durum ${o.durum}` }, DURUM[o.durum]),
    h('time', { dateTime: o.olay_zamani }, tarih(o.olay_zamani)),
    o.bildirimler?.filter((b) => b.kanal === 'uygulama' || b.gonderim_durumu === 'hata').map((b) => h('small', {}, bildirimMetni(b))))));
}

export function bildirimMetni(b) {
  if (b.goruldu_zamani) return `${b.ad} gördü`;
  if (b.gonderim_durumu === 'hata') return `${b.ad}: ${b.kanal === 'web_push' ? 'telefon bildirimi gönderilemedi' : b.hata_mesaji}`;
  if (b.kanal === 'web_push') return b.gonderim_durumu === 'gonderildi' ? `${b.ad} telefonuna bildirim gönderildi` : `${b.ad} telefonuna gönderiliyor`;
  return b.gonderim_durumu === 'iletildi' ? `${b.ad} uygulamasına ulaştı` : `${b.ad} uygulamayı açınca görecek`;
}
