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

