// Install page: shows the right way to install for the visitor's phone.
import '@fontsource/vazirmatn/400.css'
import '@fontsource/vazirmatn/500.css'
import '@fontsource/vazirmatn/700.css'
import './install.css'
import { registerSW } from 'virtual:pwa-register'
import { APK_PATH } from './config'

registerSW({ immediate: true })

const ua = navigator.userAgent
const ios = /iPhone|iPad|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1)
const android = /Android/.test(ua)
const os = ios ? 'ios' : android ? 'android' : 'desktop'
const $ = <T extends HTMLElement>(sel: string) => document.querySelector<T>(sel)!

const standalone =
  matchMedia('(display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true
if (standalone) $('.installed').hidden = false
else $(`[data-os="${os}"]`).hidden = false

// Android: offer the APK if it has been published
if (android) {
  fetch(APK_PATH, { method: 'HEAD' })
    .then((r) => {
      if (r.ok && !(r.headers.get('content-type') || '').includes('text/html')) {
        const a = $<HTMLAnchorElement>('#apk')
        a.href = APK_PATH
        a.hidden = false
        $('#apk-help').hidden = false
      }
    })
    .catch(() => {})
}

// Chrome on Android and computers: one-tap install of the web app
type InstallEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> }
let deferred: InstallEvent | null = null
window.addEventListener('beforeinstallprompt', (e) => {
  e.preventDefault()
  deferred = e as InstallEvent
  for (const id of ['#one-tap', '#one-tap-desktop']) $(id).hidden = false
})
for (const id of ['#one-tap', '#one-tap-desktop']) {
  $(id).addEventListener('click', async () => {
    if (!deferred) return
    await deferred.prompt()
    const { outcome } = await deferred.userChoice
    if (outcome === 'accepted') {
      $(id).hidden = true
      $('.installed').hidden = false
    }
    deferred = null
  })
}
