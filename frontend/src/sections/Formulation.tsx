import { Section } from '../viz'
import { fmt } from '../api'

function QMap({ Q, names }: { Q: number[][]; names: string[] }) {
  const n = names.length
  const cell = 30, off = 70
  const mx = Math.max(...Q.flat().map(Math.abs)) || 1
  return (
    <svg viewBox={`0 0 ${off + n * cell} ${off + n * cell}`} role="img" aria-label="QUBO coefficient matrix">
      {names.map((nm, i) => (
        <g key={nm}>
          <text x={off - 6} y={off + i * cell + cell / 2 + 4} textAnchor="end" className="m" style={{ fontSize: 9.5 }}>{nm}</text>
          <text transform={`translate(${off + i * cell + cell / 2 + 3} ${off - 6}) rotate(-90)`} className="m" style={{ fontSize: 9.5 }}>{nm}</text>
        </g>
      ))}
      {Q.map((row, i) => row.map((v, j) => (
        <rect key={`${i}-${j}`} x={off + j * cell + 1} y={off + i * cell + 1} width={cell - 2} height={cell - 2} rx={2}
          fill={v === 0 ? 'rgba(227,220,210,0.05)' : v > 0 ? '#CC8B65' : '#E3DCD2'} opacity={v === 0 ? 1 : 0.18 + 0.82 * Math.min(1, Math.abs(v) / mx)}>
          <title>{`${names[i]} × ${names[j]}: ${v.toFixed(3)}`}</title>
        </rect>
      )))}
    </svg>
  )
}

export default function Formulation({ form, inst }: { form: any; inst: any }) {
  if (!form || !inst) return <Section id="formulation" title="Turning it into qubits" lede="Loading the formulation…"><div /></Section>
  const names: string[] = form.variables.map((v: any) => v.name)
  const has = (k: number, r: number | string) => form.variables.some((v: any) => (r === 'd' ? v.kind === 'drop' && v.user === k : v.kind === 'q' && v.user === k && v.config === r))
  return (
    <Section id="formulation" title="Turning it into qubits"
      lede="Every decision is a yes/no variable, so the whole problem becomes one cost function over bits. That is exactly what QAOA consumes.">
      <div className="block">
        <h3>The variables</h3>
        <div style={{ display: 'grid', gap: 10 }}>
          {inst.users.map((_: any, k: number) => (
            <div key={k} style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
              <span className="small muted" style={{ width: 62 }}>User {k + 1}</span>
              {Array.from({ length: inst.R }, (_, r) => has(k, r)
                ? <span key={r} className="tag mono">served by {r}</span>
                : <span key={r} className="tag mono" style={{ opacity: 0.4, borderStyle: 'dashed' }} title="pruned: over the power cap">{r} pruned</span>)}
              <span className="tag mono hot">dropped</span>
            </div>
          ))}
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <span className="small muted" style={{ width: 62 }}>Patterns</span>
            {form.variables.filter((v: any) => v.kind === 'u').map((v: any) => <span key={v.name} className="tag mono">{v.config} gets a slot</span>)}
          </div>
        </div>
        <div className="figures" style={{ marginTop: 8 }}>
          <div className="fig"><b>{form.n_qubits}</b><span>qubits ({form.n_unpruned} before pruning)</span></div>
          <div className="fig"><b>{form.n_valid}</b><span>valid schedules of {form.n_states.toLocaleString()}</span></div>
          <div className="fig"><b>{fmt(form.A, 2)}</b><span>penalty weight A = B</span></div>
        </div>
      </div>

      <div className="block">
        <h3>The cost function</h3>
        <div className="eq">{`minimise     Σ c[k,r] · q[k,r]            `}<i>energy of served users</i>{`
           + O · Σ q[k,dropped]           `}<i>dropped users</i>{`            O = ${fmt(form.O, 2)}
           + μ · Σ u[r]                   `}<i>slots in use</i>{`             μ = ${fmt(form.mu, 2)}
           + B · Σ q[k,r] · (1 − u[r])    `}<i>serving without a slot</i>{`   B = ${fmt(form.B, 2)}
subject to   Σ q[k,·] = 1 for every user  `}<i>exactly one choice</i>{`       A = ${fmt(form.A, 2)}`}</div>
        <p className="small muted">c is power as a fraction of the cap, so costs stay between 0 and 1. A user is only ever served by a pattern that has a slot, and that rule lives in the cost function rather than as a constraint, which avoids extra helper qubits.</p>
      </div>

      <div className="block">
        <h3>Proof the penalties are strong enough</h3>
        <p>
          {form.all_minima_valid
            ? <>Brute force over all {form.n_states.toLocaleString()} bit patterns shows <b className="copper">every minimum of the penalised cost is a valid schedule</b>. The weights are the smallest on a grid that pass this test, because oversized penalties flatten the landscape QAOA has to climb.</>
            : <b>Warning: some minima are invalid at these weights.</b>}
        </p>
      </div>

      <div className="block">
        <h3>The coefficient matrix</h3>
        <div className="panel"><QMap Q={form.Q} names={names} /></div>
        <p className="small muted">Diagonal: single-bit costs. Off-diagonal: pairs of bits that interact, each one a two-qubit gate in the circuit. Copper is positive, bone negative.</p>
      </div>
    </Section>
  )
}
