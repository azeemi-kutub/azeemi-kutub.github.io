import audioRepos from './audio-repos.json'

/** URL of a file shipped with the app: works at a domain root or under a path (GitHub Pages). */
export const asset = (p: string) => import.meta.env.BASE_URL + p.replace(/^\//, '')
// Audio: /audio/<book>/<NNN>.mp3 next to the app by default (local dev). In production several books share
// a GitHub Pages repository: <VITE_AUDIO_BASE><repo>/<book>/<NNN>.mp3 (tools/publish_audio.py keeps the list).
const AUDIO_BASE: string | undefined = import.meta.env.VITE_AUDIO_BASE
const audioDir = (bookId: string) =>
  AUDIO_BASE ? `${AUDIO_BASE}${(audioRepos as Record<string, string>)[bookId]}/${bookId}/` : asset(`audio/${bookId}/`)

export type BookInfo = {
  id: string
  title: string
  author: string
  words: number
  secs: number
  bytes: number
  count: number
  cover?: string | null
}
export type Chapter = { n: string; num: string; title: string; words: number; secs: number; bytes: number; v?: string }
export type Book = BookInfo & { chapters: Chapter[] }
export type Block = { kind: 'h' | 'p'; text: string }

const memo = new Map<string, Promise<unknown>>()
function getJSON<T>(url: string): Promise<T> {
  if (!memo.has(url)) {
    const p = fetch(url).then((r) => {
      if (!r.ok) throw new Error(`${r.status} ${url}`)
      return r.json()
    })
    p.catch(() => memo.delete(url))
    memo.set(url, p)
  }
  return memo.get(url) as Promise<T>
}

export const loadBooks = () => getJSON<BookInfo[]>(asset('data/books.json'))
export const loadBook = (id: string) => getJSON<Book>(asset(`data/books/${id}.json`))

export const textUrl = (bookId: string, n: string) => asset(`data/text/${bookId}/${n}.txt`)
export const audioUrl = (bookId: string, c: { n: string; v?: string }) =>
  `${audioDir(bookId)}${c.n}.mp3${c.v ? `?v=${c.v}` : ''}`

/** Chapter text files: "# title" first, then "## heading" or paragraphs, separated by blank lines. */
export async function loadText(bookId: string, n: string): Promise<Block[]> {
  const r = await fetch(textUrl(bookId, n))
  if (!r.ok) throw new Error(`${r.status}`)
  const raw = await r.text()
  return raw
    .split(/\n\s*\n/)
    .map((b) => b.trim())
    .filter((b) => b && !b.startsWith('# '))
    .map((b) => (b.startsWith('## ') ? { kind: 'h', text: b.slice(3) } : { kind: 'p', text: b }))
}

export const chapterLabel = (c: Chapter) => (c.num ? `${c.num}۔ ${c.title}` : c.title)

/** 27539 -> "7 گھنٹے 38 منٹ"; short chapters -> "8 منٹ" */
export function duration(secs: number) {
  const h = Math.floor(secs / 3600)
  const m = Math.round((secs % 3600) / 60)
  if (h === 0) return `${Math.max(1, m)} منٹ`
  return `${h} گھنٹے${m ? ` ${m} منٹ` : ''}`
}

/** Short form for chips: "7.6 گھنٹے" or "45 منٹ" */
export function hours(secs: number) {
  if (secs < 3600) return `${Math.max(1, Math.round(secs / 60))} منٹ`
  return `${Math.round(secs / 360) / 10} گھنٹے`
}

/** 75 -> "1:15" for the player clock */
export function clock(secs: number) {
  if (!isFinite(secs) || secs < 0) secs = 0
  const s = Math.floor(secs)
  const h = Math.floor(s / 3600)
  const mm = String(Math.floor((s % 3600) / 60)).padStart(h ? 2 : 1, '0')
  const ss = String(s % 60).padStart(2, '0')
  return h ? `${h}:${mm}:${ss}` : `${mm}:${ss}`
}

export const megabytes = (bytes: number) => `${Math.max(1, Math.round(bytes / 1e6))} MB`

/** A calm colour pair per book, picked from its id, for generated covers. */
const COVERS: [string, string][] = [
  ['#1e3a8a', '#3b6fd8'],
  ['#312e81', '#5b54c9'],
  ['#0e4f63', '#1f8aa6'],
  ['#3b2a6b', '#7353b8'],
  ['#1f3b5c', '#3f6f9e'],
  ['#14532d', '#2f8a5a'],
  ['#4a2c55', '#86508f'],
  ['#263248', '#4b5e80'],
]
export function coverColors(id: string): [string, string] {
  let h = 0
  for (const ch of id) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return COVERS[h % COVERS.length]
}
