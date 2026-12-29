import { api } from './api.js';
import { alan, h, is, kok } from './dom.js';
import { gizlilikGoster } from './gizlilik.js';

export function girisEkrani(girildi, davet) {
  let kayit = !!davet;
  const ciz = () => {
    const form = h('form', {
      onsubmit: is(async () => {
        const v = Object.fromEntries(new FormData(form));
        if (kayit) v.riza = form.elements.riza.checked;
        girildi(await api('POST', kayit ? '/kayit' : '/giris', v));
      }),
    },
    h('h2', {}, kayit ? 'Hesap aç' : 'Giriş yap'),
    davet && h('p', { className: 'not' }, 'Davet kodunuz hazır. Hesap açınca ya da giriş yapınca yakınınıza bağlanacaksınız.'),
    kayit && [
      h('fieldset', { className: 'secim' }, h('legend', {}, 'Uygulamayı nasıl kullanacaksınız?'),
        secenek('kullanici', 'Kendim için', 'Düşersem yakınlarıma haber verilsin.', !davet),
        secenek('yakin', 'Bir yakınım için', 'Ona bir şey olursa bana haber gelsin.', !!davet)),
      h('div', { className: 'cift' }, alan('Ad', 'ad', { autocomplete: 'given-name', maxLength: 60 }), alan('Soyad', 'soyad', { autocomplete: 'family-name', maxLength: 60 })),
      alan('Telefon', 'telefon', { type: 'tel', autocomplete: 'tel', placeholder: '0532 123 45 67' })],
    alan('E-posta', 'eposta', { type: 'email', autocomplete: 'email' }),
    alan(kayit ? 'Parola (en az 8 karakter)' : 'Parola', 'parola', { type: 'password', autocomplete: kayit ? 'new-password' : 'current-password', minLength: kayit ? 8 : 0 }),
    kayit && h('div', { className: 'riza' },
      h('label', {}, h('input', { type: 'checkbox', name: 'riza', required: true }), h('span', {}, 'Aydınlatma metnini okudum, bilgilerimin bu amaçla işlenmesini kabul ediyorum.')),
      h('button', { type: 'button', className: 'baglanti', onclick: gizlilikGoster }, 'Aydınlatma metnini oku')),
    h('button', { type: 'submit' }, kayit ? 'Hesap aç' : 'Giriş yap'),
    h('button', { type: 'button', className: 'baglanti', onclick: () => { kayit = !kayit; ciz(); } }, kayit ? 'Hesabım var, giriş yap' : 'Hesabım yok, hesap aç'));

    kok().replaceChildren(h('main', { className: 'karsilama' },
      h('header', {},
        h('p', { className: 'marka' }, 'Yaşlı Destek'),
        h('h1', {}, 'Düşerseniz önce size sorar. Yanıt gelmezse yakınınıza haber verir.'),
        h('p', {}, 'Telefon üzerinizde ve uygulama açıkken hareketinizi izler. Yardım düğmesi her zaman tek dokunuş uzağınızda.'),
        h('p', { className: 'uyari' }, 'Eğitim amaçlı prototiptir. Acil durumda 112’yi arayın.')),
      form));
  };
  ciz();
}

const secenek = (deger, baslik, aciklama, secili) => h('label', {},
  h('input', { type: 'radio', name: 'rol', value: deger, checked: secili, required: true }),
  h('span', {}, h('strong', {}, baslik), h('small', {}, aciklama)));
