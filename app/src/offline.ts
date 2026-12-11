// Offline downloads: chapter MP3s go into the "audio-offline" cache, which the
// service worker plays from. Text is cached too so a downloaded book reads offline.
// Audio URLs carry a content fingerprint (?v=), so a remade chapter counts as not downloaded.
import { audioUrl, textUrl, type Book, type Chapter } from './data'

const AUDIO = 'audio-offline'
const DATA = 'data'
const supported = typeof caches !== 'undefined'

const abs = (u: string) => new URL(u, location.href).href

export async function downloadedSet(book: Book) {
  const out = new Set<string>()
  if (!supported) return out
  const cache = await caches.open(AUDIO)
  const keys = new Set((await cache.keys()).map((r) => r.url))
  for (const c of book.chapters) if (keys.has(abs(audioUrl(book.id, c)))) out.add(c.n)
  return out
}

async function downloadChapter(bookId: string, c: Chapter) {
  if (!supported) throw new Error('offline not supported')
  if (navigator.storage?.persist) navigator.storage.persist().catch(() => {})
  const url = audioUrl(bookId, c)
  const r = await fetch(url, { mode: 'cors' })
  if (!r.ok) throw new Error(`${r.status}`)
  await (await caches.open(AUDIO)).put(url, r)
  const t = await fetch(textUrl(bookId, c.n))
  if (t.ok) await (await caches.open(DATA)).put(textUrl(bookId, c.n), t)
}

/** Delete this book's saved audio; with keep, only copies that are not current. */
async function dropAudio(book: Book, keep = false) {
  if (!supported) return
  const cache = await caches.open(AUDIO)
  const prefix = abs(audioUrl(book.id, { n: '' })).replace(/\.mp3$/, '')
  const current = new Set(book.chapters.map((c) => abs(audioUrl(book.id, c))))
  for (const r of await cache.keys())
    if (r.url.startsWith(prefix) && !(keep && current.has(r.url))) await cache.delete(r)
}

/** Download every chapter not yet saved, a few at a time; reports progress. */
export async function downloadBook(book: Book, onProgress: (done: number, total: number) => void) {
  await dropAudio(book, true)
  const have = await downloadedSet(book)
  const todo = book.chapters.filter((c) => !have.has(c.n))
  let done = 0
  onProgress(0, todo.length)
  const queue = [...todo]
  const worker = async () => {
    for (let c = queue.shift(); c; c = queue.shift()) {
      await downloadChapter(book.id, c)
      onProgress(++done, todo.length)
    }
  }
  await Promise.all([worker(), worker(), worker()])
}

export const removeBook = (book: Book) => dropAudio(book)
