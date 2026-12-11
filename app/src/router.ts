import { useEffect, useState } from 'react'

// Hash routes work on any static host and offline:
//   #/                     home
//   #/book/<id>            chapter list
//   #/book/<id>/<NNN>      read a chapter
export type Route =
  | { page: 'home' }
  | { page: 'book'; book: string }
  | { page: 'read'; book: string; n: string }

export function parse(hash: string): Route {
  const parts = hash.replace(/^#\/?/, '').split('/').filter(Boolean).map(decodeURIComponent)
  if (parts[0] === 'book' && parts[1]) {
    return parts[2] ? { page: 'read', book: parts[1], n: parts[2] } : { page: 'book', book: parts[1] }
  }
  return { page: 'home' }
}

export const href = {
  home: () => '#/',
  book: (id: string) => `#/book/${id}`,
  read: (id: string, n: string) => `#/book/${id}/${n}`,
}

export function useRoute() {
  const [route, setRoute] = useState(() => parse(location.hash))
  useEffect(() => {
    const on = () => {
      setRoute(parse(location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', on)
    return () => window.removeEventListener('hashchange', on)
  }, [])
  return route
}
