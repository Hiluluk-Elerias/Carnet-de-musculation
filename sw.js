/* Garde l'appli disponible hors ligne. Les appels à GitHub ne sont jamais mis en cache. */
const CACHE = "carnet-muscu-v1.19.0";
/** Animations des exercices : gardées d'une version à l'autre (une image modifiée change de nom de fichier). */
const IMAGES = "carnet-images";
const SHELL = ["./", "index.html", "style.css", "app.js", "manifest.webmanifest", "demarrage.json", "fiches/fiches.json", "icons/icon-192.png", "icons/icon-512.png",
  // carte du corps de l'accueil
  "img/muscles/front.webp", "img/muscles/back.webp", ...[1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 16].map((n) => `img/muscles/main/muscle-${n}.svg`)];
self.addEventListener("install", (e) => { e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener("activate", (e) => { e.waitUntil(caches.keys().then((ks) => Promise.all(ks.filter((k) => k !== CACHE && k !== IMAGES).map((k) => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.hostname === "api.github.com") return;
  if (url.origin === location.origin && url.pathname.includes("/fiches/anim/")) {
    e.respondWith(caches.open(IMAGES).then((c) => c.match(e.request).then((r) => r || fetch(e.request).then((resp) => { if (resp.ok) c.put(e.request, resp.clone()); return resp; }))));
  } else if (url.origin === location.origin) {
    // Réseau d'abord pour avoir la dernière version, cache si hors ligne.
    // « no-cache » : on revalide toujours auprès de GitHub Pages, pour qu'une mise à jour arrive dès le rechargement.
    e.respondWith(fetch(url.href, { cache: "no-cache", credentials: "same-origin" }).then((r) => { const copy = r.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return r; }).catch(() => caches.match(e.request).then((r) => r || caches.match("index.html"))));
  } else if (url.hostname.endsWith("fonts.googleapis.com") || url.hostname.endsWith("fonts.gstatic.com") || url.hostname === "raw.githubusercontent.com") {
    e.respondWith(caches.match(e.request).then((r) => r || fetch(e.request).then((resp) => { const copy = resp.clone(); caches.open(CACHE).then((c) => c.put(e.request, copy)); return resp; })));
  }
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: "window" }).then((cs) => (cs.length ? cs[0].focus() : self.clients.openWindow("./#seance"))));
});
