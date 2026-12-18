self.addEventListener("install", (event) => {
    event.waitUntil(self.skipWaiting());
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((cacheNames) =>
            Promise.all(
                cacheNames
                    .filter((name) => name.startsWith("tia-silvana-"))
                    .map((name) => caches.delete(name)),
            ),
        ).then(() => self.clients.claim()),
    );
});
self.addEventListener("install", (event) => {
    event.waitUntil(
        caches.open("tia-silvana-offline-v1")
            .then((cache) => cache.add("/offline/"))
            .then(() => self.skipWaiting()),
    );
});

self.addEventListener("activate", (event) => {
    event.waitUntil(
        caches.keys().then((cacheNames) =>
            Promise.all(
                cacheNames
                    .filter((name) =>
                        name.startsWith("tia-silvana-") &&
                        name !== "tia-silvana-offline-v1",
                    )
                    .map((name) => caches.delete(name)),
            ),
        ).then(() => self.clients.claim()),
    );
});

self.addEventListener("fetch", (event) => {
    const request = event.request;
    if (request.method !== "GET" || request.mode !== "navigate") return;
    if (new URL(request.url).origin !== self.location.origin) return;

    event.respondWith(
        fetch(request).catch(async () => {
            const offlinePage = await caches.match("/offline/", {
                cacheName: "tia-silvana-offline-v1",
            });
            return offlinePage || new Response(
                "Sem conexão. Conecte-se à internet para acessar o sistema.",
                {
                    status: 503,
                    headers: {
                        "Content-Type": "text/plain; charset=utf-8",
                        "Cache-Control": "no-store",
                    },
                },
            );
        }),
    );
});
