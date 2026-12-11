import { useEffect, useState, type CSSProperties, type ReactNode } from 'react'
import { asset, chapterLabel, clock, coverColors } from './data'
import { RATES, usePlayer } from './player'
import { href } from './router'

const paths = {
  play: 'M8 5.14v13.72a1 1 0 0 0 1.52.85l10.6-6.86a1 1 0 0 0 0-1.7L9.52 4.29A1 1 0 0 0 8 5.14z',
  pause: 'M7 4h3a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1zm7 0h3a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-3a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z',
  // media controls stay left-to-right even in Urdu (as in Android/iOS players)
  next: 'M5 6.2v11.6a1 1 0 0 0 1.55.83l8.3-5.8a1 1 0 0 0 0-1.66l-8.3-5.8A1 1 0 0 0 5 6.2zM17 5h2v14h-2z',
  prev: 'M19 6.2v11.6a1 1 0 0 1-1.55.83l-8.3-5.8a1 1 0 0 1 0-1.66l8.3-5.8A1 1 0 0 1 19 6.2zM5 5h2v14H5z',
  back15: 'M12 5V2L7 6l5 4V7a6 6 0 1 1-6 6H4a8 8 0 1 0 8-8z',
  fwd30: 'M12 5V2l5 4-5 4V7a6 6 0 1 0 6 6h2a8 8 0 1 1-8-8z',
  download: 'M11 4h2v8.2l3.3-3.3 1.4 1.4L12 16l-5.7-5.7 1.4-1.4 3.3 3.3zM5 18h14v2H5z',
  done: 'M9.5 16.6 5.4 12.5 4 13.9l5.5 5.5L20.5 8.4 19.1 7z',
  back: 'M9.3 5.3 7.9 6.7 13.2 12l-5.3 5.3 1.4 1.4L16 12z',
  down: 'M5.3 8.3 12 15l6.7-6.7 1.4 1.4L12 17.8 3.9 9.7z',
  trash: 'M9 3h6l1 2h4v2H4V5h4zM6 9h12l-1 11a2 2 0 0 1-2 2H9a2 2 0 0 1-2-2z',
  search: 'M10.5 3a7.5 7.5 0 0 1 6 12l4.7 4.6-1.5 1.5-4.6-4.7A7.5 7.5 0 1 1 10.5 3zm0 2a5.5 5.5 0 1 0 0 11 5.5 5.5 0 0 0 0-11z',
  book: 'M6 3h11a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2zm0 2v14h2V5zm4 0v14h7V5z',
  headphones: 'M12 3a9 9 0 0 0-9 9v6a3 3 0 0 0 3 3h2v-8H5v-1a7 7 0 0 1 14 0v1h-3v8h2a3 3 0 0 0 3-3v-6a9 9 0 0 0-9-9z',
  text: 'M4 5h16v2H4zm0 4h16v2H4zm0 4h16v2H4zm0 4h10v2H4z',
  close: 'M6.4 5 12 10.6 17.6 5 19 6.4 13.4 12l5.6 5.6-1.4 1.4-5.6-5.6L6.4 19 5 17.6 10.6 12 5 6.4z',
}
export type IconName = keyof typeof paths

export function Icon({ name, size = 24 }: { name: IconName; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" fill="currentColor">
      <path d={paths[name]} />
    </svg>
  )
}

/** Book cover: the printed cover from the book's PDF when there is one,
 *  otherwise a generated cover (colour from the book id, title, star ornament). */
export function Cover({ id, title, src, size = 'md' }: { id: string; title: string; src?: string | null; size?: 'sm' | 'md' | 'lg' }) {
  const [failed, setFailed] = useState(false)
  if (src && !failed) {
    return (
      <div className={`cover cover-img cover-${size}`}>
        <img src={asset(src)} alt={title} loading="lazy" decoding="async" onError={() => setFailed(true)} />
      </div>
    )
  }
  const [a, b] = coverColors(id)
  return (
    <div className={`cover cover-${size}`} style={{ '--c1': a, '--c2': b } as CSSProperties}>
      <svg className="cover-star" viewBox="0 0 100 100" aria-hidden="true">
        <path
          d="M50 4l10 26 27-10-10 27 26 10-26 10 10 27-27-10-10 26-10-26-27 10 10-27L4 57l26-10-10-27 27 10z"
          fill="none"
          stroke="currentColor"
          strokeWidth="1.5"
        />
      </svg>
      {size !== 'sm' && <span className="cover-title">{title}</span>}
    </div>
  )
}

export function Header({ back, title, children }: { back?: string; title?: string; children?: ReactNode }) {
  return (
    <header className="top">
      {back && (
        <a className="icon-btn" href={back} aria-label="واپس">
          <Icon name="back" />
        </a>
      )}
      <h1>{title}</h1>
      <div className="top-actions">{children}</div>
    </header>
  )
}

export const Spinner = () => <div className="spinner" role="status" aria-label="لوڈ ہو رہا ہے" />

export function ErrorBox({ retry }: { retry?: () => void }) {
  return (
    <div className="error-box">
      <p>لوڈ نہیں ہو سکا۔ انٹرنیٹ کنکشن چیک کریں۔</p>
      {retry && <button className="btn btn-outline" onClick={retry}>دوبارہ کوشش کریں</button>}
    </div>
  )
}

export function Progress({ value, label }: { value: number; label?: string }) {
  return (
    <div className="progress" role="progressbar" aria-label={label} aria-valuenow={Math.round(value * 100)} aria-valuemin={0} aria-valuemax={100}>
      <div style={{ width: `${Math.min(100, Math.max(0, value * 100))}%` }} />
    </div>
  )
}

/** Mini player docked at the bottom; tapping it opens the full player. */
export function PlayerBar() {
  const p = usePlayer()
  const [open, setOpen] = useState(false)

  // the phone's back button closes the full player instead of leaving the page
  useEffect(() => {
    if (!open) return
    history.pushState({ sheet: true }, '')
    const onPop = () => setOpen(false)
    window.addEventListener('popstate', onPop)
    return () => window.removeEventListener('popstate', onPop)
  }, [open])
  const close = () => (history.state?.sheet ? history.back() : setOpen(false))

  if (!p.book) return null
  const c = p.book.chapters[p.index]
  const frac = p.duration ? p.time / p.duration : 0

  return (
    <>
      <div className="mini" role="region" aria-label="آڈیو پلیئر">
        <div className="mini-progress" style={{ width: `${frac * 100}%` }} />
        <button className="mini-info" onClick={() => setOpen(true)} aria-label="پلیئر کھولیں">
          <Cover id={p.book.id} title={p.book.title} src={p.book.cover} size="sm" />
          <span className="mini-text">
            <strong>{chapterLabel(c)}</strong>
            <span>{p.book.title}</span>
          </span>
        </button>
        <button className="mini-play" onClick={p.toggle} aria-label={p.playing ? 'روکیں' : 'چلائیں'}>
          {p.loading && p.playing ? <Spinner /> : <Icon name={p.playing ? 'pause' : 'play'} size={26} />}
        </button>
      </div>
      {open && <FullPlayer onClose={close} />}
    </>
  )
}

function FullPlayer({ onClose }: { onClose: () => void }) {
  const p = usePlayer()
  if (!p.book) return null
  const book = p.book
  const c = book.chapters[p.index]
  return (
    <div className="sheet" role="dialog" aria-modal="true" aria-label="پلیئر">
      <div className="sheet-top">
        <button className="icon-btn" onClick={onClose} aria-label="بند کریں">
          <Icon name="down" size={28} />
        </button>
        <span className="sheet-label">اب سن رہے ہیں</span>
        <a
          className="icon-btn"
          href={href.read(book.id, c.n)}
          onClick={() => setTimeout(onClose)}
          aria-label="متن پڑھیں"
        >
          <Icon name="text" />
        </a>
      </div>

      <div className="sheet-body">
        <Cover id={book.id} title={book.title} src={book.cover} size="lg" />
        <div className="sheet-titles">
          <h2>{chapterLabel(c)}</h2>
          <p>{book.title}</p>
          <p className="chapter-count" dir="ltr">
            {p.index + 1} / {book.chapters.length}
          </p>
        </div>

        <div className="sheet-seek" dir="ltr">
          <input
            type="range"
            min={0}
            max={p.duration || 1}
            step={1}
            value={Math.min(p.time, p.duration || 1)}
            onChange={(e) => p.seek(+e.target.value)}
            aria-label="آگے پیچھے کریں"
            style={{ '--fill': `${p.duration ? (p.time / p.duration) * 100 : 0}%` } as CSSProperties}
          />
          <div className="times">
            <span>{clock(p.time)}</span>
            <span>-{clock(Math.max(0, p.duration - p.time))}</span>
          </div>
        </div>
        {p.error && <p className="player-error">آڈیو نہیں چل سکی۔ انٹرنیٹ کنکشن چیک کریں۔</p>}

        <div className="controls" dir="ltr">
          <button onClick={p.prev} aria-label="پچھلا باب"><Icon name="prev" size={30} /></button>
          <button onClick={() => p.skip(-15)} aria-label="15 سیکنڈ پیچھے" className="skip">
            <Icon name="back15" size={32} />
            <small>15</small>
          </button>
          <button className="play-main" onClick={p.toggle} aria-label={p.playing ? 'روکیں' : 'چلائیں'}>
            {p.loading && p.playing ? <Spinner /> : <Icon name={p.playing ? 'pause' : 'play'} size={36} />}
          </button>
          <button onClick={() => p.skip(30)} aria-label="30 سیکنڈ آگے" className="skip">
            <Icon name="fwd30" size={32} />
            <small>30</small>
          </button>
          <button onClick={p.next} aria-label="اگلا باب"><Icon name="next" size={30} /></button>
        </div>

        <div className="rates" role="group" aria-label="رفتار">
          {RATES.map((r) => (
            <button key={r} className={r === p.rate ? 'on' : ''} onClick={() => p.setRate(r)} dir="ltr">
              {r}x
            </button>
          ))}
        </div>
      </div>
    </div>
  )
}
