import { createReadStream, statSync } from 'node:fs'
import type { IncomingMessage, ServerResponse } from 'node:http'
import { resolve } from 'node:path'
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv, type Plugin } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import { APP_NAME, APP_SHORT_NAME, APP_DESCRIPTION, THEME } from './src/config.ts'

// Local testing only: serve ../media/audio at <base>audio/ with byte ranges so seeking works.
// On GitHub Pages the audio is in separate repositories instead (VITE_AUDIO_BASE in .env.pages).
function localAudio(base: string): Plugin {
  const root = resolve(__dirname, '../media/audio')
  const serve = (req: IncomingMessage, res: ServerResponse, next: () => void) => {
    const file = resolve(root, decodeURIComponent((req.url || '').split('?')[0]).replace(/^\/+/, ''))
    if (!file.startsWith(root)) return next()
    let size: number
    try {
      size = statSync(file).size
    } catch {
      return next()
    }
    const m = /bytes=(\d*)-(\d*)/.exec(req.headers.range || '')
    const start = m && m[1] ? +m[1] : 0
    const end = m && m[2] ? +m[2] : size - 1
    res.setHeader('Accept-Ranges', 'bytes')
    res.setHeader('Content-Type', 'audio/mpeg')
    res.setHeader('Content-Length', end - start + 1)
    if (m) {
      res.statusCode = 206
      res.setHeader('Content-Range', `bytes ${start}-${end}/${size}`)
    }
    createReadStream(file, { start, end }).pipe(res)
  }
  return {
    name: 'local-audio',
    configureServer: (server) => void server.middlewares.use(`${base}audio`, serve),
    configurePreviewServer: (server) => void server.middlewares.use(`${base}audio`, serve),
  }
}

// The site's path: '/' at a domain root, '/<repo>/' on GitHub Pages (VITE_BASE in .env.pages).
export default defineConfig(({ mode }) => {
  const base = loadEnv(mode, __dirname, 'VITE_').VITE_BASE || '/'
  return {
  base,
  plugins: [react(), localAudio(base), VitePWA({
    strategies: 'injectManifest',
    srcDir: 'src',
    filename: 'sw.ts',
    registerType: 'autoUpdate',
    injectRegister: false,
    injectManifest: {
      globPatterns: ['**/*.{js,css,html,woff2,png,svg}'],
      globIgnores: ['data/**'],
    },
    manifest: {
      name: APP_NAME,
      short_name: APP_SHORT_NAME,
      description: APP_DESCRIPTION,
      lang: 'ur',
      dir: 'rtl',
      start_url: base,
      scope: base,
      display: 'standalone',
      orientation: 'portrait',
      background_color: THEME.background,
      theme_color: THEME.primary,
      icons: [
        { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png', purpose: 'any' },
        { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' },
        { src: 'icons/icon-192-maskable.png', sizes: '192x192', type: 'image/png', purpose: 'maskable' },
        { src: 'icons/icon-512-maskable.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
      ],
    },
  })],
  build: {
    rollupOptions: {
      input: { main: resolve(__dirname, 'index.html'), install: resolve(__dirname, 'install.html') },
    },
  },
  }
})
