import { useEffect, useRef } from 'react'
import gsap from 'gsap'
import { phaseColor } from './api'

const COLS = 16
const ROWS = 8

/** The RIS surface: 128 elements, each tile coloured by its phase. Tiles re-colour from the centre outward
 *  whenever the active configuration changes -- that is the physical act the scheduler pays a slot for. */
export function RisPanel({ phases, width = 520, gap = 3, radius = 2, animate = true }:
  { phases: number[]; width?: number; gap?: number; radius?: number; animate?: boolean }) {
  const refs = useRef<(SVGRectElement | null)[]>([])
  const first = useRef(true)
  const cell = (width - gap * (COLS - 1)) / COLS
  const height = ROWS * cell + (ROWS - 1) * gap

  useEffect(() => {
    const els = refs.current.filter(Boolean) as SVGRectElement[]
    if (!els.length || !phases?.length) return
    const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (first.current || !animate || reduce) {
      els.forEach((el, i) => el.setAttribute('fill', phaseColor(phases[i])))
      first.current = false
      return
    }
    const tw = gsap.to(els, {
      duration: 0.55, ease: 'power2.inOut', overwrite: true,
      stagger: { amount: 0.65, grid: [ROWS, COLS], from: 'center' },
      fill: (i: number) => phaseColor(phases[i]),
    })
    return () => { tw.kill() }
  }, [phases, animate])

  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="RIS element phase pattern, 128 elements">
      {Array.from({ length: ROWS * COLS }, (_, i) => {
        const r = Math.floor(i / COLS), c = i % COLS
        return <rect key={i} ref={(el) => { refs.current[i] = el }} x={c * (cell + gap)} y={r * (cell + gap)}
          width={cell} height={cell} rx={radius} fill={phases?.[i] != null ? phaseColor(phases[i]) : '#0f4a3b'} />
      })}
    </svg>
  )
}

/** Geometry of the cell: base station, surface, users. `served` lists the users reached in the active slot. */
export function SceneMap({ inst, served = [], dropped = [], width = 720 }:
  { inst: any; served?: number[]; dropped?: number[]; width?: number }) {
  // radial square-root compression about the base station keeps clustered users readable
  const sq = (p: number[]) => {
    const dx = p[0] - inst.bs[0], dy = p[1] - inst.bs[1], r = Math.hypot(dx, dy)
    return r < 1e-9 ? [inst.bs[0], inst.bs[1]] : [inst.bs[0] + (dx / r) * Math.sqrt(r), inst.bs[1] + (dy / r) * Math.sqrt(r)]
  }
  const rawUsers = inst.users
  inst = { ...inst, bs: sq(inst.bs), ris: sq(inst.ris), users: rawUsers.map((u: any) => ({ ...u, coord: sq(u.coord) })) }
  const pts = [inst.bs, inst.ris, ...inst.users.map((u: any) => u.coord)]
  const xs = pts.map((p: number[]) => p[0]), ys = pts.map((p: number[]) => p[1])
  const x0 = Math.min(...xs) - 2, x1 = Math.max(...xs) + 2
  const y0 = Math.min(...ys) - 2.5, y1 = Math.max(...ys) + 2.5
  const pad = 34
  const sx = (width - 2 * pad) / (x1 - x0)
  const height = Math.max(190, (y1 - y0) * sx + 2 * pad)
  const X = (x: number) => pad + (x - x0) * sx
  const Y = (y: number) => height - pad - (y - y0) * sx
  const bs = [X(inst.bs[0]), Y(inst.bs[1])], ris = [X(inst.ris[0]), Y(inst.ris[1])]
  return (
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Base station, RIS and users">
      <line x1={bs[0]} y1={bs[1]} x2={ris[0]} y2={ris[1]} stroke="currentColor" strokeOpacity={served.length ? 0.9 : 0.3} strokeWidth={1.5} className={served.length ? 'beam' : ''} />
      {inst.users.map((u: any, k: number) => {
        const p = [X(u.coord[0]), Y(u.coord[1])]
        const on = served.includes(k)
        return (
          <g key={k}>
            <line x1={bs[0]} y1={bs[1]} x2={p[0]} y2={p[1]} stroke="currentColor" strokeOpacity={0.12} />
            <line x1={ris[0]} y1={ris[1]} x2={p[0]} y2={p[1]} stroke={on ? '#CC8B65' : 'currentColor'} strokeOpacity={on ? 1 : 0.2}
              strokeWidth={on ? 2.4 : 1} className={on ? 'beam' : ''} />
          </g>
        )
      })}
      <rect x={bs[0] - 9} y={bs[1] - 9} width={18} height={18} fill="currentColor" />
      <text x={bs[0]} y={bs[1] + 28} textAnchor="middle">base station</text>
      <g transform={`translate(${ris[0] - 15} ${ris[1] - 9})`}>
        {[0, 1, 2, 3, 4, 5].map((i) => <rect key={i} x={(i % 3) * 11} y={Math.floor(i / 3) * 10} width={9} height={8} rx={1.5} fill="#CC8B65" />)}
      </g>
      <text x={ris[0]} y={ris[1] - 20} textAnchor="middle">RIS</text>
      {inst.users.map((u: any, k: number) => {
        const p = [X(u.coord[0]), Y(u.coord[1])]
        const on = served.includes(k), gone = dropped.includes(k)
        return (
          <g key={k}>
            <circle cx={p[0]} cy={p[1]} r={on ? 11 : 9} fill={on ? '#CC8B65' : 'none'} stroke={on ? '#CC8B65' : 'currentColor'} strokeWidth={1.6} strokeDasharray={gone ? '3 3' : undefined} style={{ transition: 'all .3s' }} />
            <text x={p[0]} y={p[1] + 4} textAnchor="middle" fill={on ? '#100C0D' : 'currentColor'} style={{ fontWeight: 600 }}>{k + 1}</text>
            <text x={p[0]} y={p[1] - 18} textAnchor="middle" opacity={0.8}>{u.app}</text>
          </g>
        )
      })}
    </svg>
  )
}

export function Section({ id, title, lede, children, tone = '' }:
  { id: string; title: string; lede: React.ReactNode; children: React.ReactNode; tone?: string }) {
  return (
    <section id={id} className={`band ${tone}`}>
      <div className="split">
        <aside><h2>{title}</h2><p>{lede}</p></aside>
        <div className="stack">{children}</div>
      </div>
    </section>
  )
}
