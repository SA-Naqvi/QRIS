import { Section } from '../viz'

export default function Limits() {
  return (
    <Section id="limits" title="What this does and does not show"
      lede="Small instances on a simulator. The value is a correct, checked pipeline, not a speed record.">
      <div className="row2">
        <div className="block">
          <h3>Shown</h3>
          <ul style={{ paddingLeft: 18, display: 'grid', gap: 10, lineHeight: 1.55 }}>
            <li>The scheduling problem maps to a QUBO and an Ising Hamiltonian, and three independent exact methods agree on its optimum.</li>
            <li>A QAOA circuit built with Qiskit finds the optimal energy in most runs and returns valid schedules several times more often than chance.</li>
            <li>Scheduling several patterns cuts transmit energy against one pattern for everyone, until switching costs more than it saves.</li>
            <li>Every served user still meets its signal target, rechecked from the raw channels.</li>
          </ul>
        </div>
        <div className="block">
          <h3>Not shown</h3>
          <ul style={{ paddingLeft: 18, display: 'grid', gap: 10, lineHeight: 1.55 }}>
            <li>Quantum speedup or advantage. At 13 qubits, brute force takes milliseconds, and random sampling at QAOA's shot budget also finds the optimum.</li>
            <li>Physical powers. A single constant offset calibrates the repo's channel model, and distance-based path loss is future work.</li>
            <li>Hardware results. Noise is simulated from a fake IBM backend; nothing ran on a real device.</li>
            <li>General performance. One frozen channel draw is a demonstration, not a statistic.</li>
          </ul>
        </div>
      </div>
      <p className="note">Next steps: a mixer that keeps one-hot choices valid, bigger codebooks where brute force stops being trivial, order-dependent switching costs, and a run on real hardware.</p>
    </Section>
  )
}
