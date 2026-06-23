/* =============================================
   Service Worker — Abogado Vial PWA
   Estrategia: cache-first para app-shell,
   network-first para /consulta y /salud.
   ============================================= */

const CACHE_NAME = 'abogado-vial-v1';

// Archivos del app-shell que se cachean en install
const APP_SHELL = [
  '/',
  '/index.html',
];

// ---- INSTALL: pre-cachear app-shell ----
self.addEventListener('install', event => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(cache => cache.addAll(APP_SHELL))
  );
  self.skipWaiting();
});

// ---- ACTIVATE: limpiar caches viejos ----
self.addEventListener('activate', event => {
  event.waitUntil(
    caches.keys().then(keys =>
      Promise.all(
        keys
          .filter(k => k !== CACHE_NAME)
          .map(k => caches.delete(k))
      )
    )
  );
  self.clients.claim();
});

// ---- FETCH ----
self.addEventListener('fetch', event => {
  const url = new URL(event.request.url);

  // Peticiones al API (RAG): siempre network, sin cache
  if (url.pathname.startsWith('/consulta') ||
      url.pathname.startsWith('/salud')    ||
      url.pathname.startsWith('/audio')    ||
      url.pathname.startsWith('/usuario') ||
      url.pathname.startsWith('/pagos')) {
    event.respondWith(fetch(event.request));
    return;
  }

  // App-shell y assets estaticos: cache-first con fallback a network
  event.respondWith(
    caches.match(event.request).then(cached => {
      if (cached) return cached;
      return fetch(event.request).then(response => {
        // Cachear solo respuestas OK de nuestro origen
        if (
          response &&
          response.status === 200 &&
          response.type === 'basic'
        ) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(event.request, clone));
        }
        return response;
      });
    })
  );
});
