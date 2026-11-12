import { useEffect, useState } from 'react'
import { ScrollTrigger, startScroll, stopScroll } from './scroll'
import { useJson } from './api'
import Landing from './pages/Landing'
import Showcase from './pages/Showcase'
import Demo from './pages/Demo'

function useRoute(): string {
  const get = () => location.hash.replace(/^#/, '') || '/'
  const [r, setR] = useState(get)
  useEffect(() => {
    const f = () => setR(get())
    window.addEventListener('hashchange', f)
    return () => window.removeEventListener('hashchange', f)
  }, [])
  return r
}

export default function App() {
  const route = useRoute()
  const [name, setName] = useState('main')
  const [mu, setMu] = useState<number | null>(null)
  const [hide, setHide] = useState(false)

  const health = useJson('/api/health')
  const inst = useJson(`/api/instance/${name}`)
  const results = useJson(`/api/results/${name}`)
  const muQ = mu ?? inst.data?.mu_default
  const form = useJson(muQ != null ? `/api/formulation/${name}?mu=${muQ.toFixed(4)}` : null, 180)
  const base = useJson(muQ != null ? `/api/baselines/${name}?mu=${muQ.toFixed(4)}` : null, 180)

  useEffect(() => { setMu(null) }, [name])

  const page = route.startsWith('/demo') ? 'demo' : route.startsWith('/showcase') ? 'showcase' : 'home'

  // Smooth scroll for the two story pages; the Demo is a tool and scrolls natively.
  // Keyed on the page (not the raw hash) so a stray hash change never resets scroll or kills triggers.
  useEffect(() => {
    window.scrollTo(0, 0)
    if (page === 'demo') stopScroll()
    else startScroll()
    const t = setTimeout(() => ScrollTrigger.refresh(), 300)
    return () => clearTimeout(t)
  }, [page])

  useEffect(() => {
    let last = window.scrollY
    const onScroll = () => {
      const y = window.scrollY
      if (y > 140 && y > last + 2) setHide(true)
      else if (y < last - 2 || y <= 140) setHide(false)
      last = y
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [])

  const apiDown = health.error && !health.data
  return (
    <>
      <header className={`top ${hide ? 'hide' : ''}`}>
        <a className="mark" href="#/">Q<i>-</i>RIS</a>
        <nav className="navbox navlinks" aria-label="Pages">
          <a href="#/" className={page === 'home' ? 'on' : ''}>Overview</a>
          <a href="#/showcase" className={page === 'showcase' ? 'on' : ''}>Showcase</a>
          <a href="#/demo" className={page === 'demo' ? 'on' : ''}>Demo</a>
        </nav>
        <span className="status" title={health.data?.lmstudio ? 'LM Studio found on port 1234' : 'LM Studio not found'}>
          <span className={`led ${apiDown ? 'off' : ''}`} />{apiDown ? 'API offline' : 'API ready'}
        </span>
      </header>
      {apiDown && (
        <div className="band" style={{ paddingTop: 140 }}>
          <p role="alert">The API is not reachable. Start it with <span className="mono">.\run.ps1</span> and reload.</p>
        </div>
      )}
      {page === 'home' && <Landing inst={inst.data} results={results.data} form={form.data} />}
      {page === 'showcase' && (
        <>
          <div className="seg" role="group" aria-label="Instance" style={{ position: 'fixed', zIndex: 39, bottom: 18, right: 18 }}>
            <button className={name === 'tiny' ? 'on' : ''} onClick={() => setName('tiny')} aria-pressed={name === 'tiny'}>9 qubits</button>
            <button className={name === 'main' ? 'on' : ''} onClick={() => setName('main')} aria-pressed={name === 'main'}>13 qubits</button>
          </div>
          <Showcase inst={inst.data} form={form.data} results={results.data} />
        </>
      )}
      {page === 'demo' && (
        <Demo name={name} setName={setName} inst={inst.data} form={form.data} base={base.data} results={results.data}
          health={health.data} mu={muQ ?? 0.1} setMu={setMu} />
      )}
      <footer className="footer">
        Built on the RIS channel model from the fyp repo, Qiskit 2.6 with qiskit-optimization, and the Aer simulator.
        Reproduce everything with <span className="mono">python -m qris.evaluate</span>.
      </footer>
    </>
  )
}
