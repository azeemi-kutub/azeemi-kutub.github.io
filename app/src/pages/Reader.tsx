import { useCallback, useEffect, useState } from 'react'
import { chapterLabel, duration, loadBook, loadText, type Block, type Book } from '../data'
import { usePlayer } from '../player'
import { href } from '../router'
import { getFontScale, setFontScale, setLast } from '../storage'
import { ErrorBox, Header, Icon, Spinner } from '../ui'

function useScrollProgress() {
  const [v, setV] = useState(0)
  useEffect(() => {
    const on = () => {
      const max = document.documentElement.scrollHeight - innerHeight
      setV(max > 0 ? scrollY / max : 0)
    }
    on()
    addEventListener('scroll', on, { passive: true })
    addEventListener('resize', on)
    return () => {
      removeEventListener('scroll', on)
      removeEventListener('resize', on)
    }
  }, [])
  return v
}

export default function Reader({ id, n }: { id: string; n: string }) {
  const [book, setBook] = useState<Book | null>(null)
  const [blocks, setBlocks] = useState<Block[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [scale, setScale] = useState(getFontScale)
  const player = usePlayer()
  const scrolled = useScrollProgress()

  const load = useCallback(() => {
    setFailed(false)
    Promise.all([loadBook(id), loadText(id, n)]).then(
      ([b, t]) => {
        setBook(b)
        setBlocks(t)
        setLast(id, n)
      },
      () => setFailed(true),
    )
  }, [id, n])
  useEffect(load, [load])

  const zoom = (d: number) => {
    const s = Math.min(1.8, Math.max(0.8, Math.round((scale + d) * 10) / 10))
    setScale(s)
    setFontScale(s)
  }

  if (failed) return <><Header back={href.book(id)} /><ErrorBox retry={load} /></>
  if (!book || !blocks) return <><Header back={href.book(id)} /><Spinner /></>

  const index = book.chapters.findIndex((c) => c.n === n)
  const c = book.chapters[index]
  const prev = book.chapters[index - 1]
  const next = book.chapters[index + 1]
  const current = player.book?.id === id && player.index === index

  return (
    <main className="reader">
      <Header back={href.book(id)} title={book.title}>
        <div className="text-size" role="group" aria-label="متن کا سائز">
          <button onClick={() => zoom(-0.1)} aria-label="چھوٹا متن">ع</button>
          <button onClick={() => zoom(0.1)} aria-label="بڑا متن" className="big">ع</button>
        </div>
      </Header>
      <div className="read-progress" style={{ transform: `scaleX(${scrolled})` }} />

      <div className="page read-page">
        <div className="chapter-head">
          <h2>{chapterLabel(c)}</h2>
          <span className="muted">
            باب <bdi dir="ltr">{index + 1} / {book.chapters.length}</bdi> · {duration(c.secs)}
          </span>
          <button
            className={`btn ${current && player.playing ? 'btn-soft' : 'btn-primary'}`}
            onClick={() => (current ? player.toggle() : player.play(book, index))}
          >
            <Icon name={current && player.playing ? 'pause' : 'headphones'} />
            {current && player.playing ? 'روکیں' : 'یہ باب سنیں'}
          </button>
        </div>

        <article className="text" style={{ fontSize: `${scale * 1.15}rem` }}>
          {blocks.map((b, i) => (b.kind === 'h' ? <h3 key={i}>{b.text}</h3> : <p key={i}>{b.text}</p>))}
        </article>

        <nav className="chapter-nav">
          {prev ? (
            <a href={href.read(id, prev.n)}>
              <span className="muted">→ پچھلا باب</span>
              <strong>{prev.title}</strong>
            </a>
          ) : <span />}
          {next ? (
            <a href={href.read(id, next.n)} className="next">
              <span className="muted">اگلا باب ←</span>
              <strong>{next.title}</strong>
            </a>
          ) : <span />}
        </nav>
      </div>
    </main>
  )
}
