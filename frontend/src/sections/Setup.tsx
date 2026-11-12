import { RisPanel, SceneMap, Section } from '../viz'
import { fmt, heat } from '../api'

export default function Setup({ inst }: { inst: any }) {
  if (!inst) return <Section id="setup" title="The setup" lede="Loading the frozen channel instance…"><div /></Section>
  const lo = Math.min(...inst.P.flat().filter((_: number, i: number) => inst.feas.flat()[i]))
  const cap = inst.p_cap_dBm
  return (
    <Section id="setup" title="Who needs what, and what each pattern costs"
      lede="The surface holds a small codebook of phase patterns. Each pattern was tuned for some users, so it is cheap for them and expensive for everyone else.">
      <div className="block">
        <h3>Cell layout</h3>
        <div className="panel"><SceneMap inst={inst} /></div>
        <p className="small muted">Base station, one RIS, {inst.K} users with their own signal-quality targets. Positions come from the repo's 5U_A scenario; channels were drawn once with a fixed seed and frozen to disk. Distance from the base station is compressed (square root) so nearby users stay legible.</p>
      </div>

      <div className="block">
        <h3>Transmit power needed, in dBm</h3>
        <p>Reading across a row shows why no single pattern suits everyone. Hatched cells exceed the {cap} dBm cap, so that user cannot be served by that pattern at all.</p>
        <div style={{ display: 'grid', gridTemplateColumns: `minmax(120px,1.2fr) repeat(${inst.R}, minmax(0,1fr))`, gap: 4 }} role="table" aria-label="Required power per user and pattern">
          <div />
          {inst.codebook_users.map((cu: number[], r: number) => (
            <div key={r} className="small" style={{ padding: '0 4px 8px' }}><b>Pattern {r}</b><br /><span className="muted">tuned for user{cu.length > 1 ? 's' : ''} {cu.map((u) => u + 1).join(' + ')}</span></div>
          ))}
          {inst.users.map((u: any, k: number) => (
            <div key={k} style={{ display: 'contents' }}>
              <div className="small" style={{ alignSelf: 'center' }}><b>User {k + 1}</b><br /><span className="muted">{u.app}, needs {fmt(u.req_snr_dB, 0)} dB SNR</span></div>
              {Array.from({ length: inst.R }, (_, r) => {
                const ok = inst.feas[k][r]
                const p = inst.P[k][r]
                const best = ok && p === Math.min(...inst.P[k])
                return (
                  <div key={r} style={{
                    padding: '16px 10px', borderRadius: 4, textAlign: 'center', fontWeight: 600,
                    background: ok ? heat((p - lo) / (cap - lo)) : 'repeating-linear-gradient(135deg, rgba(227,220,210,.0) 0 6px, rgba(227,220,210,.13) 6px 8px), #00241c',
                    color: ok ? (((p - lo) / (cap - lo)) > 0.28 ? '#100C0D' : '#E3DCD2') : 'rgba(227,220,210,.55)',
                    outline: best ? '2px solid #E3DCD2' : 'none', outlineOffset: -2,
                  }}>
                    {fmt(p, 1)}{!ok && <div style={{ fontWeight: 400, fontSize: '.72rem' }}>over cap</div>}
                  </div>
                )
              })}
            </div>
          ))}
        </div>
        <p className="small muted">Outlined cell: the cheapest pattern for that user. The best pattern differs between users, so a schedule that switches can beat one that never does.</p>
      </div>

      <div className="block">
        <h3>The codebook, drawn as phases of 128 elements</h3>
        <div className="cb" style={{ ['--cols' as any]: Math.min(inst.R, 3) }}>
          {inst.phases.map((ph: number[], r: number) => (
            <figure key={r} style={{ display: 'grid', gap: 8, margin: 0 }}>
              <RisPanel phases={ph} width={300} gap={2} radius={1.5} animate={false} />
              <figcaption className="small"><b>Pattern {r}</b> <span className="muted">· users {inst.codebook_users[r].map((u: number) => u + 1).join(' + ')}</span></figcaption>
            </figure>
          ))}
        </div>
        <p className="small muted">Dark green is a phase near 0, copper a quarter turn, bone a half turn. Each pattern was found by gradient ascent on the sum-rate of its user subset.</p>
      </div>

      <div className="note">
        The repo's channel model leaves reflected links unscaled, so raw powers sit far below real values. One constant offset of {fmt(inst.delta_dB, 1)} dB is added to every power so the cheapest cells land near 27 dBm.
        This is calibration, not physics: only the differences between cells matter. For the same reason the repo's signal targets (50 to 145 dB) look unrealistically high.
      </div>
    </Section>
  )
}
