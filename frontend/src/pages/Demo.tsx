import { useEffect, useMemo, useState } from 'react'
import { RisPanel, SceneMap } from '../viz'
import { Circuit, Convergence, Histogram } from '../charts'
import { useQaoa } from '../useQaoa'
import { fmt, jpost, pct } from '../api'

type Src = 'exact' | 'qaoa' | 'greedy' | 'shared' | 'repo'
const LABEL: Record<Src, string> = { exact: 'Exact optimum', qaoa: 'QAOA result', greedy: 'Greedy', shared: 'Best single', repo: 'Repo today' }

function Panel({ title, note, span, children }: { title: string; note?: React.ReactNode; span: string; children: React.ReactNode }) {
  return (
    <section className="pnl" style={{ gridColumn: span }}>
      <header><h4>{title}</h4>{note && <span>{note}</span>}</header>
      {children}
    </section>
  )
}

export default function Demo({ name, setName, inst, form, base, results, health, mu, setMu }:
  { name: string; setName: (n: string) => void; inst: any; form: any; base: any; results: any; health: any; mu: number; setMu: (v: number) => void }) {
  const q = useQaoa()
  const [p, setP] = useState(2)
  const [cvar, setCvar] = useState('0.05')
  const [seed, setSeed] = useState(7)
  const [iters, setIters] = useState(100)
  const [src, setSrc] = useState<Src>('exact')
  const [active, setActive] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [verify, setVerify] = useState<any>(null)
  const [model, setModel] = useState('')
  const [say, setSay] = useState<any>(null)
  const [saying, setSaying] = useState(false)

  useEffect(() => { q.reset(); setSay(null) }, [name, mu]) // eslint-disable-line
  useEffect(() => { if (q.state === 'done') { setSrc('qaoa'); setActive(0) } }, [q.state])
  useEffect(() => { setActive(0) }, [src, name])
  useEffect(() => { if (!model && health?.models?.length) setModel(health.models.find((m: string) => m.includes('4b')) ?? health.models[0]) }, [health, model])

  const atDefault = inst && Math.abs(mu - inst.mu_default) < 1e-6
  const liveBest = q.result?.best_valid
  const qaoaSched = liveBest ?? (atDefault ? results?.representative?.best_valid : null)
  const sched = useMemo(() => base && ({ exact: base.enumeration, qaoa: qaoaSched, greedy: base.greedy, shared: base.shared_config, repo: base.repo_single_vector } as any)[src], [base, src, qaoaSched])
  const shown = q.result ?? (q.state === 'running' ? null : atDefault ? results?.representative : null)
  const curve: [number, number][] = q.state === 'running' ? q.evals : shown?.history ?? []

  useEffect(() => {
    if (!playing || !sched) return
    const t = setInterval(() => setActive((a) => (a + 1) % sched.slots.length), 2400)
    return () => clearInterval(t)
  }, [playing, sched])
  useEffect(() => {
    setVerify(null)
    if (!sched || src === 'repo') return
    jpost('/api/verify', { name, schedule: sched }).then(setVerify).catch(() => setVerify(null))
  }, [sched, name, src])

  if (!inst || !sched) return <main className="bench"><p className="muted">Loading the instance…</p></main>

  const slot = sched.slots[Math.min(active, sched.slots.length - 1)]
  const phaseIdx = slot.config === 'all' ? Math.max(0, inst.codebook_users.findIndex((c: number[]) => c.length === inst.K)) : slot.config
  const repo = base?.repo_single_vector
  const saving = repo && src !== 'repo' ? 1 - sched.energy_mJ / repo.energy_mJ : null
  const maxMJ = Math.max(...sched.slots.flatMap((s: any) => s.users.map((u: any) => u.energy_mJ)), 1e-9)
  const methods = [['Exact optimum', base.enumeration], ...(qaoaSched ? [['QAOA', qaoaSched]] : []), ['Greedy', base.greedy], ['Best single', base.shared_config], ['Repo today', base.repo_single_vector]] as [string, any][]
  const mMax = Math.max(...methods.map((m) => m[1].energy_mJ))
  const optCost = base.enumeration.cost
  const running = q.state === 'running'

  const explain = async () => {
    setSaying(true); setSay(null)
    try { setSay(await jpost('/api/explain', { name, schedule: sched, model })) } catch (e: any) { setSay({ text: '', note: `Could not reach the API: ${e.message}` }) }
    setSaying(false)
  }

  return (
    <main className="bench">
      <aside className="side">
        <div className="seg" role="group" aria-label="Instance" style={{ width: '100%' }}>
          {[['tiny', '9 qubits'], ['main', '13 qubits']].map(([k, l]) => <button key={k} className={name === k ? 'on' : ''} style={{ flex: 1 }} onClick={() => setName(k)} aria-pressed={name === k}>{l}</button>)}
        </div>
        <label className="f">Cost of one more slot, μ = {fmt(mu, 2)}
          <input type="range" min={0} max={0.6} step={0.02} value={mu} onChange={(e) => setMu(+e.target.value)} /></label>
        <label className="f">Circuit layers (p)<select value={p} onChange={(e) => setP(+e.target.value)}>{[1, 2, 3].map((v) => <option key={v}>{v}</option>)}</select></label>
        <label className="f">Objective<select value={cvar} onChange={(e) => setCvar(e.target.value)}><option value="0.05">CVaR, best 5% of shots</option><option value="mean">Mean of all shots</option></select></label>
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
          <label className="f">Seed<input type="number" value={seed} onChange={(e) => setSeed(+e.target.value)} /></label>
          <label className="f">Steps<select value={iters} onChange={(e) => setIters(+e.target.value)}>{[50, 100, 200].map((v) => <option key={v}>{v}</option>)}</select></label>
        </div>
        <button className="btn" disabled={running || !form} onClick={() => q.run({ name, reps: p, cvar: cvar === 'mean' ? null : +cvar, seed, maxiter: iters, mu })}>
          {running ? `Running… ${q.evals.length} evaluations` : `Run QAOA on ${form?.n_qubits ?? '…'} qubits`}</button>
        {running && <div className="bar"><span style={{ width: `${Math.min(100, (q.evals.length / Math.max(1, q.target)) * 100)}%` }} /></div>}
        {q.state === 'error' && <p role="alert" className="small copper">The run failed: {q.error}</p>}
        <p className="small muted">{q.state === 'done' ? `Finished in ${fmt(q.result.wall_s, 1)} s on the Aer simulator.` : atDefault && !q.result ? 'Showing a cached run. Press run for a fresh one.' : 'Run the circuit to see its schedule.'}</p>
        <div className="rule small muted" style={{ display: 'grid', gap: 6 }}>
          <span><span className={`led ${health?.lmstudio ? '' : 'off'}`} style={{ display: 'inline-block', marginRight: 8 }} />LM Studio {health?.lmstudio ? 'connected' : 'not found'}</span>
          <span>localhost:1234/v1</span>
        </div>
      </aside>

      <div className="stage">
        <Panel title="Allocation" span="span 7" note={<>{inst.K} users, {inst.R} patterns</>}>
          <div className="tabs" role="tablist">{(Object.keys(LABEL) as Src[]).filter((k) => k !== 'qaoa' || qaoaSched).map((k) => <button key={k} role="tab" aria-selected={src === k} className={src === k ? 'on' : ''} onClick={() => { setSrc(k); setPlaying(false) }}>{LABEL[k]}</button>)}</div>
          <div className="duo">
            <div style={{ display: 'grid', gap: 12, alignContent: 'start' }}>
              <RisPanel phases={inst.phases[phaseIdx]} width={290} gap={2} radius={1.5} />
              <div className="small muted">Slot {Math.min(active, sched.slots.length - 1) + 1} of {sched.slots.length}, pattern {slot.config === 'all' ? 'for everyone' : slot.config}</div>
            </div>
            <SceneMap inst={inst} served={slot.users.map((u: any) => u.user)} dropped={sched.dropped} width={290} />
          </div>
          <div className="slots">
            {sched.slots.map((s: any, i: number) => (
              <button key={i} className={i === active ? 'slot on' : 'slot'} onClick={() => { setActive(i); setPlaying(false) }} aria-pressed={i === active}>
                <b>Slot {i + 1}</b><span className="muted"> pattern {s.config === 'all' ? 'all' : s.config} · {fmt(s.energy_mJ)} mJ</span>
                {s.users.map((u: any) => (
                  <div key={u.user} className="ubar"><span>U{u.user + 1}</span><i><em style={{ width: `${Math.max(4, (u.energy_mJ / maxMJ) * 100)}%` }} /></i><span className="muted">{fmt(u.power_dBm, 1)} dBm</span></div>
                ))}
              </button>
            ))}
            <button className="btn quiet" style={{ alignSelf: 'start' }} disabled={sched.slots.length < 2} onClick={() => setPlaying((v) => !v)}>{playing ? 'Pause' : 'Play frame'}</button>
          </div>
        </Panel>

        <Panel title="Result" span="span 5" note={LABEL[src]}>
          <div className="figures" style={{ gap: '10px 28px' }}>
            <div className="fig"><b>{fmt(sched.energy_mJ)}</b><span>mJ per frame</span></div>
            <div className="fig"><b>{sched.n_slots}</b><span>slots ({sched.n_slots} ms airtime)</span></div>
            <div className="fig"><b>{sched.dropped.length}</b><span>dropped</span></div>
            {saving != null && <div className="fig"><b className="copper">{saving >= 0 ? '−' : '+'}{pct(Math.abs(saving))}</b><span>vs repo today</span></div>}
          </div>
          <div className="small muted" style={{ marginTop: 6, lineHeight: 1.45 }}>
            <b className={mu <= 0.14 ? 'copper' : 'muted'}>μ = {fmt(mu, 2)} ({fmt(mu * 31.6, 1)} mJ):</b> {mu <= 0.14 ? '≤ 4.0 mJ threshold (Multi-slot schedule wins)' : '> 4.0 mJ threshold (Single shared pattern optimal)'}
          </div>
          {sched.dropped.length > 0 && <p className="small"><b className="copper">Dropped:</b> user{sched.dropped.length > 1 ? 's' : ''} {sched.dropped.map((d: number) => d + 1).join(', ')}; no pattern reaches {sched.dropped.length > 1 ? 'them' : 'them'} under the cap.</p>}
          <div className="rule">
            <h4 style={{ fontSize: '.82rem', marginBottom: 8 }}>Independent SNR check</h4>
            {src === 'repo' ? <p className="small muted">The repo baseline uses a pattern outside the codebook, so it is not rechecked here.</p>
              : verify ? <>
                <p className="small">{verify.all_ok ? <b className="copper">Every served user meets its target.</b> : <b>A user misses its target.</b>}</p>
                <table className="tight"><thead><tr><th>User</th><th className="n">Needs</th><th className="n">Gets</th><th className="n">Power</th></tr></thead>
                  <tbody>{verify.users.map((u: any) => <tr key={u.user}><td>U{u.user + 1}</td><td className="n">{fmt(u.required_snr_dB, 1)} dB</td><td className="n">{fmt(u.achieved_snr_dB, 1)} dB</td><td className="n">{fmt(u.power_dBm, 1)} dBm</td></tr>)}</tbody></table>
              </> : <p className="small muted">Checking…</p>}
          </div>
        </Panel>

        <Panel title="Training" span="span 6" note={curve.length ? `${curve.length} evaluations` : undefined}>
          <Convergence pts={curve} w={520} h={210} />
          <p className="small muted">Cost of the sampled bit patterns at each circuit evaluation, {shown?.shots ?? 1024} shots each. The dot marks the best point.</p>
        </Panel>

        <Panel title="Samples" span="span 6" note={shown ? <><span style={{ color: '#CC8B65' }}>■</span> optimal &nbsp;■ valid &nbsp;▢ breaks a rule</> : undefined}>
          {shown?.top ? <>
            <Histogram top={shown.top} w={520} h={170} />
            <div className="figures" style={{ gap: '8px 26px' }}>
              <div className="fig"><b>{pct(shown.p_valid, 1)}</b><span>valid shots</span></div>
              <div className="fig"><b>{shown.best_valid ? pct(shown.best_valid.gap, 1) : '–'}</b><span>gap to optimum</span></div>
              <div className="fig"><b>{(shown.shot_budget / 1000).toFixed(0)}k</b><span>shots used</span></div>
            </div>
          </> : <p className="small muted" style={{ minHeight: 160 }}>{running ? 'The histogram appears when the run finishes.' : 'No samples yet. Press run.'}</p>}
        </Panel>

        <Panel title="Circuit" span="span 6" note={form ? `${form.n_qubits} qubits, p = ${shown?.reps ?? p}` : undefined}>
          <div style={{ overflowX: 'auto' }}><Circuit n={form?.n_qubits ?? 13} reps={shown?.reps ?? p} /></div>
          {form?.circuit && <table className="tight"><thead><tr><th>Layers</th><th className="n">Depth</th><th className="n">Two-qubit gates</th></tr></thead>
            <tbody>{form.circuit.layers.map((l: any) => <tr key={l.p} className={l.p === (shown?.reps ?? p) ? 'hot' : ''}><td>p = {l.p}</td><td className="n">{l.depth}</td><td className="n">{l.two_qubit}</td></tr>)}</tbody></table>}
        </Panel>

        <Panel title="Methods" span="span 6" note="energy per frame">
          <div style={{ display: 'grid', gap: 10 }}>
            {methods.map(([k, v]) => {
              const hit = Math.abs(v.cost - optCost) < 1e-9
              return (
                <div key={k} className="mrow"><span>{k}</span>
                  <i><em style={{ width: `${Math.max(3, (v.energy_mJ / mMax) * 100)}%`, background: hit ? '#CC8B65' : 'rgba(227,220,210,.45)' }} /></i>
                  <span className={hit ? 'copper' : 'muted'}>{fmt(v.energy_mJ)} mJ</span></div>
              )
            })}
          </div>
          <p className="small muted">Copper rows reach the exact optimum of the total cost, energy plus slots plus drops.</p>
        </Panel>

        <Panel title="In words" span="span 12" note={health?.lmstudio ? 'local model via LM Studio' : 'template text'}>
          <div className="controls">
            <button className="btn" onClick={explain} disabled={saying}>{saying ? 'Writing…' : 'Explain this schedule'}</button>
            {health?.models?.length > 0 && <label className="f" style={{ minWidth: 190 }}>Model<select value={model} onChange={(e) => setModel(e.target.value)}>{health.models.map((m: string) => <option key={m}>{m}</option>)}</select></label>}
            {saying && <span className="small muted dots" aria-live="polite">{model || 'The model'} is writing, local models take 15 to 40 seconds</span>}
          </div>
          {say && <div className="say"><p>{say.text}</p><span className="small muted">{say.source === 'lmstudio' ? `Written by ${say.model} through LM Studio.` : 'Template text.'} {say.note ?? ''}</span></div>}
        </Panel>
      </div>
    </main>
  )
}
