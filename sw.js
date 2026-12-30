// Keeps a copy of the page on the device so it opens without internet. Newest version wins when online.
const C = 'planner-v1', FILES = ['./', 'index.html', 'config.js', 'store.js', 'firebase.js', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-apple.png', 'bg.webp'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(FILES))); self.skipWaiting(); });
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); e.waitUntil(caches.open(C).then(c => c.put(e.request, k))); } return r; }).catch(() => caches.match(e.request, { ignoreSearch: true })));
});
