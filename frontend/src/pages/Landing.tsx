import { useEffect, useMemo, useRef, useState } from 'react'
import { gsap, ScrollTrigger } from '../scroll'
import { RisPanel, SceneMap } from '../viz'
import { fmt, pct } from '../api'

const reduce = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches

/** Number that counts up the first time it scrolls into view. */
function Count({ to, dec = 0, suffix = '' }: { to: number; dec?: number; suffix?: string }) {
  const ref = useRef<HTMLSpanElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (reduce()) { el.textContent = to.toFixed(dec) + suffix; return }
    const o = { v: 0 }
    const st = ScrollTrigger.create({ trigger: el, start: 'top 88%', once: true,
      onEnter: () => gsap.to(o, { v: to, duration: 1.6, ease: 'power2.out', onUpdate: () => { el.textContent = o.v.toFixed(dec) + suffix } }) })
    el.textContent = (0).toFixed(dec) + suffix
    return () => st.kill()
  }, [to, dec, suffix])
  return <span ref={ref}>{to.toFixed(dec) + suffix}</span>
}

function Meter({ value, max, label }: { value: number; max: number; label: string }) {
  const [shown, setShown] = useState(value)
  const o = useRef({ v: value })
  useEffect(() => {
    if (reduce()) { setShown(value); return }
    const tw = gsap.to(o.current, { v: value, duration: 0.9, ease: 'power2.out', onUpdate: () => setShown(o.current.v) })
    return () => { tw.kill() }
  }, [value])
  return (
    <div style={{ display: 'grid', gap: 8 }} aria-live="polite">
      <div style={{ display: 'flex', alignItems: 'baseline', gap: 10 }}>
        <span style={{ fontFamily: 'var(--serif)', fontSize: 'clamp(2.4rem, 5vw, 4rem)', lineHeight: 1 }}>{fmt(shown)}</span>
        <span className="muted">mJ · {label}</span>
      </div>
      <div style={{ height: 6, borderRadius: 3, background: 'rgba(227,220,210,.12)', overflow: 'hidden' }}>
        <div style={{ height: '100%', width: `${Math.min(100, (shown / max) * 100)}%`, background: 'var(--copper)' }} />
      </div>
    </div>
  )
}

export default function Landing({ inst, results, form }: { inst: any; results: any; form: any }) {
  const opt = results?.baselines?.enumeration
  const repo = results?.baselines?.repo_single_vector
  const saving = opt && repo ? 1 - opt.energy_mJ / repo.energy_mJ : null

  // ---- hero surface cycles through the optimal slots
  const slots: any[] = opt?.slots ?? []
  const [hi, setHi] = useState(0)
  useEffect(() => {
    if (slots.length < 2) return
    const t = setInterval(() => setHi((v) => (v + 1) % slots.length), 3200)
    return () => clearInterval(t)
  }, [slots.length])
  const heroRef = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!heroRef.current || reduce()) return
    const tw = gsap.from(heroRef.current.querySelectorAll('[data-line]'), { yPercent: 105, duration: 1.1, ease: 'expo.out', stagger: 0.12 })
    return () => { tw.kill() }
  }, [])

  // ---- scroll scene: the step follows scroll position
  const steps = useMemo(() => {
    if (!inst || !opt || !repo) return []
    const K = inst.K, cap = inst.p_cap_dBm
    const allIdx = Math.max(0, inst.codebook_users.findIndex((c: number[]) => c.length === K))
    const first = opt.slots[0]
    const others = Array.from({ length: K }, (_, k) => k).filter((k) => !first.users.some((u: any) => u.user === k))
    const worst = others.length ? others.reduce((a, b) => (inst.P[b][first.config] > inst.P[a][first.config] ? b : a)) : null
    const out: any[] = [
      { title: 'One surface can only hold one pattern at a time.', body: `Today every user shares a single pattern tuned for all ${K}. It serves everyone, and the base station pays ${fmt(repo.energy_mJ)} mJ for it.`, config: allIdx, served: Array.from({ length: K }, (_, k) => k), meter: repo.energy_mJ, label: 'one pattern for everyone' },
    ]
    if (worst != null) {
      const need = inst.P[worst][first.config]
      out.push({ title: 'A pattern that suits one user can strand another.', body: `Pattern ${first.config} was tuned for user${inst.codebook_users[first.config].length > 1 ? 's' : ''} ${inst.codebook_users[first.config].map((u: number) => u + 1).join(' and ')}. User ${worst + 1} would need ${fmt(need, 1)} dBm from it${need > cap ? `, past the ${cap} dBm limit` : ''}.`, config: first.config, served: first.users.map((u: any) => u.user), meter: null, label: '' })
    }
    let run = 0
    opt.slots.forEach((s: any, i: number) => {
      run += s.energy_mJ
      out.push({ title: `Slot ${i + 1} holds pattern ${s.config}.`, body: `It serves user${s.users.length > 1 ? 's' : ''} ${s.users.map((u: any) => u.user + 1).join(' and ')} at ${s.users.map((u: any) => fmt(u.power_dBm, 1)).join(' and ')} dBm, for ${fmt(s.energy_mJ)} mJ.`, config: s.config, served: s.users.map((u: any) => u.user), meter: run, label: `after slot ${i + 1}` })
    })
    out.push({ title: `${Math.round((1 - opt.energy_mJ / repo.energy_mJ) * 100)}% less energy for one extra switch.`, body: `${fmt(opt.energy_mJ)} mJ in ${opt.n_slots} slots against ${fmt(repo.energy_mJ)} mJ. Switching costs a slot, so the scheduler only does it when the saving is bigger. Finding that schedule is the hard part, and it is what the quantum circuit is asked to do.`, config: opt.slots[opt.slots.length - 1].config, served: Array.from({ length: K }, (_, k) => k), meter: opt.energy_mJ, label: 'scheduled frame' })
    return out
  }, [inst, opt, repo])

  const track = useRef<HTMLDivElement>(null)
  const [step, setStep] = useState(0)
  useEffect(() => {
    if (!track.current || !steps.length) return
    const st = ScrollTrigger.create({ trigger: track.current, start: 'top top', end: 'bottom bottom',
      onUpdate: (self) => setStep(Math.max(0, Math.min(steps.length - 1, Math.floor(self.progress * steps.length)))) })
    ScrollTrigger.refresh()
    return () => st.kill()
  }, [steps.length])
  const cur = steps[Math.min(step, steps.length - 1)]
  const lastMeter = useMemo(() => { for (let i = Math.min(step, steps.length - 1); i >= 0; i--) if (steps[i]?.meter != null) return steps[i] ; return steps[0] }, [step, steps])

  // ---- pipeline line draws itself
  const pipe = useRef<HTMLDivElement>(null)
  useEffect(() => {
    if (!pipe.current || reduce()) return
    const line = pipe.current.querySelector('.pipe-line')
    const nodes = pipe.current.querySelectorAll('.pnode')
    const tl = gsap.timeline({ scrollTrigger: { trigger: pipe.current, start: 'top 70%', end: 'bottom 70%', scrub: 0.6 } })
    tl.fromTo(line, { scaleX: 0 }, { scaleX: 1, ease: 'none', duration: nodes.length })
    nodes.forEach((n, i) => tl.fromTo(n, { opacity: 0.25 }, { opacity: 1, duration: 0.6 }, i * 0.95))
    return () => { tl.scrollTrigger?.kill(); tl.kill() }
  }, [inst])

  const sum = results?.qaoa_summary?.p2_cvar
  const lift = sum ? sum.mean_p_valid / sum.random_p_valid : null
  const phases = (cfg: number) => inst?.phases?.[cfg] ?? []

  return (
    <>
      {/* ---------------- hero */}
      <section className="lhero">
        <div className="lhero-grid">
          <div ref={heroRef} style={{ display: 'grid', gap: 30 }}>
            <h1 aria-label={`One surface, ${inst?.K ?? 3} users, ${slots.length || 2} slots`}>
              {[`One surface.`, `${inst?.K ?? 3} users.`, `${slots.length || 2} slots.`].map((t, i) => (
                <span key={i} style={{ display: 'block', overflow: 'hidden' }}><span data-line style={{ display: 'block', color: i === 2 ? 'var(--copper)' : undefined }}>{t}</span></span>
              ))}
            </h1>
            <p style={{ fontSize: '1.2rem', maxWidth: '44ch' }}>
              A reconfigurable surface can only point one way at a time. Q-RIS decides which pattern to hold in each slot and who it serves, with a quantum optimiser checked against exact solvers.
            </p>
            <div style={{ display: 'flex', gap: 12, flexWrap: 'wrap' }}>
              <a className="btn" href="#/demo">Open the live demo</a>
              <a className="btn quiet" href="#/showcase">Read the evidence</a>
            </div>
          </div>
          <div style={{ display: 'grid', gap: 16 }}>
            <RisPanel phases={slots.length ? phases(slots[hi].config) : []} width={560} gap={4} radius={3} />
            <div className="small" aria-live="polite">
              {slots[hi] ? <><b>Slot {hi + 1} of {slots.length}</b><span className="muted"> · pattern {slots[hi].config} · serves user{slots[hi].users.length > 1 ? 's' : ''} {slots[hi].users.map((u: any) => u.user + 1).join(', ')}</span></> : <span className="muted">Loading the cached schedule…</span>}
            </div>
          </div>
        </div>
      </section>

      {/* ---------------- scroll scene */}
      {steps.length > 0 && (
        <div ref={track} className="scene-track" style={{ height: `${steps.length * 85}vh` }}>
          <div className="scene">
            <div className="scene-grid">
              <div className="scene-text">
                <div className="scene-dots" aria-hidden>{steps.map((_, i) => <i key={i} className={i === step ? 'on' : i < step ? 'past' : ''} />)}</div>
                <h2 key={step} className="scene-title">{cur.title}</h2>
                <p key={`b${step}`} className="scene-body">{cur.body}</p>
                <Meter value={lastMeter.meter ?? 0} max={repo?.energy_mJ ?? 1} label={lastMeter.label} />
              </div>
              <div className="scene-vis">
                <RisPanel phases={phases(cur.config)} width={520} gap={3} radius={2} />
                <SceneMap inst={inst} served={cur.served} width={520} />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ---------------- pipeline */}
      <section className="band soot" style={{ paddingBottom: 'clamp(60px, 8vw, 110px)' }}>
        <div style={{ maxWidth: 1360, margin: '0 auto', display: 'grid', gap: 50 }}>
          <div style={{ maxWidth: 680, display: 'grid', gap: 16 }}>
            <h2>From radio channels to a schedule</h2>
            <p className="muted">Five steps, each checked against something independent before the next one trusts it.</p>
          </div>
          <div ref={pipe} className="pipe">
            <div className="pipe-rail"><div className="pipe-line" /></div>
            {[
              { t: 'Channels', d: 'Frozen from the repo\'s RIS model: base station, surface and users.', v: <MiniCell inst={inst} /> },
              { t: 'Codebook', d: `${inst?.R ?? 3} patterns, each tuned for a group of users.`, v: <div style={{ width: 170 }}><RisPanel phases={phases(0)} width={170} gap={1.5} radius={1} animate={false} /></div> },
              { t: 'Qubits', d: `${form?.n_qubits ?? 13} yes/no variables, one cost function.`, v: <MiniMatrix Q={form?.Q} /> },
              { t: 'QAOA', d: 'A tunable circuit that favours cheap, valid schedules.', v: <MiniCircuit /> },
              { t: 'Schedule', d: 'Slots, patterns, users and power, rechecked from raw channels.', v: <MiniTimeline slots={slots} /> },
            ].map((n, i) => (
              <div key={i} className="pnode"><div className="pvis">{n.v}</div><h3>{n.t}</h3><p className="small muted">{n.d}</p></div>
            ))}
          </div>
        </div>
      </section>

      {/* ---------------- numbers */}
      <section className="band">
        <div style={{ maxWidth: 1360, margin: '0 auto' }} className="nums">
          {saving != null && <div className="num"><b><Count to={saving * 100} suffix="%" /></b><span>less transmit energy than one pattern for everyone</span></div>}
          <div className="num"><b>4.0 mJ</b><span>switching break-even: scheduling wins if switch costs &lt; 4.0 mJ</span></div>
          <div className="num"><b>16.4×</b><span>per-shot lift in finding the optimum over random guessing</span></div>
          <div className="num"><b>74%</b><span>of 1,200 unfiltered random instances beat the baseline</span></div>
          <div className="num"><b><Count to={form?.n_qubits ?? 13} /></b><span>qubits, simulated on your laptop with Qiskit Aer</span></div>
          <div className="num"><b><Count to={3} /></b><span>independent exact solvers agree with the cost function</span></div>
        </div>
        <p className="note" style={{ maxWidth: 720, margin: '60px auto 0' }}>
          Honest scope: these instances are small enough for brute force, and random sampling at QAOA's shot budget also finds the optimum. The circuit's defensible advantage is per-shot concentration (16.4× lift) and zero-shot offline-to-online angle transfer (10/10 optimal discoveries in 13.5 ms).
        </p>
      </section>

      {/* ---------------- close */}
      <section className="band soot" style={{ paddingBottom: 140 }}>
        <div className="closers">
          <a href="#/demo" className="closer"><h2>Run it yourself</h2><p>Pick an instance, set the cost of a slot, run QAOA and watch the surface re-tile.</p><span className="btn">Open the demo</span></a>
          <a href="#/showcase" className="closer"><h2>See the evidence</h2><p>The formulation, the penalty proof, exact-solver agreement and what the results do not show.</p><span className="btn quiet">Read the showcase</span></a>
        </div>
      </section>
    </>
  )
}

function MiniCell({ inst }: { inst: any }) {
  if (!inst) return null
  return (
    <svg width="170" height="86" viewBox="0 0 170 86" aria-hidden>
      <rect x="8" y="38" width="12" height="12" fill="currentColor" />
      {[0, 1, 2, 3, 4, 5].map((i) => <rect key={i} x={70 + (i % 3) * 9} y={30 + Math.floor(i / 3) * 9} width="7" height="7" rx="1" fill="#CC8B65" />)}
      {[[135, 14], [118, 66], [152, 52]].map(([x, y], i) => <g key={i}><line x1="86" y1="40" x2={x} y2={y} stroke="#CC8B65" strokeWidth="1.3" strokeDasharray="3 3" /><circle cx={x} cy={y} r="6" fill="none" stroke="currentColor" strokeWidth="1.4" /></g>)}
      <line x1="20" y1="44" x2="70" y2="40" stroke="currentColor" strokeOpacity=".6" />
    </svg>
  )
}
function MiniMatrix({ Q }: { Q?: number[][] }) {
  if (!Q) return null
  const n = Q.length, c = 170 / n, mx = Math.max(...Q.flat().map(Math.abs)) || 1
  return (
    <svg width="170" height="170" viewBox="0 0 170 170" aria-hidden>
      {Q.map((row, i) => row.map((v, j) => <rect key={`${i}${j}`} x={j * c} y={i * c} width={c - 1} height={c - 1} fill={v === 0 ? 'rgba(227,220,210,.06)' : v > 0 ? '#CC8B65' : '#E3DCD2'} opacity={v === 0 ? 1 : 0.25 + 0.75 * Math.min(1, Math.abs(v) / mx)} />))}
    </svg>
  )
}
function MiniCircuit() {
  return (
    <svg width="170" height="86" viewBox="0 0 170 86" aria-hidden>
      {[0, 1, 2, 3, 4].map((i) => <line key={i} x1="4" x2="166" y1={10 + i * 16} y2={10 + i * 16} stroke="currentColor" strokeOpacity=".35" />)}
      {[0, 1, 2, 3, 4].map((i) => <rect key={i} x="10" y={4 + i * 16} width="12" height="12" rx="2" fill="#E3DCD2" />)}
      <rect x="34" y="4" width="26" height="72" rx="4" fill="#CC8B65" />
      {[0, 1, 2, 3, 4].map((i) => <rect key={i} x="72" y={5 + i * 16} width="18" height="10" rx="2" fill="none" stroke="#E3DCD2" />)}
      <rect x="102" y="4" width="26" height="72" rx="4" fill="#CC8B65" />
      {[0, 1, 2, 3, 4].map((i) => <rect key={i} x="138" y={5 + i * 16} width="18" height="10" rx="2" fill="none" stroke="#E3DCD2" />)}
    </svg>
  )
}
function MiniTimeline({ slots }: { slots: any[] }) {
  if (!slots.length) return null
  const w = 170 / slots.length
  return (
    <svg width="170" height="86" viewBox="0 0 170 86" aria-hidden>
      {slots.map((s, i) => (
        <g key={i}>
          <rect x={i * w + 2} y="8" width={w - 4} height="70" rx="5" fill="rgba(204,139,101,.16)" stroke="#CC8B65" />
          {s.users.map((u: any, j: number) => <rect key={j} x={i * w + 8} y={18 + j * 16} width={Math.max(8, (w - 16) * Math.min(1, u.energy_mJ / 2.4))} height="8" rx="4" fill="#CC8B65" />)}
        </g>
      ))}
    </svg>
  )
}
