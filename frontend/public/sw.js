const CACHE_NAME = "codepulse-shell-v3";
const PRECACHE_ROUTES = [
  "/",
  "/login",
  "/register",
  "/dashboard",
  "/daily",
  "/problems",
  "/contests",
  "/analytics",
  "/weak-topics",
  "/streak",
  "/virtual",
  "/goals",
  "/reviews",
  "/learning",
  "/settings",
  "/downloads",
  "/leaderboard",
  "/battles",
  "/friends",
  "/groups",
  "/teams",
  "/tournaments",
  "/integrations",
  "/recaps",
  "/profile/trophies",
];
const PRECACHE_ASSETS = [
  "/logo.svg",
  "/manifest.webmanifest",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/icon-maskable-512.png",
  "/apple-touch-icon.png",
];

async function cacheRoute(cache, url) {
  try {
    const response = await fetch(url, { cache: "reload" });
    if (!response.ok) return;
    const html = await response.clone().text();
    await cache.put(url, response);
    const assets = new Set();
    for (const match of html.matchAll(/\/_next\/static\/[^"'\s<>\\)]+/g)) assets.add(match[0]);
    await Promise.all([...assets].map((asset) => cache.add(asset).catch(() => undefined)));
  } catch {
    // Skip routes that cannot be fetched while installing.
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then(async (cache) => {
      await Promise.all(PRECACHE_ROUTES.map((url) => cacheRoute(cache, url)));
      await Promise.all(PRECACHE_ASSETS.map((url) => cache.add(url).catch(() => undefined)));
      await self.skipWaiting();
    }),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/downloads/") || url.pathname === "/sw.js") return;

  if (request.mode === "navigate") {
    const network = fetch(request)
      .then((response) => {
        if (response && response.ok) {
          const copy = response.clone();
          void caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return response;
      })
      .catch(() => null);
    event.respondWith(
      network.then(async (response) => {
        if (response) return response;
        const cache = await caches.open(CACHE_NAME);
        return (
          (await cache.match(request, { ignoreSearch: true })) ||
          (await cache.match("/dashboard")) ||
          (await cache.match("/")) ||
          new Response("<!DOCTYPE html><html><body><h1>CODEPULSE</h1><p>You are offline.</p></body></html>", {
            headers: { "Content-Type": "text/html; charset=utf-8" },
          })
        );
      }),
    );
    return;
  }

  const network = fetch(request)
    .then((response) => {
      if (response && response.ok) {
        const copy = response.clone();
        void caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
      }
      return response;
    })
    .catch(() => null);
  event.waitUntil(network.then(() => undefined));
  event.respondWith(
    caches.open(CACHE_NAME).then(async (cache) => {
      const cached = await cache.match(request);
      if (cached) return cached;
      const fresh = await network;
      return fresh || Response.error();
    }),
  );
});
