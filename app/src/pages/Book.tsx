import { useCallback, useEffect, useState } from 'react'
import { duration, hours, loadBook, megabytes, type Book } from '../data'
import { downloadBook, downloadedSet, removeBook } from '../offline'
import { usePlayer } from '../player'
import { href } from '../router'
import { getBookLast, getFinished } from '../storage'
import { Cover, ErrorBox, Header, Icon, Progress, Spinner } from '../ui'

export default function BookPage({ id }: { id: string }) {
  const [book, setBook] = useState<Book | null>(null)
  const [failed, setFailed] = useState(false)
  const [saved, setSaved] = useState<Set<string>>(new Set())
  const [progress, setProgress] = useState<[number, number] | null>(null)
  const [dlError, setDlError] = useState(false)
  const player = usePlayer()

  const load = useCallback(() => {
    setFailed(false)
    loadBook(id).then(
      (b) => {
        setBook(b)
        downloadedSet(b).then(setSaved)
      },
      () => setFailed(true),
    )
  }, [id])
  useEffect(load, [load])

  if (failed) return <><Header back={href.home()} /><ErrorBox retry={load} /></>
  if (!book) return <><Header back={href.home()} /><Spinner /></>

  const finished = getFinished(book.id)
  const lastN = getBookLast(book.id)
  const resume = Math.max(0, book.chapters.findIndex((c) => c.n === lastN))
  const allSaved = saved.size === book.chapters.length

  const download = async () => {
    setDlError(false)
    try {
      await downloadBook(book, (d, t) => setProgress([d, t]))
    } catch {
      setDlError(true)
    }
    setProgress(null)
    setSaved(await downloadedSet(book))
  }
  const remove = async () => {
    await removeBook(book)
    setSaved(await downloadedSet(book))
  }

  return (
    <main>
      <Header back={href.home()} title={book.title} />
      <section className="book-hero">
        <Cover id={book.id} title={book.title} src={book.cover} size="lg" />
        <div className="book-hero-text">
          <h1>{book.title}</h1>
          <p className="muted">{book.author}</p>
          <div className="chips">
            <span className="chip"><Icon name="text" size={16} />{book.count} ابواب</span>
            <span className="chip"><Icon name="headphones" size={16} />{hours(book.secs)}</span>
            <span className="chip" dir="ltr">{megabytes(book.bytes)}</span>
          </div>
        </div>
      </section>

      <div className="page">
        <div className="book-actions">
          <button className="btn btn-primary" onClick={() => player.play(book, resume)}>
            <Icon name="play" />
            {lastN ? 'جاری رکھیں' : 'سننا شروع کریں'}
          </button>
          <a className="btn btn-outline" href={href.read(book.id, book.chapters[resume].n)}>
            <Icon name="book" />
            پڑھیں
          </a>
        </div>

        {finished.size > 0 && (
          <div className="book-progress">
            <div className="row">
              <span>پیش رفت</span>
              <span className="muted"><bdi dir="ltr">{finished.size} / {book.count}</bdi> ابواب سن لیے</span>
            </div>
            <Progress value={finished.size / book.count} label="کتاب میں پیش رفت" />
          </div>
        )}

        <div className="offline-card">
          {progress ? (
            <>
              <div className="row">
                <span>ڈاؤن لوڈ ہو رہا ہے…</span>
                <span className="muted" dir="ltr">{progress[0]} / {progress[1]}</span>
              </div>
              <Progress value={progress[1] ? progress[0] / progress[1] : 0} label="ڈاؤن لوڈ" />
            </>
          ) : allSaved ? (
            <div className="row">
              <span className="ok"><Icon name="done" size={20} /> آف لائن سننے کے لیے محفوظ ہے</span>
              <button className="btn-text" onClick={remove}><Icon name="trash" size={18} /> ہٹائیں</button>
            </div>
          ) : (
            <button className="row offline-btn" onClick={download}>
              <span><Icon name="download" size={20} /> آف لائن سننے کے لیے ڈاؤن لوڈ کریں</span>
              <span className="muted" dir="ltr">{megabytes(book.bytes)}</span>
            </button>
          )}
          {dlError && <p className="player-error">ڈاؤن لوڈ مکمل نہیں ہوا، دوبارہ کوشش کریں</p>}
        </div>

        <div className="section-head">
          <h2>ابواب</h2>
          <span className="muted">{book.count}</span>
        </div>
        <ol className="chapters">
          {book.chapters.map((c, i) => {
            const current = player.book?.id === book.id && player.index === i
            const done = finished.has(c.n)
            return (
              <li key={c.n} className={current ? 'current' : ''}>
                <a className="chapter-link" href={href.read(book.id, c.n)}>
                  <span className={`badge ${done ? 'badge-done' : ''}`} dir="ltr">
                    {done ? <Icon name="done" size={18} /> : c.num || '•'}
                  </span>
                  <span className="list-text">
                    <strong>{c.title}</strong>
                    <span className="muted">
                      {duration(c.secs)}
                      {saved.has(c.n) && <> · <Icon name="download" size={14} /> محفوظ</>}
                    </span>
                  </span>
                </a>
                <button
                  className="play-small"
                  onClick={() => (current ? player.toggle() : player.play(book, i))}
                  aria-label={current && player.playing ? 'روکیں' : 'سنیں'}
                >
                  <Icon name={current && player.playing ? 'pause' : 'play'} size={20} />
                </button>
              </li>
            )
          })}
        </ol>
      </div>
    </main>
  )
}
