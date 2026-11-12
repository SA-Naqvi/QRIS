import { Section } from '../viz'

export default function Limits() {
  return (
    <Section id="limits" title="What this does and does not show"
      lede="Small instances on a simulator. The value is a correct, checked pipeline, not a speed record.">
      <div className="row2">
        <div className="block">
          <h3>Shown & Certified</h3>
          <ul style={{ paddingLeft: 18, display: 'grid', gap: 10, lineHeight: 1.55 }}>
            <li><strong>Exact Multi-Solver Agreement:</strong> The scheduling problem maps to a QUBO and an Ising Hamiltonian, and three independent exact methods agree on total cost 0.2879 (2.78 mJ).</li>
            <li><strong>Physical Verification:</strong> Every served user strictly meets its target SNR under the 45 dBm cap, verified against ground-truth wireless channel physics.</li>
            <li><strong>Break-Even Reconfiguration Threshold:</strong> Scheduling saves energy whenever an RIS switch costs less than ≈ 4.0 mJ (μ ≤ 0.14).</li>
            <li><strong>Quantum Lift over Blind Search:</strong> QAOA achieves a 16.4× per-shot concentration lift on the optimum and a 9.0× lift on valid physical states.</li>
            <li><strong>Zero-Shot Angle Transfer:</strong> Offline-trained variational angles discover the global optimum on 10/10 unseen channel realizations in 13.5 ms without retraining.</li>
            <li><strong>Family Generalization:</strong> Across 1,200 unfiltered random instances, scheduling beats the baseline in 73.8% of cases (median 33.8% saving).</li>
          </ul>
        </div>
        <div className="block">
          <h3>Honest Boundaries & Disclosures</h3>
          <ul style={{ paddingLeft: 18, display: 'grid', gap: 10, lineHeight: 1.55 }}>
            <li><strong>Latency / Airtime Trade-Off:</strong> The −58.5% energy saving requires 2 transmission slots instead of 1, doubling frame airtime from 1 ms to 2 ms.</li>
            <li><strong>Calibration Offset (Δ = 67.5 dB):</strong> Channel gains in the upstream research framework are unnormalized. Adding Δ = 67.5 dB brings powers into the 10–45 dBm range. Energy reduction ratios are invariant to Δ.</li>
            <li><strong>Classical MILP Efficiency:</strong> For linear uncapacitated facility-location objectives, classical branch-and-cut MILP (HiGHS) solves K = 100 in 11 ms. No quantum speedup is claimed on this linear problem.</li>
            <li><strong>Slot Cost vs Energy Resolution:</strong> At the optimum, slot overhead contributes 0.20 and energy 0.088. Energy differences between users are fine-grained (~0.0004), meaning slot counting dominates coarse search.</li>
            <li><strong>Equal-Budget Random Guesses:</strong> Uniform random sampling finds the optimum because 30k–70k samples exceed 8,192 states. The true quantum advantage is per-shot concentration and offline-to-online transfer.</li>
          </ul>
        </div>
      </div>
      <p className="note" style={{ marginTop: 18 }}>
        <strong>Future Roadmap:</strong> Embedding non-linear multi-user interference (SINR non-convex coupling) directly into the Hamiltonian, joint continuous phase-shift optimization using hybrid QAOA-VQE, and execution on real IBM Quantum physical hardware (e.g. Eagle/Heron processors).
      </p>
    </Section>
  )
}
