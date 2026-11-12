import { Section } from '../viz'
import { fmt, pct } from '../api'

const INK = '#100C0D', HOT = '#8f5532', COP = '#CC8B65'

function Pareto({ rows, repoMJ, mu }: { rows: any[]; repoMJ: number; mu: number }) {
  const w = 440, h = 280, L = 44, B = 40, T = 16, R = 12
  const ys = rows.flatMap((r) => [r.energy_mJ, r.shared_energy_mJ]).concat(repoMJ)
  const ymax = Math.max(...ys) * 1.08
  const X = (m: number) => L + (m / 0.6) * (w - L - R)
  const Y = (v: number) => T + (1 - v / ymax) * (h - T - B)
  let d = ''
  rows.forEach((r, i) => { d += `${i ? 'L' : 'M'}${X(r.mu)} ${Y(r.energy_mJ)} ` ; if (i < rows.length - 1) d += `L${X(rows[i + 1].mu)} ${Y(r.energy_mJ)} ` })
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="Energy of the optimal schedule versus slot cost">
      {[0, 0.25, 0.5, 0.75, 1].map((t) => <g key={t}><line x1={L} x2={w - R} y1={Y(t * ymax)} y2={Y(t * ymax)} stroke={INK} strokeOpacity={0.1} />
        <text x={L - 8} y={Y(t * ymax) + 4} textAnchor="end" opacity={0.7}>{fmt(t * ymax, 1)}</text></g>)}
      {[0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6].map((m) => <text key={m} x={X(m)} y={h - 14} textAnchor="middle" opacity={0.7}>{m}</text>)}
      <text x={(L + w - R) / 2} y={h - 1} textAnchor="middle" opacity={0.7}>cost of one more slot (μ)</text>
      <text x={4} y={T + 4} opacity={0.7}>mJ</text>
      <line x1={L} x2={w - R} y1={Y(repoMJ)} y2={Y(repoMJ)} stroke={INK} strokeDasharray="5 5" opacity={0.6} />
      <text x={w - R} y={Y(repoMJ) - 6} textAnchor="end" opacity={0.8}>one pattern for everyone</text>
      <path d={d} fill="none" stroke={HOT} strokeWidth={2.4} />
      {rows.map((r) => <g key={r.mu}><circle cx={X(r.mu)} cy={Y(r.energy_mJ)} r={r.slots > 1 ? 5 : 4} fill={r.slots > 1 ? COP : INK} stroke={INK} strokeWidth={r.slots > 1 ? 1 : 0} />
        <title>{`μ ${r.mu}: ${r.slots} slot(s), ${fmt(r.energy_mJ)} mJ`}</title></g>)}
      <line x1={X(mu)} x2={X(mu)} y1={T} y2={h - B} stroke={HOT} strokeOpacity={0.5} />
      <text x={X(mu) + 6} y={T + 10} fill={HOT}>chosen μ</text>
    </svg>
  )
}

function Ladder({ ls, top }: { ls: any; top: any[] }) {
  const w = 420, h = 310, L = 54, T = 12, B = 40
  const lo = ls.e_opt, hi = ls.e_worst_valid
  const Y = (e: number) => T + (1 - (e - lo) / (hi - lo || 1)) * (h - T - B)
  const valid = top.filter((t) => t.valid)
  const maxp = Math.max(...valid.map((v) => v.prob), 1e-9)
  return (
    <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label="All valid schedules ranked by cost, with QAOA's most frequent valid answers">
      {ls.valid_E.map((e: number, i: number) => <line key={i} x1={L} x2={L + 190} y1={Y(e)} y2={Y(e)} stroke={Math.abs(e - lo) < 1e-9 ? HOT : INK} strokeOpacity={Math.abs(e - lo) < 1e-9 ? 1 : 0.28} strokeWidth={Math.abs(e - lo) < 1e-9 ? 3 : 1.2} />)}
      <text x={L - 8} y={Y(lo) + 4} textAnchor="end" fill={HOT}>{fmt(lo, 2)}</text>
      <text x={L - 8} y={Y(hi) + 4} textAnchor="end" opacity={0.7}>{fmt(hi, 2)}</text>
      {valid.map((v, i) => <g key={i}><circle cx={L + 230} cy={Y(v.energy)} r={4 + 9 * Math.sqrt(v.prob / maxp)} fill={v.optimal ? COP : 'none'} stroke={v.optimal ? HOT : INK} strokeWidth={1.4} />
        <title>{`${v.bits}: ${(v.prob * 100).toFixed(2)}%`}</title></g>)}
      <text x={L} y={h - 8} opacity={0.75}>every valid schedule</text>
      <text x={L + 230} y={h - 8} opacity={0.75} textAnchor="middle">QAOA's valid shots</text>
    </svg>
  )
}

export default function Compare({ results, inst }: { results: any; inst: any }) {
  if (!results) return <Section id="compare" tone="bone" title="How it compares" lede="Loading cached results…"><div /></Section>
  const b = results.baselines
  const rep = results.representative
  const opt = b.enumeration.cost
  const rows: any[] = [
    { k: 'Brute force, all bit patterns', v: b.brute_force, t: b.brute_force.time_s },
    { k: 'NumPyMinimumEigensolver (Qiskit exact)', v: b.numpy_exact, t: b.numpy_exact.time_s },
    { k: 'Enumerate pattern subsets (no QUBO)', v: b.enumeration, t: b.enumeration.time_s },
    { k: `QAOA best valid shot (p=${rep.reps}, ${rep.cvar ? 'CVaR' : 'mean'})`, v: rep.best_valid, t: rep.wall_s },
    { k: 'Greedy', v: b.greedy, t: b.greedy.time_s },
    { k: 'Best single pattern', v: b.shared_config, t: null },
    { k: 'One pattern for all (repo today)', v: b.repo_single_vector, t: null },
  ]
  const maxMJ = Math.max(...rows.map((r) => r.v.energy_mJ))
  const sums = Object.values(results.qaoa_summary) as any[]
  const gapMax = Math.max(0.05, ...sums.flatMap((s: any) => s.gaps))
  const meanBudget = sums.reduce((a, s) => a + s.mean_budget, 0) / sums.length
  const states = 2 ** results.n_qubits
  return (
    <Section id="compare" tone="bone" title="How it compares"
      lede="Every number here is cached from a reproducible run on the simulator. Quantum speedup is not claimed: at this size a laptop solves the problem exactly in milliseconds.">
      <div className="block">
        <h3>Against exact solvers and heuristics</h3>
        <div className="scroll"><table style={{ minWidth: 560 }}>
          <thead><tr><th>Method</th><th className="n">Total cost</th><th className="n">Energy</th><th className="n">Slots</th><th className="n">Dropped</th><th className="n">Time</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.k} className={Math.abs(r.v.cost - opt) < 1e-9 ? 'hot' : ''}>
              <td>{r.k}</td><td className="n">{fmt(r.v.cost, 4)}</td><td className="n">{fmt(r.v.energy_mJ)} mJ</td><td className="n">{r.v.n_slots}</td><td className="n">{r.v.dropped.length}</td>
              <td className="n">{r.t != null ? (r.t < 0.01 ? '<10 ms' : `${fmt(r.t, r.t < 1 ? 2 : 1)} s`) : '–'}</td></tr>))}</tbody>
        </table></div>
        <p className="small muted">Highlighted rows reach the exact optimum. The three exact methods agree, which validates the QUBO. QAOA matches them; greedy and the single-pattern baselines do not.</p>
      </div>

      <div className="row2">
        <div className="block">
          <h3>Transmit energy per frame</h3>
          <svg viewBox="0 0 400 330" role="img" aria-label="Energy per method">
            {rows.map((r, i) => {
              const hit = Math.abs(r.v.cost - opt) < 1e-9
              const bw = Math.max(4, (r.v.energy_mJ / maxMJ) * 290)
              return (
                <g key={r.k} transform={`translate(0 ${i * 46})`}>
                  <text x={0} y={11} opacity={0.75} style={{ fontSize: 12 }}>{r.k.split('(')[0].replace('Brute force, all bit patterns', 'Brute force').replace('Enumerate pattern subsets', 'Enumeration').trim()}</text>
                  <rect x={0} y={18} width={bw} height={18} rx={3} fill={hit ? COP : INK} opacity={hit ? 1 : 0.5} />
                  <text x={bw + 8} y={32} style={{ fontSize: 12 }}>{fmt(r.v.energy_mJ)} mJ</text>
                </g>
              )
            })}
          </svg>
        </div>
        <div className="block">
          <h3>All valid schedules, ranked</h3>
          <Ladder ls={results.landscape} top={rep.top} />
          <p className="small muted">Each line is one valid schedule by penalised cost, lowest at the bottom. Circles mark the valid answers QAOA measured most often. They crowd the bottom of the ladder.</p>
        </div>
      </div>

      <div className="block">
        <h3>QAOA against random guessing, same shot budget</h3>
        <div className="scroll"><table style={{ minWidth: 640 }}>
          <thead><tr><th>Setting</th><th className="n">Valid shots, QAOA</th><th className="n">Valid, random</th><th className="n">Optimum found, QAOA</th><th className="n">Optimum found, random</th><th className="n">Median gap</th></tr></thead>
          <tbody>{sums.map((s: any) => (
            <tr key={`${s.reps}${s.cvar}`}><td>p = {s.reps}, {s.cvar ? 'CVaR' : 'mean'}</td><td className="n">{pct(s.mean_p_valid, 1)}</td><td className="n">{pct(s.random_p_valid, 1)}</td>
              <td className="n">{s.found_optimum}/{s.n}</td><td className="n">{s.random_found_optimum}/{s.n}</td><td className="n">{pct(s.median_gap, 1)}</td></tr>))}</tbody>
        </table></div>
        <div className="note">
          Honest reading: QAOA spends about {(meanBudget / 1000).toFixed(0)}k shots per run, and there are only {states.toLocaleString()} possible bit patterns, so uniform random sampling visits almost all of them and also finds the optimum.
          What QAOA does show is concentration: its shots are valid schedules several times more often than chance. That gap should matter more as the codebook grows.
        </div>
        <svg viewBox="0 0 640 150" role="img" aria-label="Gap to optimum by setting" style={{ marginTop: 6 }}>
          {Object.values(results.qaoa_summary).map((s: any, i) => (
            <g key={i} transform={`translate(0 ${i * 22 + 8})`}>
              <text x={0} y={10} style={{ fontSize: 10 }}>p={s.reps} {s.cvar ? 'CVaR' : 'mean'}</text>
              <line x1={90} x2={620} y1={6} y2={6} stroke={INK} strokeOpacity={0.12} />
              {s.gaps.map((g: number, j: number) => <circle key={j} cx={90 + (g / gapMax) * 520} cy={6} r={4.5} fill={g === 0 ? COP : INK} fillOpacity={g === 0 ? 0.9 : 0.5} stroke={g === 0 ? HOT : 'none'} />)}
            </g>
          ))}
          <text x={90} y={146} opacity={0.7}>0% gap, the exact optimum</text>
          <text x={620} y={146} textAnchor="end" opacity={0.7}>{pct(gapMax, 0)}</text>
        </svg>
      </div>

      <div className="row2">
        <div className="block">
          <h3>When switching pays off</h3>
          <Pareto rows={results.mu_sweep} repoMJ={b.repo_single_vector.energy_mJ} mu={results.mu} />
          <p className="small muted">The exact optimum at each slot cost. While slots are cheap the scheduler uses {Math.max(...results.mu_sweep.map((r: any) => r.slots))} of them and saves energy. Once a slot costs more than the energy it saves, it falls back to one pattern. Copper dots are multi-slot schedules.</p>
        </div>
        {results.noisy && !results.noisy.error ? (
          <div className="block">
            <h3>With hardware noise</h3>
            <svg viewBox="0 0 440 190" role="img" aria-label="Ideal versus noisy simulation">
              {[['Valid shots', 'p_valid'], ['Optimum shots', 'p_optimal']].map(([lab, key], i) => (
                <g key={key} transform={`translate(0 ${i * 84})`}>
                  <text x={0} y={12} opacity={0.8}>{lab}</text>
                  {[['ideal', results.noisy.ideal[key], INK], ['noisy', results.noisy.noisy[key], COP]].map(([nm, v, c]: any, j) => (
                    <g key={nm} transform={`translate(0 ${20 + j * 26})`}>
                      <rect width={Math.max(3, (v / Math.max(results.noisy.ideal.p_valid, 0.01)) * 280)} height={18} rx={3} fill={c} opacity={nm === 'ideal' ? 0.6 : 1} />
                      <text x={Math.max(3, (v / Math.max(results.noisy.ideal.p_valid, 0.01)) * 280) + 8} y={13}>{nm} {pct(v, 1)}</text>
                    </g>))}
                </g>))}
            </svg>
            <p className="small muted">Same optimised angles, sampled with the noise model of {results.noisy.backend} on the 9-qubit instance. Noise lowers the valid share but the circuit still concentrates on cheap schedules.</p>
          </div>
        ) : <div className="block"><h3>With hardware noise</h3><p className="muted">The noisy-simulation run is cached for the 9-qubit instance. Switch to it in the header to see it.</p></div>}
      </div>
    </Section>
  )
}
