const CACHE = "alifonso-v10";
const SHELL = ["/", "/static/styles.css", "/static/app.js", "/static/manifest.webmanifest", "/static/icon-192.png", "/static/icon-512.png", "/static/alifonso/saludando.webp", "/static/alifonso/alegre.webp", "/static/alifonso/explicando.webp", "/static/alifonso/impaciente.webp", "/static/alifonso/paseando.webp"];
self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate", event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key !== CACHE).map(key => caches.delete(key)))));
  self.clients.claim();
});
self.addEventListener("fetch", event => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.pathname.startsWith("/api/") || url.origin !== self.location.origin) return;
  event.respondWith(fetch(event.request).then(response => {
    if (response.ok && url.pathname.startsWith("/static/")) {
      const copy = response.clone();
      caches.open(CACHE).then(cache => cache.put(event.request, copy));
    }
    return response;
  }).catch(() => caches.match(event.request).then(hit => hit || caches.match("/"))));
});
