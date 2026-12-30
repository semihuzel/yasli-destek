import { api } from './api.js';
import { cikis } from './app.js';
import { h, haber, is, kok, olayListesi, sor, tarih } from './dom.js';

const ROL = { kullanici: 'Yaşlı kullanıcı', yakin: 'Yakın', yonetici: 'Yönetici' };
const AYAR = {
  iptal_suresi_sn: 'İptal süresi (saniye)', acil_suresi_sn: 'Acil düğmesi vazgeçme süresi (saniye)', serbest_dusme_g: 'Serbest düşme eşiği (g)',
  carpma_g: 'Çarpma eşiği (g)', durus_acisi: 'Duruş değişimi (derece)', hareketsizlik_std_g: 'Hareketsizlik sınırı (g)',
  kritik_pil: 'Kritik pil (%)', olay_saklama_gun: 'Olay saklama (gün)', sensor_saklama_gun: 'Sensör verisi saklama (gün)',
};

export async function yonetimBaslat(ben) {
  const [kisiler, olaylar, ayarlar, hatalar] = await Promise.all(['kullanicilar', 'olaylar', 'ayarlar', 'hatalar'].map((a) => api('GET', `/yonetim/${a}`)));
  const guncelle = async (k, v) => { await api('PATCH', `/yonetim/kullanicilar/${k.kullanici_id}`, v); haber('Kaydedildi. Kişinin açık oturumları kapandı.'); await yonetimBaslat(ben); };
  const form = h('form', { onsubmit: is(async () => {
    await api('PATCH', '/yonetim/ayarlar', Object.fromEntries([...new FormData(form)].map(([a, d]) => [a, Number(d)])));
    haber('Ayarlar kaydedildi. Cihazlar bir dakika içinde alır.');
  }) }, h('div', { className: 'izgara' }, Object.entries(ayarlar).map(([ad, a]) => h('label', { className: 'alan' }, h('span', {}, AYAR[ad]),
    h('input', { type: 'number', name: ad, value: a.deger, min: a.en_az, max: a.en_cok, step: 'any', required: true })))), h('button', { type: 'submit' }, 'Ayarları kaydet'));

  kok().replaceChildren(h('main', { className: 'yonetim' },
    h('header', {}, h('h1', {}, 'Yönetim'), h('button', { className: 'ikincil', onclick: is(cikis) }, 'Çıkış yap')),
    h('section', {}, h('h2', {}, `Kullanıcılar (${kisiler.length})`), h('div', { className: 'kaydir' }, h('table', {},
      h('thead', {}, h('tr', {}, ['Ad', 'E-posta', 'Rol', 'Kayıt', 'İşlem'].map((b) => h('th', { scope: 'col' }, b)))),
      h('tbody', {}, kisiler.map((k) => {
        const benim = k.kullanici_id === ben.kullanici_id;
        return h('tr', { className: k.aktif ? '' : 'pasif' }, h('td', {}, `${k.ad} ${k.soyad}`), h('td', {}, k.eposta),
          h('td', {}, benim ? ROL[k.rol] : h('select', { 'aria-label': `${k.ad} rolü`, onchange: async (e) => {
            const rol = e.target.value;
            if (await sor('Rol değişsin mi?', `${k.ad} ${k.soyad} artık “${ROL[rol]}” yetkilerine sahip olacak.`, 'Rolü değiştir')) await guncelle(k, { rol }).catch((x) => haber(x.message, true));
            else e.target.value = k.rol;
          } }, Object.entries(ROL).map(([v, y]) => h('option', { value: v, selected: v === k.rol }, y)))),
          h('td', {}, tarih(k.olusturma_tarihi)),
          h('td', {}, !benim && h('div', { className: 'yan' },
            h('button', { className: 'ikincil', onclick: is(async () => {
              if (!k.aktif || await sor('Hesap kapatılsın mı?', `${k.ad} giriş yapamaz, cihazı bildirim gönderemez.`, 'Hesabı kapat')) await guncelle(k, { aktif: !k.aktif });
            }) }, k.aktif ? 'Kapat' : 'Aç'),
            k.rol === 'kullanici' && h('button', { className: 'ikincil', onclick: is(async () => {
              const { ulasan } = await api('POST', '/test-bildirimi', { kullanici_id: k.kullanici_id });
              haber(ulasan ? `Test bildirimi ${ulasan} yakına gönderildi.` : 'Bu kişinin bağlı yakını yok.');
            }) }, 'Test gönder'))));
      }))))),
    h('section', {}, h('h2', {}, 'Teknik ayarlar'), h('p', {}, 'Algılama eşikleri “Düşük” hassasiyet içindir. Orta ve yüksek bunlardan hesaplanır.'), form),
    h('section', {}, h('h2', {}, 'Son olaylar'), olayListesi(olaylar)),
    h('section', {}, h('h2', {}, 'Hata kayıtları'), hatalar.length ? h('ul', { className: 'liste' }, hatalar.map((x) => h('li', {}, h('strong', {}, x.kaynak), h('span', {}, x.mesaj), h('time', {}, tarih(x.zaman))))) : h('p', { className: 'bos' }, 'Kayıtlı hata yok.'))));
}
