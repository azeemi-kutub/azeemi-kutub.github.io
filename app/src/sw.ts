/// <reference lib="webworker" />
// Service worker: makes the app work offline.
// - The app itself (code, font, icons) is precached at install.
// - Book lists and chapter text: served from cache, refreshed in the background.
// - Chapter audio: played from the "audio-offline" cache when the listener has
//   downloaded it (with byte-range support so seeking works), otherwise streamed.
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from 'workbox-precaching'
import { NavigationRoute, registerRoute } from 'workbox-routing'
import { CacheFirst, StaleWhileRevalidate } from 'workbox-strategies'
import { createPartialResponse } from 'workbox-range-requests'
import { clientsClaim } from 'workbox-core'

declare const self: ServiceWorkerGlobalScope & { __WB_MANIFEST: Array<string | { url: string; revision: string | null }> }

const BASE = import.meta.env.BASE_URL // '/' or '/<repo>/' on GitHub Pages

self.skipWaiting()
clientsClaim()
cleanupOutdatedCaches()
precacheAndRoute(self.__WB_MANIFEST)

registerRoute(
  new NavigationRoute(createHandlerBoundToURL(BASE + 'index.html'), { denylist: [new RegExp(`^${BASE}install`), /\.apk$/] }),
)

registerRoute(({ url }) => url.pathname.startsWith(BASE + 'data/'), new StaleWhileRevalidate({ cacheName: 'data' }))
registerRoute(({ url }) => url.pathname.startsWith(BASE + 'covers/'), new CacheFirst({ cacheName: 'covers' }))

registerRoute(
  ({ url }) => url.pathname.endsWith('.mp3'),
  async ({ request }) => {
    const cache = await caches.open('audio-offline')
    const cached = await cache.match(request.url)
    if (!cached) return fetch(request)
    return request.headers.has('range') ? createPartialResponse(request, cached) : cached
  },
)
