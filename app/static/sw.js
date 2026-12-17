// Casa Z minimal Service Worker (network-first, never caches /api/*)
self.addEventListener('install', (event) => {
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', (event) => {
  // Always hit live Tailscale/local server so chat & MELC state are never stale.
  return;
});
