/* =============================================
   Service Worker — Escudo Legal PWA
   Estrategia:
     - Navegacion / index.html: NETWORK-FIRST
       (siempre baja la version fresca -> los fixes de
        layout/JS se aplican; rompe la trampa del cache viejo).
        Si no hay red, cae al cache (sigue funcionando offline).
     - Assets con hash (JS/CSS/img): cache-first
       (el nombre cambia por build, es seguro cachear).
     - API (/consulta, /salud, ...): siempre network, sin cache.
   CACHE_NAME se versiona por build (1789771671920 se reemplaza
   al compilar) para que 'activate' limpie los caches viejos.
   ============================================= */

const CACHE_NAME = 'abogado-vial-1789771671920';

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
  const req = event.request;
  const url = new URL(req.url);

  // Peticiones al API (RAG): siempre network, sin cache
  if (url.pathname.startsWith('/consulta') ||
      url.pathname.startsWith('/salud')    ||
      url.pathname.startsWith('/audio')    ||
      url.pathname.startsWith('/usuario') ||
      url.pathname.startsWith('/pagos')) {
    event.respondWith(fetch(req));
    return;
  }

  // Navegacion / index.html: NETWORK-FIRST con fallback a cache.
  // Esto garantiza que el HTML (y por ende los bundles con hash
  // a los que apunta) sea SIEMPRE el mas reciente cuando hay red.
  if (req.mode === 'navigate' ||
      url.pathname === '/' ||
      url.pathname === '/index.html') {
    event.respondWith(
      fetch(req)
        .then(response => {
          if (response && response.status === 200) {
            const clone = response.clone();
            caches.open(CACHE_NAME).then(cache => cache.put(req, clone));
          }
          return response;
        })
        .catch(() =>
          caches.match(req).then(cached => cached || caches.match('/index.html'))
        )
    );
    return;
  }

  // Assets estaticos con hash: cache-first con fallback a network
  event.respondWith(
    caches.match(req).then(cached => {
      if (cached) return cached;
      return fetch(req).then(response => {
        // Cachear solo respuestas OK de nuestro origen
        if (
          response &&
          response.status === 200 &&
          response.type === 'basic'
        ) {
          const clone = response.clone();
          caches.open(CACHE_NAME).then(cache => cache.put(req, clone));
        }
        return response;
      });
    })
  );
});
