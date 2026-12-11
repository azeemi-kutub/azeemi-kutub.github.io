// Everything the app remembers lives on the phone (localStorage); there are no accounts.
type Last = { book: string; n: string; at: number }

const read = <T,>(key: string, fallback: T): T => {
  try {
    const v = localStorage.getItem(key)
    return v == null ? fallback : (JSON.parse(v) as T)
  } catch {
    return fallback
  }
}
const write = (key: string, value: unknown) => {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* storage full or blocked: progress just isn't saved */
  }
}

export const getPosition = (book: string, n: string) => read<number>(`pos:${book}:${n}`, 0)
export const setPosition = (book: string, n: string, secs: number) => write(`pos:${book}:${n}`, Math.floor(secs))

/** Last chapter opened or played, overall and per book. */
export const getLast = () => read<Last | null>('last', null)
export const getBookLast = (book: string) => read<string | null>(`last:${book}`, null)
export function setLast(book: string, n: string) {
  write('last', { book, n, at: Date.now() })
  write(`last:${book}`, n)
}

export const getFinished = (book: string) => new Set(read<string[]>(`done:${book}`, []))
export function markFinished(book: string, n: string) {
  const s = getFinished(book)
  s.add(n)
  write(`done:${book}`, [...s])
}

export const getRate = () => read<number>('rate', 1)
export const setRate = (r: number) => write('rate', r)
export const getFontScale = () => read<number>('fontScale', 1)
export const setFontScale = (s: number) => write('fontScale', s)
