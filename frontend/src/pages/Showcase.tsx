import { useEffect } from 'react'
import { ScrollTrigger } from '../scroll'
import Setup from '../sections/Setup'
import Formulation from '../sections/Formulation'
import Compare from '../sections/Compare'
import Limits from '../sections/Limits'
import { fmt } from '../api'

export default function Showcase({ inst, form, results }: { inst: any; form: any; results: any }) {
  useEffect(() => { const t = setTimeout(() => ScrollTrigger.refresh(), 400); return () => clearTimeout(t) }, [inst, form, results])
  const opt = results?.baselines?.enumeration, repo = results?.baselines?.repo_single_vector
  return (
    <>
      <section className="band" style={{ paddingBottom: 'clamp(40px, 6vw, 80px)' }}>
        <div className="split">
          <aside style={{ position: 'static' }}>
            <h1 style={{ fontSize: 'clamp(2.6rem, 5.4vw, 4.6rem)' }}>The evidence</h1>
          </aside>
          <div style={{ display: 'grid', gap: 22, alignContent: 'end' }}>
            <p style={{ fontSize: '1.2rem', maxWidth: '52ch' }}>
              How the problem becomes qubits, why the cost function can be trusted, and how the circuit compares with exact solvers and the repo's current behaviour. Everything below is cached from a reproducible run on a simulator.
            </p>
            {opt && repo && (
              <div className="figures">
                <div className="fig"><b>{fmt(opt.energy_mJ)} mJ</b><span>scheduled frame</span></div>
                <div className="fig"><b>{fmt(repo.energy_mJ)} mJ</b><span>one pattern for all</span></div>
                <div className="fig"><b>{form?.n_qubits ?? '–'}</b><span>qubits</span></div>
              </div>
            )}
            <div><a className="btn" href="#/demo">Try it in the demo</a></div>
          </div>
        </div>
      </section>
      <Setup inst={inst} />
      <Formulation form={form} inst={inst} />
      <Compare results={results} inst={inst} />
      <Limits />
    </>
  )
}
