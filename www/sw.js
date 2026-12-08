/* KONTEKSTO UZ — Service Worker
   Ilova fayllarini keshlab, oflayn ishlashni ta'minlaydi.
   Yangilanish chiqqanda CACHE_VERSION raqamini oshiring. */
const CACHE_VERSION = "v4-dense-semantic";
const CACHE_NAME = `konteksto-uz-${CACHE_VERSION}`;

const APP_SHELL = [
  "./",
  "./index.html",
  "./manifest.json",
  "./lexicon-data.js",
  "./lexicon-data.json",
  "./semantic-vectors.js",
  "./icon.svg",
  "./icon-192.png",
  "./icon-512.png",
  "./icon-maskable-512.png",
];

// O'rnatish: asosiy fayllarni keshga olish
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(APP_SHELL))
  );
  self.skipWaiting();
});

// Faollashtirish: eski keshlarni o'chirish
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k.startsWith("konteksto-uz-") && k !== CACHE_NAME)
            .map((k) => caches.delete(k))
        )
      )
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  const req = event.request;
  const url = new URL(req.url);

  // Faqat GET va o'z domenimizdagi so'rovlar; AI server (/api/...) keshlanmaydi
  if (req.method !== "GET") return;
  if (url.origin !== self.location.origin) return;
  if (url.pathname.includes("/api/")) return;

  // Sahifa ochilishi: avval tarmoq (yangi versiya), bo'lmasa keshdagi nusxa
  if (req.mode === "navigate") {
    event.respondWith(
      fetch(req)
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put("./index.html", copy));
          return res;
        })
        .catch(() => caches.match("./index.html"))
    );
    return;
  }

  // Qolgan fayllar (ikonka, manifest): avval kesh, fonda yangilash
  event.respondWith(
    caches.match(req).then((cached) => {
      const network = fetch(req)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((c) => c.put(req, copy));
          }
          return res;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
