// Cloudflare Worker that runs only for /audio/* (see wrangler.jsonc "run_worker_first").
// Cloudflare's static assets ignore HTTP Range requests, but audio players need them:
// iPhone Safari won't play audio without them and seeking breaks in Chrome. This
// answers Range requests by streaming just the requested bytes of the stored file.
// Every other path is served straight from the static assets, never touching this code.

interface Env {
  ASSETS: { fetch: (input: Request | string, init?: RequestInit) => Promise<Response> }
}

import sizes from './audio-sizes.json'

declare const FixedLengthStream: { new (length: number): TransformStream<Uint8Array, Uint8Array> }

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const range = request.headers.get('range')
    const asset = await env.ASSETS.fetch(new Request(request.url, { method: request.method === 'HEAD' ? 'HEAD' : 'GET' }))
    const headers = new Headers(asset.headers)
    headers.set('Accept-Ranges', 'bytes')
    headers.set('Access-Control-Allow-Origin', '*')
    headers.set('Cache-Control', 'public, max-age=86400')

    const path = decodeURIComponent(new URL(request.url).pathname)
    const size = Number(asset.headers.get('content-length')) || (sizes as Record<string, number>)[path] || 0
    if (!range || asset.status !== 200 || !size) {
      return new Response(asset.body, { status: asset.status, headers })
    }

    const m = /^bytes=(\d*)-(\d*)$/.exec(range.trim())
    let start = m && m[1] !== '' ? Number(m[1]) : NaN
    let end = m && m[2] !== '' ? Number(m[2]) : size - 1
    if (m && m[1] === '' && m[2] !== '') {
      // suffix range: the last N bytes
      start = Math.max(0, size - Number(m[2]))
      end = size - 1
    }
    if (!m || isNaN(start) || start >= size || end < start) {
      headers.set('Content-Range', `bytes */${size}`)
      return new Response(null, { status: 416, headers })
    }
    end = Math.min(end, size - 1)
    const length = end - start + 1
    headers.set('Content-Range', `bytes ${start}-${end}/${size}`)
    headers.set('Content-Length', String(length))
    if (request.method === 'HEAD' || !asset.body) return new Response(null, { status: 206, headers })

    // pass through only bytes start..end of the file
    let pos = 0
    const slice = new TransformStream<Uint8Array, Uint8Array>({
      transform(chunk, ctl) {
        const from = Math.max(start - pos, 0)
        const to = Math.min(end + 1 - pos, chunk.length)
        if (to > from) ctl.enqueue(chunk.subarray(from, to))
        pos += chunk.length
        if (pos > end) ctl.terminate()
      },
    })
    const fixed = new FixedLengthStream(length)
    asset.body.pipeThrough(slice).pipeTo(fixed.writable).catch(() => {})
    return new Response(fixed.readable, { status: 206, headers })
  },
}
