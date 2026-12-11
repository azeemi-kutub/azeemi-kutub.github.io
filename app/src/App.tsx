import { PlayerProvider, usePlayer } from './player'
import { useRoute } from './router'
import { PlayerBar } from './ui'
import Home from './pages/Home'
import BookPage from './pages/Book'
import Reader from './pages/Reader'

function Pages() {
  const route = useRoute()
  const { book } = usePlayer()
  return (
    <div className={book ? 'app with-player' : 'app'}>
      {route.page === 'home' && <Home />}
      {route.page === 'book' && <BookPage id={route.book} key={route.book} />}
      {route.page === 'read' && <Reader id={route.book} n={route.n} key={`${route.book}/${route.n}`} />}
      <PlayerBar />
    </div>
  )
}

export default function App() {
  return (
    <PlayerProvider>
      <Pages />
    </PlayerProvider>
  )
}
