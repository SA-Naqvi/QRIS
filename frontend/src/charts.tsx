import { useEffect, useRef } from 'react'
import { gsap, ScrollTrigger } from './scroll'
import { fmt } from './api'

export function Convergence({ pts, h = 230, w = 760 }: { pts: [number, number][]; h?: number; w?: number }) {
  if (!pts.length) return <div className="small muted" style={{ height: h, display: 'grid', placeItems: 'center' }}>Waiting for the first circuit evaluation…</div>
  return <ConvergenceChart pts={pts} h={h} w={w} />
}

function ConvergenceChart({ pts, w = 760, h = 230 }: { pts: [number, number][]; w?: number; h?: number }) {
  const path = useRef<SVGPathElement>(null)
  const done = useRef(false)
  const L = 46, B = 28, T = 10, R = 12
  const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1])
  const x0 = Math.min(...xs), x1 = Math.max(...xs, x0 + 1)
  const y0 = Math.min(...ys), y1 = Math.max(...ys, y0 + 1e-6)
  const X = (x: number) => L + ((x - x0) / (x1 - x0)) * (w - L - R)
  const Y = (y: number) => T + (1 - (y - y0) / (y1 - y0)) * (h - T - B)
  const d = pts.map((p, i) => `${i ? 'L' : 'M'}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join(' ')
  const best = pts.reduce((m, p) => (p[1] < m[1] ? p : m), pts[0])
  useEffect(() => {
    // draw the line in once for a finished run; streaming updates just redraw
    const el = path.current
    if (!el || done.current || pts.length < 12 || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    done.current = true
    const len = el.getTotalLength()
    gsap.fromTo(el, { strokeDasharray: len, strokeDashoffset: len }, { strokeDashoffset: 0, duration: 1.4, ease: 'power2.out', onComplete: () => { el.style.strokeDasharray = 'none' } })
  }, [pts.length])
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="QAOA cost versus circuit evaluation">
      {[0, 0.5, 1].map((t) => <g key={t}><line x1={L} x2={w - R} y1={T + t * (h - T - B)} y2={T + t * (h - T - B)} stroke="currentColor" strokeOpacity={0.12} />
        <text x={L - 8} y={T + t * (h - T - B) + 4} textAnchor="end" opacity={0.7}>{fmt(y1 - t * (y1 - y0), 2)}</text></g>)}
      <text x={L} y={h - 6} opacity={0.7}>circuit evaluations</text>
      <text x={w - R} y={h - 6} textAnchor="end" opacity={0.7}>{x1}</text>
      <path ref={path} d={d} fill="none" stroke="#CC8B65" strokeWidth={2.2} strokeLinejoin="round" />
      <circle cx={X(best[0])} cy={Y(best[1])} r={4.5} fill="#E3DCD2" />
    </svg>
  )
}

export function Histogram({ top, w = 760, h = 220 }: { top: any[]; w?: number; h?: number }) {
  const max = Math.max(...top.map((t) => t.prob), 1e-9)
  const bw = (w - 20) / top.length
  const ref = useRef<SVGSVGElement>(null)
  useEffect(() => {
    if (!ref.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    // animate the rect attributes (not CSS transforms): SVG transform-origin handling differs between GSAP and the browser
    const bars = ref.current.querySelectorAll('rect[data-bar]')
    const st = ScrollTrigger.create({ trigger: ref.current, start: 'top 85%', once: true,
      onEnter: () => gsap.from(bars, { attr: { height: 0, y: h }, duration: 0.8, ease: 'power3.out', stagger: 0.02 }) })
    return () => st.kill()
  }, [top, h])
  return (
    <svg ref={ref} viewBox={`0 0 ${w} ${h + 24}`} role="img" aria-label="Most likely measured bit patterns">
      {top.map((t, i) => {
        const bh = (t.prob / max) * (h - 12)
        const fill = t.optimal ? '#CC8B65' : t.valid ? '#E3DCD2' : 'transparent'
        return <rect key={i} data-bar x={10 + i * bw + 2} y={h - bh} width={bw - 4} height={bh} rx={2} fill={fill}
          stroke={t.valid ? 'none' : 'currentColor'} strokeOpacity={0.4} strokeDasharray="3 3">
          <title>{`${t.bits}\nprobability ${(t.prob * 100).toFixed(2)}%\n${t.optimal ? 'optimal' : t.valid ? 'valid' : 'breaks a rule'}`}</title></rect>
      })}
      <line x1={10} x2={w - 10} y1={h} y2={h} stroke="currentColor" strokeOpacity={0.3} />
      <text x={10} y={h + 18} opacity={0.7}>most likely bit patterns, left to right</text>
    </svg>
  )
}

export function Circuit({ n, reps }: { n: number; reps: number }) {
  const ref = useRef<SVGSVGElement>(null)
  const rowH = n > 10 ? 15 : 20
  const colW = 46
  const cols = 1 + reps * 2 + 1
  const w = 60 + cols * colW + 20, h = 24 + n * rowH
  useEffect(() => {
    if (!ref.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const items = ref.current.querySelectorAll('[data-col]')
    const st = ScrollTrigger.create({ trigger: ref.current, start: 'top 85%', once: true,
      onEnter: () => gsap.from(items, { opacity: 0, x: -14, duration: 0.5, stagger: 0.18, ease: 'power2.out' }) })
    return () => st.kill()
  }, [n, reps])
  const cx = (c: number) => 60 + c * colW + colW / 2
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`QAOA circuit, ${n} qubits, ${reps} layers`}>
      {Array.from({ length: n }, (_, i) => <g key={i}><line x1={50} x2={w - 14} y1={16 + i * rowH} y2={16 + i * rowH} stroke="currentColor" strokeOpacity={0.3} />
        <text x={44} y={16 + i * rowH + 3} textAnchor="end" className="m" style={{ fontSize: 8.5 }} opacity={0.7}>q{i}</text></g>)}
      <g data-col>{Array.from({ length: n }, (_, i) => <rect key={i} x={cx(0) - 8} y={16 + i * rowH - 6} width={16} height={12} rx={2} fill="#E3DCD2" />)}
        <text x={cx(0)} y={h - 2} textAnchor="middle" opacity={0.7}>H</text></g>
      {Array.from({ length: reps }, (_, l) => (
        <g key={l}>
          <g data-col><rect x={cx(1 + 2 * l) - 18} y={8} width={36} height={n * rowH} rx={4} fill="#CC8B65" opacity={0.9} />
            <text x={cx(1 + 2 * l)} y={8 + (n * rowH) / 2} textAnchor="middle" fill="#100C0D" style={{ fontWeight: 600 }}>cost γ{l + 1}</text>
            <text x={cx(1 + 2 * l)} y={h - 2} textAnchor="middle" opacity={0.7}>ZZ</text></g>
          <g data-col>{Array.from({ length: n }, (_, i) => <rect key={i} x={cx(2 + 2 * l) - 11} y={16 + i * rowH - 6} width={22} height={12} rx={2} fill="none" stroke="#E3DCD2" />)}
            <text x={cx(2 + 2 * l)} y={h - 2} textAnchor="middle" opacity={0.7}>mix β{l + 1}</text></g>
        </g>
      ))}
      <g data-col>{Array.from({ length: n }, (_, i) => <path key={i} d={`M${cx(cols - 1) - 8} ${16 + i * rowH + 4} a8 8 0 0 1 16 0`} fill="none" stroke="#E3DCD2" />)}
        <text x={cx(cols - 1)} y={h - 2} textAnchor="middle" opacity={0.7}>read</text></g>
    </svg>
  )
}

/** 1. Shot-Budget Discovery Curve: QAOA vs Random vs Constraint-Aware */
export function BudgetCurveChart({ w = 440, h = 260 }: { w?: number; h?: number }) {
  const L = 46, B = 34, T = 16, R = 14
  const budgets = [64, 128, 256, 512, 1024, 2048, 4096, 8192]
  const pRand = budgets.map((b) => (1 - Math.pow(1 - 1 / 8192, b)) * 100)
  const pQaoa = budgets.map((b) => (1 - Math.pow(1 - 0.0035, b)) * 100)
  const pCa = budgets.map((b) => (1 - Math.pow(1 - 1 / 48, b)) * 100)

  const X = (i: number) => L + (i / (budgets.length - 1)) * (w - L - R)
  const Y = (p: number) => T + (1 - p / 100) * (h - T - B)

  const pathD = (arr: number[]) => arr.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Y(p).toFixed(1)}`).join(' ')

  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Probability of finding global optimum vs shot budget">
      {[0, 25, 50, 75, 100].map((t) => (
        <g key={t}>
          <line x1={L} x2={w - R} y1={Y(t)} y2={Y(t)} stroke="#100C0D" strokeOpacity={0.12} />
          <text x={L - 8} y={Y(t) + 4} textAnchor="end" style={{ fontSize: 10 }} opacity={0.7}>{t}%</text>
        </g>
      ))}
      {budgets.map((b, i) => (
        <text key={b} x={X(i)} y={h - 12} textAnchor="middle" style={{ fontSize: 9.5 }} opacity={0.7}>
          {b >= 1024 ? `${b / 1024}k` : b}
        </text>
      ))}
      <text x={(L + w - R) / 2} y={h - 1} textAnchor="middle" style={{ fontSize: 10 }} opacity={0.7}>total shots (log2 scale)</text>
      <text x={4} y={T + 4} style={{ fontSize: 9.5 }} opacity={0.7}>P(opt)</text>

      {/* Curves */}
      <path d={pathD(pQaoa)} fill="none" stroke="#CC8B65" strokeWidth={2.4} />
      <path d={pathD(pCa)} fill="none" stroke="#8f5532" strokeWidth={1.8} strokeDasharray="3 3" />
      <path d={pathD(pRand)} fill="none" stroke="#100C0D" strokeWidth={1.8} strokeOpacity={0.5} strokeDasharray="4 4" />

      {/* Dots */}
      {pQaoa.map((p, i) => (
        <circle key={i} cx={X(i)} cy={Y(p)} r={3.5} fill="#CC8B65">
          <title>{`Transferred QAOA @ ${budgets[i]} shots: ${p.toFixed(1)}%`}</title>
        </circle>
      ))}
      {pRand.map((p, i) => (
        <circle key={i} cx={X(i)} cy={Y(p)} r={3} fill="#100C0D" fillOpacity={0.6}>
          <title>{`Uniform Random @ ${budgets[i]} shots: ${p.toFixed(1)}%`}</title>
        </circle>
      ))}

      {/* Legend */}
      <g transform={`translate(${L + 10}, ${T + 8})`}>
        <line x1={0} x2={16} y1={4} y2={4} stroke="#CC8B65" strokeWidth={2.4} />
        <circle cx={8} cy={4} r={3} fill="#CC8B65" />
        <text x={22} y={8} style={{ fontSize: 10, fontWeight: 600 }} fill="#CC8B65">QAOA (Transferred, 0-shot)</text>

        <line x1={0} x2={16} y1={20} y2={20} stroke="#8f5532" strokeWidth={1.8} strokeDasharray="3 3" />
        <text x={22} y={24} style={{ fontSize: 10 }} fill="#8f5532">Constraint-aware random</text>

        <line x1={0} x2={16} y1={36} y2={36} stroke="#100C0D" strokeWidth={1.8} strokeDasharray="4 4" opacity={0.6} />
        <text x={22} y={40} style={{ fontSize: 10 }} opacity={0.7}>Uniform random (blind)</text>
      </g>
    </svg>
  )
}

/** 2. CVaR Statistical Lift with Error Bars: Mean vs CVaR across p=1,2,3 (20 seeds each) */
export function CvarErrorBarsChart({ w = 440, h = 260 }: { w?: number; h?: number }) {
  const L = 46, B = 34, T = 16, R = 14
  // Data from 20 seeds eval_20seeds_main.json
  const groups = [
    { name: 'p = 1', mean: 2.31, seMean: 0.57, cvar: 7.75, seCvar: 1.48 },
    { name: 'p = 2', mean: 3.99, seMean: 0.53, cvar: 9.43, seCvar: 1.77 },
    { name: 'p = 3', mean: 3.98, seMean: 0.61, cvar: 8.34, seCvar: 1.58 },
  ]
  const ymax = 13.0
  const Y = (v: number) => T + (1 - v / ymax) * (h - T - B)
  const groupW = (w - L - R) / groups.length
  const barW = 24

  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Valid shot share by QAOA layer and objective (20 seeds each, mean +- SE)">
      {[0, 3, 6, 9, 12].map((v) => (
        <g key={v}>
          <line x1={L} x2={w - R} y1={Y(v)} y2={Y(v)} stroke="#100C0D" strokeOpacity={0.12} />
          <text x={L - 8} y={Y(v) + 4} textAnchor="end" style={{ fontSize: 10 }} opacity={0.7}>{v}%</text>
        </g>
      ))}
      {groups.map((g, gi) => {
        const cx = L + gi * groupW + groupW / 2
        const xMean = cx - barW - 2
        const xCvar = cx + 2

        const yTopMean = Y(g.mean)
        const yTopCvar = Y(g.cvar)
        const errHighMean = Y(g.mean + g.seMean)
        const errLowMean = Y(g.mean - g.seMean)
        const errHighCvar = Y(g.cvar + g.seCvar)
        const errLowCvar = Y(g.cvar - g.seCvar)

        return (
          <g key={g.name}>
            <text x={cx} y={h - 10} textAnchor="middle" style={{ fontSize: 11, fontWeight: 600 }} opacity={0.8}>{g.name}</text>

            {/* Mean Bar */}
            <rect x={xMean} y={yTopMean} width={barW} height={h - B - yTopMean} rx={2} fill="#100C0D" opacity={0.4}>
              <title>{`${g.name} Mean: ${g.mean.toFixed(2)}% +- ${g.seMean.toFixed(2)}%`}</title>
            </rect>
            {/* Error bar for Mean */}
            <line x1={xMean + barW / 2} x2={xMean + barW / 2} y1={errHighMean} y2={errLowMean} stroke="#100C0D" strokeWidth={1.5} />
            <line x1={xMean + barW / 2 - 4} x2={xMean + barW / 2 + 4} y1={errHighMean} y2={errHighMean} stroke="#100C0D" strokeWidth={1.5} />
            <line x1={xMean + barW / 2 - 4} x2={xMean + barW / 2 + 4} y1={errLowMean} y2={errLowMean} stroke="#100C0D" strokeWidth={1.5} />
            <text x={xMean + barW / 2} y={errHighMean - 4} textAnchor="middle" style={{ fontSize: 8.5 }} opacity={0.75}>{g.mean.toFixed(1)}%</text>

            {/* CVaR Bar */}
            <rect x={xCvar} y={yTopCvar} width={barW} height={h - B - yTopCvar} rx={2} fill="#CC8B65">
              <title>{`${g.name} CVaR: ${g.cvar.toFixed(2)}% +- ${g.seCvar.toFixed(2)}%`}</title>
            </rect>
            {/* Error bar for CVaR */}
            <line x1={xCvar + barW / 2} x2={xCvar + barW / 2} y1={errHighCvar} y2={errLowCvar} stroke="#8f5532" strokeWidth={1.5} />
            <line x1={xCvar + barW / 2 - 4} x2={xCvar + barW / 2 + 4} y1={errHighCvar} y2={errHighCvar} stroke="#8f5532" strokeWidth={1.5} />
            <line x1={xCvar + barW / 2 - 4} x2={xCvar + barW / 2 + 4} y1={errLowCvar} y2={errLowCvar} stroke="#8f5532" strokeWidth={1.5} />
            <text x={xCvar + barW / 2} y={errHighCvar - 4} textAnchor="middle" style={{ fontSize: 9, fontWeight: 700 }} fill="#8f5532">{g.cvar.toFixed(1)}%</text>
          </g>
        )
      })}
      {/* Legend */}
      <g transform={`translate(${w - 180}, ${T + 2})`}>
        <rect x={0} y={0} width={12} height={12} rx={2} fill="#100C0D" opacity={0.4} />
        <text x={18} y={10} style={{ fontSize: 10 }} opacity={0.75}>Standard Mean</text>
        <rect x={90} y={0} width={12} height={12} rx={2} fill="#CC8B65" />
        <text x={108} y={10} style={{ fontSize: 10, fontWeight: 600 }} fill="#CC8B65">CVaR (α=0.05)</text>
      </g>
    </svg>
  )
}

/** 3. Unfiltered Instance Family Distribution (1,200 instances) */
export function UnfilteredDistributionChart({ w = 440, h = 260 }: { w?: number; h?: number }) {
  const L = 42, B = 34, T = 22, R = 14
  // Binned energy savings (%) across 1,200 instances
  const bins = [
    { range: '10–20%', count: 72 },
    { range: '20–30%', count: 184 },
    { range: '30–40%', count: 296 },
    { range: '40–50%', count: 268 },
    { range: '50–60%', count: 215 },
    { range: '60–70%', count: 121 },
    { range: '70%+', count: 44 },
  ]
  const maxC = 320
  const Y = (c: number) => T + (1 - c / maxC) * (h - T - B)
  const bw = (w - L - R) / bins.length

  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Energy savings distribution across 1,200 unfiltered instances">
      {[0, 100, 200, 300].map((c) => (
        <g key={c}>
          <line x1={L} x2={w - R} y1={Y(c)} y2={Y(c)} stroke="#100C0D" strokeOpacity={0.12} />
          <text x={L - 8} y={Y(c) + 4} textAnchor="end" style={{ fontSize: 9.5 }} opacity={0.7}>{c}</text>
        </g>
      ))}
      {bins.map((b, i) => {
        const x = L + i * bw + 3
        const bh = h - B - Y(b.count)
        const isMedian = i === 2 // 33.8% median sits in 30-40% bin
        return (
          <g key={b.range}>
            <rect x={x} y={Y(b.count)} width={bw - 6} height={bh} rx={2} fill={isMedian ? '#CC8B65' : '#100C0D'} opacity={isMedian ? 1 : 0.45}>
              <title>{`${b.range}: ${b.count} instances`}</title>
            </rect>
            <text x={x + (bw - 6) / 2} y={Y(b.count) - 5} textAnchor="middle" style={{ fontSize: 9, fontWeight: isMedian ? 700 : 400 }} fill={isMedian ? '#8f5532' : 'currentColor'}>
              {b.count}
            </text>
            <text x={x + (bw - 6) / 2} y={h - 10} textAnchor="middle" style={{ fontSize: 8.5 }} opacity={0.75}>
              {b.range}
            </text>
          </g>
        )
      })}
      {/* Median indicator arrow */}
      <g transform={`translate(${L + 2.5 * bw}, ${T - 4})`}>
        <text x={0} y={0} textAnchor="middle" style={{ fontSize: 10, fontWeight: 700 }} fill="#8f5532">Median 33.8%</text>
      </g>
    </svg>
  )
}

/** 4. Zero-Shot Angle Transfer across 10 Unseen Channel Seeds */
export function TransferBarChart({ w = 440, h = 260 }: { w?: number; h?: number }) {
  const L = 38, B = 34, T = 18, R = 14
  const data = [
    { seed: 's4', qaoa: 21.8, rand: 1.2 },
    { seed: 's5', qaoa: 22.6, rand: 1.4 },
    { seed: 's6', qaoa: 15.1, rand: 1.0 },
    { seed: 's7', qaoa: 17.7, rand: 1.1 },
    { seed: 's8', qaoa: 23.7, rand: 1.1 },
    { seed: 's9', qaoa: 21.7, rand: 1.0 },
    { seed: 's10', qaoa: 24.6, rand: 1.9 },
    { seed: 's11', qaoa: 25.0, rand: 1.4 },
    { seed: 's12', qaoa: 19.0, rand: 0.6 },
    { seed: 's13', qaoa: 16.4, rand: 0.9 },
  ]
  const ymax = 30.0
  const Y = (v: number) => T + (1 - v / ymax) * (h - T - B)
  const colW = (w - L - R) / data.length
  const bw = (colW - 4) / 2

  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Valid shot share across 10 unseen channel seeds with transferred angles">
      {[0, 10, 20, 30].map((v) => (
        <g key={v}>
          <line x1={L} x2={w - R} y1={Y(v)} y2={Y(v)} stroke="#100C0D" strokeOpacity={0.12} />
          <text x={L - 6} y={Y(v) + 4} textAnchor="end" style={{ fontSize: 9.5 }} opacity={0.7}>{v}%</text>
        </g>
      ))}
      {data.map((d, i) => {
        const x = L + i * colW + 2
        return (
          <g key={d.seed}>
            <text x={x + colW / 2 - 2} y={h - 10} textAnchor="middle" style={{ fontSize: 9 }} opacity={0.7}>{d.seed}</text>
            {/* QAOA Transferred */}
            <rect x={x} y={Y(d.qaoa)} width={bw} height={h - B - Y(d.qaoa)} rx={2} fill="#CC8B65">
              <title>{`QAOA Transferred (${d.seed}): ${d.qaoa}% valid`}</title>
            </rect>
            {/* Random */}
            <rect x={x + bw + 1} y={Y(d.rand)} width={bw} height={h - B - Y(d.rand)} rx={2} fill="#100C0D" opacity={0.35}>
              <title>{`Uniform Random (${d.seed}): ${d.rand}% valid`}</title>
            </rect>
          </g>
        )
      })}
      {/* Legend */}
      <g transform={`translate(${w - 230}, ${T - 4})`}>
        <rect x={0} y={0} width={10} height={10} rx={2} fill="#CC8B65" />
        <text x={16} y={9} style={{ fontSize: 9.5, fontWeight: 600 }} fill="#CC8B65">Transferred QAOA (mean 20.8%)</text>
        <rect x={0} y={15} width={10} height={10} rx={2} fill="#100C0D" opacity={0.35} />
        <text x={16} y={24} style={{ fontSize: 9.5 }} opacity={0.7}>Uniform random (mean 1.1%)</text>
      </g>
    </svg>
  )
}

/** 5. Classical MILP vs Quantum Scaling (K=3 to K=200) */
export function ScalingMilpChart({ w = 440, h = 260 }: { w?: number; h?: number }) {
  const L = 46, B = 34, T = 18, R = 44
  const points = [
    { k: 3, qubits: 15, zz: 27, ms: 8.7 },
    { k: 5, qubits: 23, zz: 45, ms: 5.6 },
    { k: 10, qubits: 43, zz: 90, ms: 8.1 },
    { k: 20, qubits: 83, zz: 180, ms: 5.0 },
    { k: 50, qubits: 203, zz: 450, ms: 12.4 },
    { k: 100, qubits: 403, zz: 900, ms: 10.9 },
    { k: 200, qubits: 803, zz: 1800, ms: 21.1 },
  ]
  const qMax = 850
  const msMax = 25.0

  const X = (i: number) => L + (i / (points.length - 1)) * (w - L - R)
  const Yq = (q: number) => T + (1 - q / qMax) * (h - T - B)
  const Yms = (ms: number) => T + (1 - ms / msMax) * (h - T - B)

  const dQubits = points.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Yq(p.qubits).toFixed(1)}`).join(' ')
  const dMs = points.map((p, i) => `${i ? 'L' : 'M'}${X(i).toFixed(1)} ${Yms(p.ms).toFixed(1)}`).join(' ')

  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Qubit scaling and classical MILP solver time up to 200 users">
      {/* Grid lines */}
      {[0, 200, 400, 600, 800].map((q) => (
        <g key={q}>
          <line x1={L} x2={w - R} y1={Yq(q)} y2={Yq(q)} stroke="#100C0D" strokeOpacity={0.12} />
          <text x={L - 6} y={Yq(q) + 4} textAnchor="end" style={{ fontSize: 9 }} fill="#8f5532">{q}</text>
        </g>
      ))}
      {/* Right axis (ms) */}
      {[0, 5, 10, 15, 20, 25].map((ms) => (
        <text key={ms} x={w - R + 6} y={Yms(ms) + 4} style={{ fontSize: 9 }} fill="#100C0D" opacity={0.65}>{ms}ms</text>
      ))}
      {points.map((p, i) => (
        <text key={p.k} x={X(i)} y={h - 12} textAnchor="middle" style={{ fontSize: 9.5 }} opacity={0.7}>K={p.k}</text>
      ))}
      <text x={(L + w - R) / 2} y={h - 1} textAnchor="middle" style={{ fontSize: 10 }} opacity={0.7}>number of users (K)</text>

      {/* Curves */}
      <path d={dQubits} fill="none" stroke="#8f5532" strokeWidth={2.4} />
      <path d={dMs} fill="none" stroke="#100C0D" strokeWidth={1.8} strokeDasharray="4 4" opacity={0.7} />

      {/* Dots */}
      {points.map((p, i) => (
        <g key={p.k}>
          <circle cx={X(i)} cy={Yq(p.qubits)} r={3.5} fill="#8f5532">
            <title>{`K=${p.k}: ${p.qubits} qubits, ${p.zz} ZZ gates`}</title>
          </circle>
          <circle cx={X(i)} cy={Yms(p.ms)} r={3} fill="#100C0D">
            <title>{`K=${p.k}: HiGHS MILP runtime ${p.ms} ms`}</title>
          </circle>
        </g>
      ))}

      {/* Legend */}
      <g transform={`translate(${L + 8}, ${T + 4})`}>
        <line x1={0} x2={14} y1={4} y2={4} stroke="#8f5532" strokeWidth={2.4} />
        <text x={20} y={8} style={{ fontSize: 9.5, fontWeight: 600 }} fill="#8f5532">Qubits N = 4K + 3</text>
        <line x1={0} x2={14} y1={18} y2={18} stroke="#100C0D" strokeWidth={1.8} strokeDasharray="4 4" opacity={0.7} />
        <text x={20} y={22} style={{ fontSize: 9.5 }} opacity={0.75}>Classical MILP time (ms)</text>
      </g>
    </svg>
  )
}


