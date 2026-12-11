import { useEffect, useMemo, useState } from 'react'
import { APP_SHORT_NAME } from '../config'
import { asset, chapterLabel, hours, loadBook, loadBooks, type Book, type BookInfo } from '../data'
import { usePlayer } from '../player'
import { href } from '../router'
import { getLast, getPosition } from '../storage'
import { Cover, ErrorBox, Icon, Progress, Spinner } from '../ui'

/** Ignore vowel marks, hamza forms and spacing when searching. */
const fold = (s: string) =>
  s
    .normalize('NFC')
    .replace(/[ً-ٰٟؐ-ؚ]/g, '')
    .replace(/[ۂۀ]/g, 'ہ')
    .replace(/ي/g, 'ی')
    .replace(/ك/g, 'ک')
    .replace(/\s+/g, ' ')
    .trim()

const standalone = () =>
  matchMedia('(display-mode: standalone)').matches || (navigator as { standalone?: boolean }).standalone === true

function ContinueCard() {
  const last = getLast()
  const [book, setBook] = useState<Book | null>(null)
  const player = usePlayer()
  useEffect(() => {
    if (last) loadBook(last.book).then(setBook, () => {})
  }, [last?.book])
  if (!last || !book) return null
  const index = book.chapters.findIndex((c) => c.n === last.n)
  if (index < 0) return null
  const c = book.chapters[index]
  const isCurrent = player.book?.id === book.id && player.index === index
  const pos = isCurrent ? player.time : getPosition(book.id, c.n)
  return (
    <section className="continue" aria-label="جہاں چھوڑا تھا">
      <a className="continue-main" href={href.read(book.id, c.n)}>
        <Cover id={book.id} title={book.title} src={book.cover} size="sm" />
        <span className="continue-text">
          <span className="eyebrow">جہاں چھوڑا تھا</span>
          <strong>{chapterLabel(c)}</strong>
          <span className="muted">{book.title}</span>
        </span>
      </a>
      <button
        className="round-play"
        onClick={() => (isCurrent ? player.toggle() : player.play(book, index))}
        aria-label={isCurrent && player.playing ? 'روکیں' : 'سنیں'}
      >
        <Icon name={isCurrent && player.playing ? 'pause' : 'play'} size={26} />
      </button>
      <Progress value={c.secs ? pos / c.secs : 0} label="باب میں پیش رفت" />
    </section>
  )
}

type Hit = { book: Book; index: number }

export default function Home() {
  const [books, setBooks] = useState<BookInfo[] | null>(null)
  const [failed, setFailed] = useState(false)
  const [q, setQ] = useState('')
  const [all, setAll] = useState<Book[] | null>(null)

  const load = () => {
    setFailed(false)
    loadBooks().then(setBooks, () => setFailed(true))
  }
  useEffect(load, [])

  // chapter titles are searched too: load every book's chapter list on first search
  useEffect(() => {
    if (q.trim().length >= 2 && books && !all) {
      Promise.all(books.map((b) => loadBook(b.id))).then(setAll, () => {})
    }
  }, [q, books, all])

  const query = fold(q)
  const shown = useMemo(
    () => (books && query ? books.filter((b) => fold(b.title).includes(query)) : books),
    [books, query],
  )
  const hits = useMemo<Hit[]>(() => {
    if (!all || query.length < 2) return []
    const out: Hit[] = []
    for (const book of all)
      book.chapters.forEach((c, index) => fold(c.title).includes(query) && out.push({ book, index }))
    return out.slice(0, 50)
  }, [all, query])

  const totalSecs = books?.reduce((s, b) => s + b.secs, 0) ?? 0

  return (
    <main>
      <header className="hero">
        <div className="hero-inner">
          <div className="hero-row">
            <div>
              <h1>{APP_SHORT_NAME}</h1>
              <p>خواجہ شمس الدین عظیمیؒ کی کتابیں، پڑھیں اور سنیں</p>
            </div>
            {!standalone() && (
              <a className="hero-install" href={asset('install')}>
                <Icon name="download" size={18} />
                ایپ
              </a>
            )}
          </div>
          <label className="search">
            <Icon name="search" />
            <input
              type="search"
              placeholder="کتاب یا باب تلاش کریں"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
            {q && (
              <button className="search-clear" onClick={() => setQ('')} aria-label="صاف کریں">
                <Icon name="close" size={18} />
              </button>
            )}
          </label>
        </div>
      </header>

      <div className="page">
        {!query && <ContinueCard />}

        {failed && <ErrorBox retry={load} />}
        {!books && !failed && <Spinner />}

        {shown && shown.length > 0 && (
          <>
            <div className="section-head">
              <h2>{query ? 'کتابیں' : 'تمام کتابیں'}</h2>
              {!query && books && (
                <span className="muted">
                  {books.length} {books.length === 1 ? 'کتاب' : 'کتابیں'} · {hours(totalSecs)}
                </span>
              )}
            </div>
            <ul className="book-grid">
              {shown.map((b) => (
                <li key={b.id}>
                  <a className="book-card" href={href.book(b.id)}>
                    <Cover id={b.id} title={b.title} src={b.cover} />
                    <span className="book-meta">
                      <span>{b.count} ابواب</span>
                      <span>{hours(b.secs)}</span>
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}

        {hits.length > 0 && (
          <>
            <div className="section-head">
              <h2>ابواب</h2>
              <span className="muted">{hits.length}</span>
            </div>
            <ul className="list">
              {hits.map(({ book, index }) => (
                <li key={`${book.id}/${index}`}>
                  <a className="list-item" href={href.read(book.id, book.chapters[index].n)}>
                    <Cover id={book.id} title={book.title} src={book.cover} size="sm" />
                    <span className="list-text">
                      <strong>{chapterLabel(book.chapters[index])}</strong>
                      <span className="muted">{book.title}</span>
                    </span>
                  </a>
                </li>
              ))}
            </ul>
          </>
        )}

        {books && query && shown?.length === 0 && hits.length === 0 && (
          <p className="empty">«{q}» کے لیے کچھ نہیں ملا</p>
        )}
      </div>
    </main>
  )
}
