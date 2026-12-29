// Önce ağ, olmazsa önbellek: internet kesilse de uygulama ve yerel alarm açılır.
const KABUK = 'yd-1';
const DOSYALAR = ['/', '/stil.css', '/manifest.webmanifest', '/simge/192.png',
  '/font/atkinson-hyperlegible-next-latin-wght-normal.woff2', '/font/atkinson-hyperlegible-next-latin-ext-wght-normal.woff2',
  ...['app', 'dom', 'api', 'giris', 'yasli', 'nobet', 'alarm', 'tespit', 'yakin', 'yonetim', 'gizlilik'].map((a) => `/js/${a}.js`)];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(KABUK).then((c) => c.addAll(DOSYALAR)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((a) => a !== KABUK).map((a) => caches.delete(a))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin || u.pathname.startsWith('/api/')) return;
  e.respondWith((async () => {
    const onbellek = await caches.open(KABUK);
    try {
      const y = await fetch(e.request);
      if (y.ok) onbellek.put(e.request, y.clone());
      return y;
    } catch (hata) {
      const eski = await onbellek.match(e.request.mode === 'navigate' ? '/' : e.request);
      if (eski) return eski;
      throw hata;
    }
  })());
});
self.addEventListener('push', (e) => {
  const m = e.data ? e.data.json() : { baslik: 'Yaşlı Destek', metin: 'Uygulamayı açın.' };
  const acil = m.tur === 'acil';
  e.waitUntil(self.registration.showNotification(m.baslik, {
    body: m.metin, icon: '/simge/192.png', badge: '/simge/192.png', lang: 'tr',
    tag: m.olay_id ? `olay-${m.olay_id}` : 'test', renotify: true, requireInteraction: acil,
    vibrate: acil ? [600, 200, 600, 200, 600, 200, 600] : [200],
  }));
});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then((l) => (l[0] ? l[0].focus() : self.clients.openWindow('/'))));
});
