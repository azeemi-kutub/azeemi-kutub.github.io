import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { asset, audioUrl, chapterLabel, type Book } from './data'
import { getPosition, getRate, markFinished, setLast, setPosition, setRate as saveRate } from './storage'

type PlayerState = {
  book: Book | null
  index: number
  playing: boolean
  loading: boolean
  time: number
  duration: number
  rate: number
  error: boolean
}

type PlayerApi = PlayerState & {
  play: (book: Book, index: number) => void
  toggle: () => void
  seek: (secs: number) => void
  skip: (delta: number) => void
  next: () => void
  prev: () => void
  setRate: (r: number) => void
}

const Ctx = createContext<PlayerApi | null>(null)
export const usePlayer = () => {
  const v = useContext(Ctx)
  if (!v) throw new Error('usePlayer outside PlayerProvider')
  return v
}

export const RATES = [0.75, 1, 1.25, 1.5, 1.75, 2]

/** One <audio> element for the whole app, so playback continues across pages. */
export function PlayerProvider({ children }: { children: ReactNode }) {
  const audio = useRef<HTMLAudioElement>(null)
  const [s, setS] = useState<PlayerState>({
    book: null, index: 0, playing: false, loading: false, time: 0, duration: 0, rate: getRate(), error: false,
  })
  const cur = useRef(s)
  cur.current = s
  const lastSave = useRef(0)

  const chapter = s.book?.chapters[s.index]

  const load = useCallback((book: Book, index: number, autoplay: boolean) => {
    const a = audio.current
    if (!a) return
    const c = book.chapters[index]
    setLast(book.id, c.n)
    setS((p) => ({ ...p, book, index, time: getPosition(book.id, c.n), duration: c.secs, loading: true, error: false }))
    a.src = audioUrl(book.id, c)
    a.playbackRate = cur.current.rate
    const start = getPosition(book.id, c.n)
    a.onloadedmetadata = () => {
      // resume where the listener stopped, unless they had nearly finished
      if (start > 0 && start < a.duration - 5) a.currentTime = start
      a.onloadedmetadata = null
    }
    if (autoplay) a.play().catch(() => setS((p) => ({ ...p, playing: false, loading: false })))
  }, [])

  const play = useCallback(
    (book: Book, index: number) => {
      const p = cur.current
      if (p.book?.id === book.id && p.index === index) {
        audio.current?.play()
        return
      }
      load(book, index, true)
    },
    [load],
  )

  const toggle = useCallback(() => {
    const a = audio.current
    if (!a || !cur.current.book) return
    if (a.paused) a.play().catch(() => {})
    else a.pause()
  }, [])

  const seek = useCallback((secs: number) => {
    const a = audio.current
    if (a) a.currentTime = Math.max(0, Math.min(secs, a.duration || secs))
  }, [])
  const skip = useCallback((d: number) => audio.current && seek(audio.current.currentTime + d), [seek])

  const next = useCallback(() => {
    const { book, index } = cur.current
    if (book && index < book.chapters.length - 1) load(book, index + 1, true)
  }, [load])
  const prev = useCallback(() => {
    const { book, index } = cur.current
    const a = audio.current
    if (a && a.currentTime > 5) seek(0)
    else if (book && index > 0) load(book, index - 1, true)
  }, [load, seek])

  const setRate = useCallback((r: number) => {
    saveRate(r)
    if (audio.current) audio.current.playbackRate = r
    setS((p) => ({ ...p, rate: r }))
  }, [])

  // audio element events -> state, and saving the listening position
  useEffect(() => {
    const a = audio.current!
    const save = () => {
      const { book, index } = cur.current
      if (book) setPosition(book.id, book.chapters[index].n, a.currentTime)
    }
    const on: Record<string, () => void> = {
      play: () => setS((p) => ({ ...p, playing: true })),
      playing: () => setS((p) => ({ ...p, loading: false, playing: true })),
      waiting: () => setS((p) => ({ ...p, loading: true })),
      pause: () => {
        setS((p) => ({ ...p, playing: false, loading: false }))
        save()
      },
      timeupdate: () => {
        setS((p) => ({ ...p, time: a.currentTime }))
        if (Date.now() - lastSave.current > 5000) {
          lastSave.current = Date.now()
          save()
        }
      },
      durationchange: () => isFinite(a.duration) && setS((p) => ({ ...p, duration: a.duration })),
      error: () => setS((p) => ({ ...p, error: true, loading: false, playing: false })),
      ended: () => {
        const { book, index } = cur.current
        if (book) {
          const n = book.chapters[index].n
          setPosition(book.id, n, 0)
          markFinished(book.id, n)
        }
        next() // continue with the next chapter
      },
    }
    for (const [k, f] of Object.entries(on)) a.addEventListener(k, f)
    return () => {
      for (const [k, f] of Object.entries(on)) a.removeEventListener(k, f)
    }
  }, [next])

  // lock-screen and notification controls
  useEffect(() => {
    const ms = navigator.mediaSession
    if (!ms || !s.book || !chapter) return
    ms.metadata = new MediaMetadata({
      title: chapterLabel(chapter),
      artist: s.book.author,
      album: s.book.title,
      artwork: [{ src: asset('icons/icon-512.png'), sizes: '512x512', type: 'image/png' }],
    })
    const handlers: [MediaSessionAction, MediaSessionActionHandler][] = [
      ['play', () => audio.current?.play()],
      ['pause', () => audio.current?.pause()],
      ['seekbackward', () => skip(-15)],
      ['seekforward', () => skip(30)],
      ['previoustrack', prev],
      ['nexttrack', next],
      ['seekto', (d) => d.seekTime != null && seek(d.seekTime)],
    ]
    for (const [action, h] of handlers) {
      try {
        ms.setActionHandler(action, h)
      } catch {
        /* action not supported on this browser */
      }
    }
  }, [s.book, chapter, skip, prev, next, seek])

  const api = useMemo(() => ({ ...s, play, toggle, seek, skip, next, prev, setRate }), [s, play, toggle, seek, skip, next, prev, setRate])
  return (
    <Ctx.Provider value={api}>
      {children}
      <audio ref={audio} preload="metadata" />
    </Ctx.Provider>
  )
}
