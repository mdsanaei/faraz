// The saved copy opens at once and never waits for the network. A new version is fetched whole in the background and replaces the copy only when it is complete.
const VERSION = '3d15b6cfc1f9', CACHE = 'faraz-' + VERSION;
const EXTRAS = ['manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'icon-maskable.png', 'apple-touch-icon.png'];

self.addEventListener('install', e => e.waitUntil((async () => {
  // The version in the address passes by older copies on the way. A page of another version, or a filter's page, is refused, and the install is tried again later.
  const r = await fetch('./?v=' + VERSION, { cache: 'no-cache' }), html = await r.text();
  if (!r.ok || !html.includes(`'${VERSION}'`)) throw new Error('This is not version ' + VERSION);
  const cache = await caches.open(CACHE);
  await cache.put('./', new Response(html, { headers: { 'Content-Type': 'text/html; charset=utf-8' } }));
  // The icons are not needed for reading, so a missing one does not hold up the texts.
  await Promise.race([Promise.allSettled(EXTRAS.map(f => cache.add(f))), new Promise(done => setTimeout(done, 10000))]);
  await self.skipWaiting();
})()));

self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k.startsWith('faraz-') && k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim())
    .then(() => self.clients.matchAll()).then(open => open.forEach(c => c.postMessage('saved'))));
});

self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== location.origin) return;
  const page = e.request.mode === 'navigate';
  e.respondWith((async () => {
    const cache = await caches.open(CACHE), cached = await cache.match(page ? './' : e.request);
    if (cached) return cached;
    const fresh = await fetch(e.request);
    if (fresh.ok && !page) e.waitUntil(cache.put(e.request, fresh.clone()).catch(() => {}));
    return fresh;
  })());
});
