const DEPO = 'oventech-{{ surum }}';
self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(DEPO).then((d) => d.add('/')).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((k) => Promise.all(k.filter((x) => x !== DEPO).map((x) => caches.delete(x)))).then(() => self.clients.claim()));
});
// Önce ağ. Makine verisi (/api) hiçbir zaman saklanmaz: eski değer canlıymış gibi görünmemeli.
self.addEventListener('fetch', (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const statik = u.pathname.startsWith('/static/');
  if (!statik && e.request.mode !== 'navigate') return;
  if (/^\/(api|yedek|esp32)\//.test(u.pathname)) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (statik && r.ok) { const k = r.clone(); caches.open(DEPO).then((d) => d.put(e.request, k)); }
    return r;
  }).catch(() => caches.match(statik ? e.request : '/')));
});
