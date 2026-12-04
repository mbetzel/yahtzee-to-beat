import { useEffect, useState } from 'react'
import { getHealth, type Health } from './api'

export default function App() {
  const [health, setHealth] = useState<Health | null>(null)
  const [err, setErr] = useState<string | null>(null)

  useEffect(() => {
    getHealth().then(setHealth, (e: Error) => setErr(e.message))
  }, [])

  return (
    <main>
      <h1>Yahtzee to Beat</h1>
      <p>No game implemented yet.</p>
      <footer>
        {health ? `Rules v${health.rules} · bots: ${health.bots.join(', ')}` : err ?? 'connecting…'}
      </footer>
    </main>
  )
}
