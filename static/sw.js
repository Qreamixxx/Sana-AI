// Offline cache for the app shell. Only active on localhost/HTTPS (browser rule).
const CACHE = 'sana-v10';
const ASSETS = ['/', '/index.html', '/styles.css', '/app.js', '/api.js', '/i18n.js', '/ui.js', '/login.js', '/home.js', '/practice.js',
  '/exam.js', '/books.js', '/teacher.js', '/admin.js', '/icon.svg', '/manifest.webmanifest'];
self.addEventListener('install', (e) => e.waitUntil(caches.open(CACHE).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting())));
self.addEventListener('activate', (e) => e.waitUntil(
  caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim())));
self.addEventListener('fetch', (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.pathname.startsWith('/api/')) return;   // never cache API (sessions, books)
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok && !r.headers.get('X-Sana-Gate')) { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); }
    return r;
  }).catch(() => caches.match(e.request)));
});
