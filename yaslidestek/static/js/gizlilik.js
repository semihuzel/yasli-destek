import { h } from './dom.js';

export const gizlilikMetni = () => h('div', { className: 'metin' },
  h('p', {}, 'Bu uygulama eğitim amaçlı bir prototiptir. Düşmeyi kesin olarak saptamaz, tıbbi teşhis koymaz ve 112’yi aramaz. Yanlış alarm verebilir, gerçek bir düşmeyi kaçırabilir.'),
  h('h3', {}, 'Neyi, neden saklıyoruz'),
  h('ul', {},
    h('li', {}, 'Ad, telefon ve e-posta: hesabınız ve yakınınızın sizi arayabilmesi için.'),
    h('li', {}, 'Yakınlarınızın adı ve telefonu: acil durumda onlara haber vermek için.'),
    h('li', {}, 'Uyarıların zamanı ve sonucu: geçmişi görebilmeniz için. Süresi dolunca silinir.'),
    h('li', {}, 'Uyarıdan önceki 10 saniyelik hareket verisi: algılamayı iyileştirmek için. 30 gün sonra silinir.'),
    h('li', {}, 'Konum: yalnızca siz açarsanız ve yalnızca uyarı anında.')),
  h('h3', {}, 'Kim görür'),
  h('p', {}, 'Eklediğiniz ve daveti kabul eden yakınlar uyarıları, cihazınızın açık olup olmadığını ve pilini görür. Geçmişi yalnızca izin verdikleriniz görür. Sistem yöneticisi uyarı kayıtlarını konum olmadan görür. Kamera kullanılmaz, ses kaydedilmez.'),
  h('p', {}, 'Bildirimler telefonunuzun bildirim servisi (Google, Apple, Mozilla ya da Microsoft) üzerinden şifreli iletilir. Sesli yanıtı açarsanız konuşmanız tarayıcınızın ses tanıma servisine gidebilir.'),
  h('p', {}, 'Verilerinizi Ayarlar’dan indirebilir, izinlerinizi geri alabilir, hesabınızı tüm kayıtlarla birlikte silebilirsiniz (6698 sayılı KVKK).'));

export function gizlilikGoster() {
  const d = h('dialog', {}, h('h2', {}, 'Aydınlatma metni'), gizlilikMetni(), h('button', { onclick: () => d.close() }, 'Kapat'));
  d.addEventListener('close', () => d.remove());
  document.body.append(d);
  d.showModal();
}
