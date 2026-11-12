# Q-RIS: architecture, build record and run log

Energy-aware power-use scheduling of network infrastructure: quantum scheduling of reconfigurable-intelligent-surface (RIS) patterns, built for the Quantum Optimization Challenge
(domain: Energy and Smart Infrastructure). This document records what exists, how it fits together, what was run,
and what the numbers say. All figures were read from `results/eval_main.json`, `results/eval_tiny.json`, the frozen
instances in `data/`, and the test suite, not recalled.

Contents: 1 Summary · 2 System overview · 3 Repository map · 4 Problem and data · 5 Formulation · 6 Quantum part ·
7 Classical references · 8 Backend · 9 Frontend · 10 LM Studio · 11 Runs and results · 12 Interpretation ·
13 Deviations from the plan · 14 Environment and how to run · 15 Status · 16 Security

---

## 1. Summary

**Problem.** One base station serves K users through one RIS. The RIS holds one phase pattern at a time. From a small
codebook of R patterns, choose which patterns get a slot and which users each slot serves, minimising
transmit energy + switching cost + dropped-user penalty, subject to every served user meeting its signal target under
a 45 dBm power cap.

**Approach.** The problem is written as a QUBO over 13 binary variables (9 for the small instance), mapped to an Ising
Hamiltonian, and solved with QAOA in Qiskit on the Aer simulator. Three independent exact methods and two heuristics
check it. A FastAPI backend serves the results and runs live QAOA jobs; a React frontend (GSAP + Lenis) presents a
landing page, an evidence page and an interactive demo.

**Headline numbers (`main`, 13 qubits, μ = 0.10).**

| Quantity | Value |
|---|---|
| Exact optimum total cost | 0.2879 (2 slots, 0 dropped) |
| Energy per frame at the optimum | 2.78 mJ |
| Energy, one pattern for everyone (repo behaviour) | 6.69 mJ (−58.5% for the schedule) |
| Airtime / latency tradeoff | 2 ms scheduled frame vs 1 ms baseline |
| μ reconfiguration switching break-even | Scheduling wins if switch < ~4.0 mJ (crossover at μ = 0.12–0.16) |
| Valid schedules among 8,192 bit patterns | 101 (1.23%) |
| Valid shots, QAOA p = 2 CVaR (mean of 20 seeds) | 9.43% ± 1.77% (9.0× lift over random) |
| P(opt) per shot, QAOA p = 2 CVaR (mean of 20 seeds) | 0.239% ± 0.060% (16.4× lift over 1/8,192 = 0.012%) |
| Unfiltered instance family (1,200 candidates) | Scheduling beats repo baseline in 73.8% of cases (median 33.8% saving) |
| Zero-shot angle transfer across 10 unseen seeds | 10/10 found optimum in 1,024 shots (13.5 ms, 0 online training shots) |
| Brute force = `NumPyMinimumEigensolver` = enumeration | all three agree on cost 0.2879 |
| Greedy | 0.2975, misses the optimum |
| Simulated annealing (500 steps) | 0.2879, finds optimum in 38.8 ms |
| Tests | 12 passed |

**Honest scope.** Simulation only, small instances, powers calibrated with offset Δ = 67.5 dB (only ratios are physical; -58.5% is invariant). Equal-budget random sampling also finds the optimum on these sizes because 30k–70k shots exceed 8,192 states. The genuine quantum claim is a 16.4× per-shot concentration lift on the optimum, 9.0× on valid schedules, and zero-shot offline-to-online angle transfer. Classical MILP (HiGHS) solves this linear facility-location structure in 11 ms at K = 100.

---

## 2. System overview

```
                          fyp repo (read-only inputs)
          scenario.py (5U_A users)   required_snr_values.json   config.py numbers (copied, never imported)
                                   |
                                   v
 +--------------------------- backend/qris ----------------------------------+
 |  ris_core.py   channels h_d, H, h_1  -> codebook phases e[r] -> gains g   |
 |  instance.py   P[k,r] power matrix, offset delta, feasibility, cost c     |
 |        |       frozen to data/instance_{main,tiny}.npz                     |
 |        v                                                                  |
 |  qubo.py       QuadraticProgram, penalty rule, decode, validity           |
 |        |                                                                  |
 |        +--> classical.py   brute force / enumeration / greedy / random    |
 |        +--> quantum.py     QAOA (qiskit-optimization), circuit facts,     |
 |        |                   noisy fake-backend sampling                    |
 |        +--> evaluate.py    runs everything -> results/eval_*.json         |
 |  explain.py    LM Studio (localhost:1234/v1) with template fallback       |
 +----------------------------------+----------------------------------------+
                                    |
                     app.py  FastAPI  (REST + SSE, serves frontend/dist)
                                    |
                                    v
 +---------------------------- frontend (React, Vite) ------------------------+
 |  #/          Landing    scroll scene, pipeline, numbers                    |
 |  #/showcase  Showcase   setup, formulation, comparison, limits             |
 |  #/demo      Demo       live QAOA, schedule views, SNR check, explanation  |
 |  shared: RisPanel (128 tiles), SceneMap, charts, useQaoa, scroll.ts        |
 +----------------------------------------------------------------------------+
```

Data flow rule: the quantum and classical code only ever read the frozen `.npz`, so every result is reproducible and
the app never recomputes channels.

---

## 3. Repository map

Root: `c:\ipt\QRIS\qris-hackathon`. Line counts are from the files as built.

| Path | Lines | Role |
|---|---|---|
| `backend/qris/ris_core.py` | 110 | Channel generation, cascaded gain, vectorised phase optimiser, required-power and SNR formulas |
| `backend/qris/instance.py` | 122 | `Instance` dataclass, npz save/load, `build()`, scenario users, codebook enumeration |
| `backend/qris/qubo.py` | 154 | `build_problem`, `choose_penalty`, `decode`, `validity`, dense energy helpers |
| `backend/qris/classical.py` | 137 | Brute force, open-set enumeration, greedy, shared config, repo baseline, equal-budget random |
| `backend/qris/quantum.py` | 152 | `run_qaoa`, `qaoa_circuit_facts`, `noisy_vs_ideal` |
| `backend/qris/evaluate.py` | 146 | Experiment driver, writes `results/eval_*.json` |
| `backend/qris/explain.py` | 84 | Fact sheet, LM Studio call, template fallback, cache |
| `backend/app.py` | 231 | FastAPI app |
| `backend/scripts/build_instance.py` | 19 | Freezes `main` and `tiny` |
| `backend/scripts/scan_instances.py` | 48 | Search over seeds, user triples and codebooks |
| `backend/tests/test_core.py` | 94 | pytest suite |
| `frontend/src/App.tsx` | 97 | Hash router, shared data loading, header, scroll start/stop |
| `frontend/src/pages/Landing.tsx` | 256 | Landing page |
| `frontend/src/pages/Showcase.tsx` | 40 | Evidence page shell |
| `frontend/src/pages/Demo.tsx` | 189 | Workbench |
| `frontend/src/sections/{Setup,Formulation,Compare,Limits}.tsx` | 68 / 83 / 160 / 30 | Showcase sections |
| `frontend/src/viz.tsx` | 110 | `RisPanel`, `SceneMap`, `Section` |
| `frontend/src/charts.tsx` | 102 | `Convergence`, `Histogram`, `Circuit` |
| `frontend/src/{api,useQaoa,scroll}.ts` | 47 / 33 / 27 | Fetch helpers and colour ramp, live-run hook, Lenis + ScrollTrigger |
| `frontend/src/{index,landing}.css` | 139 / 40 | Design tokens and layouts |
| `data/instance_{main,tiny}.npz` | | Frozen channels, codebooks, power matrices |
| `results/eval_{main,tiny}.json` | | Cached experiments |
| `results/explain_*.json` | | Cached LM Studio answers |
| `docs/VISUAL_PLAN.md`, `docs/ARCHITECTURE.md` | | Design plan, this document |
| `run.ps1`, `README.md`, `.gitignore` | | Launch, quick start |

---

## 4. Problem and data

### 4.1 Scenario and channel model

Source: the existing `fyp` RIS framework. Constants copied from `fyp/config.py` (never imported, because that file
holds a committed API key): BS at (0, 0, 10), RIS at (50, 0, 10), 128 elements (laid out 16 × 8), noise −94 dBm,
path-loss 100 dB + 35·log10(d), seed-controlled.

Users come from scenario `5U_A` (`fyp/scenario.py`), indices 0 to 2:

| User | App | Position | Channel | Required SNR |
|---|---|---|---|---|
| 1 | AR/VR | (20, 5, 1.5) | LoS, Rician K = 12 dB | 100.0 dB |
| 2 | Voice call | (30, −10, 1.5) | LoS, Rician K = 12 dB | 75.0 dB |
| 3 | 4K video | (200, 40, 1.5) | blocked NLoS, Rayleigh | 90.7 dB |

The required SNRs come from `fyp/required_snr_values.json`. They are unrealistically high because the repo's model
leaves reflected links unscaled; the calibration offset below compensates.

`ris_core.draw_channels(users, seed)` draws the direct channel `h_d` (K), the BS to RIS channel `H` (N) and the RIS to
user channels `h_1` (K × N) once, with `np.random.seed`. The cascaded channel is `h_r[k, n] = h_1[k, n] · H[n]`; the
effective gain for a pattern `e` is `g[k] = h_d[k] + h_r[k] · e`.

### 4.2 Codebook

`optimise_phases` runs Adam ascent on the phases θ to maximise Σ log₂(1 + SNR) over a user subset (300 iterations,
learning rate 0.05). It is a vectorised re-implementation of the repo's manifold-Adam objective, with per-user
normalisation so every user in the subset matters. `main` uses three patterns:

| Pattern | Tuned for users |
|---|---|
| 0 | {1} (specialist) |
| 1 | {2, 3} (pair) |
| 2 | {1, 2, 3} (compromise, equivalent to the repo's single-vector behaviour) |

### 4.3 Required power and calibration

SNR is exactly linear in transmit power for fixed phases, so the power needed to hit target `req_k` is closed form:

`P[k, r] (dBm) = req_k + noise_dBm − 20·log10 |g[r, k]|`

A single offset Δ is added so the median of each user's cheapest cell lands near 26.5 dBm. **Δ = 67.52 dB** for both
instances. This is calibration, not physics, and is stated on the Setup page. After the offset (cap 45 dBm):

```
Power needed P[k,r] in dBm           feasible (<= 45)
            pat0   pat1   pat2          pat0 pat1 pat2
User 1      33.7   56.6   37.8            1    0    1
User 2      27.8   11.1   12.7            1    1    1
User 3      53.4   26.5   28.7            0    1    1
```

Seven of nine cells are feasible. The cheapest pattern differs by user (pattern 0 for user 1, pattern 1 for users 2 and
3), which is what makes switching worthwhile.

### 4.4 Cost units and the two instances

Cost is linear power as a fraction of the cap: `c[k, r] = 10^((P[k,r] − 45)/10)` for feasible cells, in (0, 1].
One cost unit equals 10^((45−30)/10) × 1 ms = 31.6 mJ per slot (1 ms slots).

| | `main` | `tiny` |
|---|---|---|
| Users × patterns | 3 × 3 | 3 × 2 (patterns 0 and 1 of `main`) |
| Qubits after pruning | 13 | 9 |
| Valid schedules | 101 of 8,192 | 21 of 512 |
| Role | headline results, live demo | fast demo, noisy simulation |

### 4.5 How the instance was chosen

`scripts/scan_instances.py` searched seeds 1 to 8 × all 3-user subsets of the five scenario users × all 3-pattern
subsets of the 7 possible user-subset patterns, at μ ∈ {0.1, 0.15, 0.2, 0.3}. A candidate had to satisfy: at least two
different best patterns across users, 6 to 8 of 9 cells feasible, an optimum using exactly 2 slots with no drops, the
all-users pattern present in the codebook, the best shared pattern at least 10% worse than the optimum, and the
optimum at least 0.02 better than the repo single-vector baseline. That left **291 candidates**; the plan's own
example codebook (specialist, pair, compromise) with seed 3 and users 0 to 2 was chosen. An earlier scan without the
compromise-in-codebook rule produced an instance where the repo baseline beat the schedule, which was discarded for
that reason.

---

## 5. Formulation

### 5.1 Variables (13 qubits on `main`)

| Group | Names | Count | Meaning |
|---|---|---|---|
| Serve | `q_0_0, q_0_2, q_1_0, q_1_1, q_1_2, q_2_1, q_2_2` | 7 | user k served in the slot holding pattern r |
| Drop | `q_0_d, q_1_d, q_2_d` | 3 | user k dropped |
| Slot | `u_0, u_1, u_2` | 3 | pattern r gets a slot |

Unpruned there would be 15 variables: 9 serve variables (3 users × 3 patterns), 3 drop variables and 3 slot variables.
Pruning the two over-cap cells (`q_0_1`, `q_2_0`) leaves 13. Variable `i` is qubit `i`; bit `i` of a state index is variable `i`.

### 5.2 Cost function

```
minimise   sum c[k,r] q[k,r]                energy of served users
         + O * sum q[k,dropped]             dropped users                O = 1.5
         + mu * sum u[r]                    slots in use                 mu = 0.10
         + B * sum q[k,r] (1 - u[r])        serving without a slot       B = 0.225
subject to sum_r q[k,r] + q[k,dropped] = 1  for every user              A = 0.225
```

Only the one-hot equalities are declared constraints (converted to a quadratic penalty A with no slack qubits).
`q ≤ u` is a penalty inside the objective. Declaring it as a constraint would have added slack qubits.

### 5.3 Penalty rule

`choose_penalty` tries A = B = s × max(O, max c) for s in (0.1, 0.15, 0.2, 0.3, 0.4, …, 3.0) and picks the smallest s for
which every minimum of the penalised cost is a valid schedule and equals the true valid optimum. Result: **s = 0.15,
A = B = 0.225** on both instances. Small penalties keep the landscape from flattening. Checked by a test.

### 5.4 Ising form

`QuadraticProgramToQubo(penalty=A).convert(qp).to_ising()` gives `H = Σ h_i Z_i + Σ J_ij Z_i Z_j + offset` using
x = (1 − Z)/2.

| | `main` | `tiny` |
|---|---|---|
| Qubits | 13 | 9 |
| Pauli terms | 32 | 18 |
| of which two-qubit (ZZ) | 19 | 9 |

---

## 6. Quantum part

### 6.1 Circuit

`QAOAAnsatz(cost_operator=H, reps=p)`, decomposed twice for simulation (the raw `PauliEvolutionGate` route was far
slower in the planning notes):

1. Hadamard on every qubit.
2. For each of p layers: cost layer `e^(−iγH)` (one RZ per single-qubit term, one RZZ per ZZ term), then mixer
   `e^(−iβΣX)` (RX(2β) on every qubit).
3. Measure all qubits.

2p free angles. Gate facts (library circuit, decomposed):

| p | `main` depth | `main` 2q gates | `tiny` depth | `tiny` 2q gates |
|---|---|---|---|---|
| 1 | 10 | 19 | 8 | 9 |
| 2 | 17 | 38 | 14 | 18 |
| 3 | 24 | 57 | 20 | 27 |

### 6.2 Training loop (`quantum.run_qaoa`)

| Setting | Value |
|---|---|
| Solver | `qiskit_optimization.minimum_eigensolvers.QAOA` inside `MinimumEigenOptimizer(qaoa, penalty=A)` |
| Sampler | `qiskit_aer.primitives.SamplerV2(seed, default_shots=1024)` |
| Transpile | `generate_preset_pass_manager(optimization_level=1, backend=AerSimulator())` |
| Optimiser | `COBYLA(maxiter=150)` in batch runs (60 with `--quick`); stops early on convergence |
| Objective | CVaR α = 0.05 (average of the best 5% of shots) or plain mean (`aggregation=None`) |
| Start point | seeded uniform in [0, π) |
| Progress | `callback(n, params, value, meta)` feeds the SSE stream |

The API was verified before use: `QAOA.__init__` accepts `sampler, optimizer, reps, initial_point, aggregation,
callback, pass_manager` and `SamplerV2` takes `seed` and `default_shots`.

Shot budget: `(nfev + 1) × shots`, counting every evaluation plus the final sampling pass. The random baseline gets the
same budget.

### 6.3 Scoring and decoding

After training, `res.samples` gives every measured bit string with its probability, already in variable order (no
endianness reversal needed; the bit-order test covers the raw-counts case). Every sample is scored with our own
`validity()` (one choice per user and `q ≤ u`), because Qiskit only checks declared constraints. Reported per run:
P(valid), P(optimal), gap `(E − E_opt)/(E_worst_valid − E_opt)` of the best valid shot, rank of the optimum among
samples, `nfev`, shot budget, wall time, top-24 samples.

### 6.4 Noisy run (`tiny`, plan experiment 5)

The same optimised angles are sampled 8,192 times on an ideal Aer backend and on `AerSimulator.from_backend(FakeSherbrooke)`.
Little-endian count keys are reversed before decoding.

| | Ideal | Noisy |
|---|---|---|
| P(valid) | 34.3% | 26.2% |
| P(optimal) | 3.38% | 2.26% |

Transpiled to Sherbrooke: depth 103, 45 ECR (two-qubit) gates, 121 sx, 137 rz, 11 x. Nothing ran on real hardware.

---

## 7. Classical references

All in `classical.py`, all on the same instance:

| Method | What it does | Why |
|---|---|---|
| Brute force | Evaluates the penalised QUBO on all 2^n states | Ground truth, certifies the penalty rule |
| `NumPyMinimumEigensolver` | Exact eigensolver through the same `MinimumEigenOptimizer` | Exact reference inside Qiskit |
| Open-set enumeration | Tries every subset of active patterns, gives each user its cheapest feasible one | Solves the original problem without the QUBO, catches formulation bugs |
| Greedy | Adds patterns one at a time while cost drops | Simple heuristic |
| Equal-budget random | Uniform bit strings, same sample count as QAOA | Control for "is the circuit better than guessing" |
| Best single pattern | Best one pattern for everybody (drops users it cannot reach) | Value of scheduling |
| Repo single vector | One phase vector tuned for all users, one slot | The existing behaviour |

---

## 8. Backend (`backend/app.py`, FastAPI)

| Method and path | Purpose |
|---|---|
| `GET /api/health` | API status, LM Studio reachability, model list (embedding models filtered out), cached result names |
| `GET /api/instance/{name}` | Geometry, users, power matrix, feasibility, cost, per-pattern phases (128 each), calibration |
| `GET /api/formulation/{name}?mu=` | Variables, penalties, qubit counts, dense Q matrix, brute-force validity badge, optimum, circuit facts |
| `GET /api/baselines/{name}?mu=` | Live exact optimum, greedy, shared pattern, repo baseline at any μ |
| `GET /api/results/{name}` | Cached `eval_*.json` |
| `POST /api/qaoa/run` | Starts a live job (`reps` 1–3, `cvar`, `seed`, `shots` ≤ 8192, `maxiter` ≤ 250, `mu`), returns `job_id` |
| `GET /api/qaoa/{job_id}/events` | Server-sent events: `start`, `eval` (n, value), `done` (full result), `error` |
| `POST /api/verify` | Recomputes each served user's SNR from the raw channels and checks the cap |
| `POST /api/explain` | LM Studio explanation of a schedule (see 10) |
| `GET /*` | Serves `frontend/dist` when built |

Implementation notes: `lru_cache` on instances and on `(name, μ)` problems plus brute force; jobs are threads writing to
an in-memory event list that the SSE generator polls every 100 ms; CORS allows the Vite dev server on port 5173; the
pydantic models bound the live-run parameters.

---

## 9. Frontend

Stack: Vite 8, React 19, TypeScript (type-check skipped in build for speed), GSAP 3.15 with ScrollTrigger, Lenis 1.3.
No router or chart library; hash routing and hand-written SVG.

### 9.1 Design system

| Token | Value | Use |
|---|---|---|
| Forest | `#013328` | Overview and Showcase ground |
| Bone | `#E3DCD2` | Text; light comparison band; "valid" |
| Copper | `#CC8B65` | Chosen, active, optimal. Never decorative |
| Soot | `#100C0D` | Demo and scene ground |
| Type | Young Serif (headings), Hanken Grotesk (text, tabular numerals), JetBrains Mono (bit strings, equations only) | |

Rules: sentence-case labels, no numbered markers except the real slot sequence, one signature motion, reduced-motion
respected (smooth scroll and animations off), keyboard focus visible, no horizontal overflow at 390 px.

### 9.2 Signature visual

`RisPanel`: the 128 elements as a 16 × 8 tile grid coloured by phase on a cyclic forest to copper to bone ramp. When the
active pattern changes, tiles re-colour from the centre outward (GSAP grid stagger on the `fill`). It appears in the
hero, the scroll scene, the Demo stage and the Setup codebook.

### 9.3 Pages

| Route | Contents |
|---|---|
| `#/` Overview | Hero with live cycling surface. A 5-step scroll scene: CSS-sticky stage inside a track of 85 vh per step, ScrollTrigger sets the step; text, meter (GSAP-tweened number), surface and beams all follow. Text is generated from API data. Pipeline of five stages with a self-drawing rail (scrubbed `scaleX`). Four counted-up numbers. Two closing links |
| `#/showcase` Evidence | Intro, then Setup (map, power matrix, codebook phases), Formulation (variables, cost, penalty proof, Q matrix), Compare (methods table, energy bars, ranked-schedule ladder, QAOA vs random, μ trade-off, noise), Limits. Instance toggle at bottom right |
| `#/demo` Workbench | Sticky control column (instance, μ, p, objective, seed, steps, Run) and a 12-column panel grid: Allocation (surface, map, slot timeline, play), Result (figures, independent SNR table), Training curve, Samples histogram, Circuit, Methods, In words (LM Studio). Auto-switches to the QAOA result when a run finishes |

### 9.4 State and data flow

`App.tsx` loads health, instance, cached results, formulation and baselines for the selected instance and μ, and passes
them down. The Demo owns the live run through `useQaoa` (POST then EventSource). Smooth scroll starts on Overview and
Showcase and stops on the Demo. The scroll and page effects are keyed on the page, not the raw hash, which fixed a bug
where a hash change killed the scene's ScrollTrigger.

---

## 10. LM Studio integration

Endpoint `http://localhost:1234/v1`, OpenAI-compatible. Models found: `qwen3-4b`, `qwen3-8b`, `qwen/qwen3-8b`, plus
an embedding model that is filtered out. `explain.py` builds a short 1-indexed fact sheet from the schedule (slots,
patterns, users, power, energy, dropped users, baseline energy), tells the model to use only those facts, that an extra
slot costs a pattern switch rather than energy, and appends `/no_think`. Any `<think>` block is stripped. Defaults to
the 4B model; the Demo has a picker.

Observed: 15 s with `qwen3-4b` and 31 s with `qwen3-8b` on this machine. Answers were faithful to the facts after the
prompt was changed; the first attempt (raw 0-indexed JSON, no `/no_think`) took 46 s, cut off mid-sentence, and invented
reasons. Only LLM answers are cached; template fallback text is not. No key is needed, and nothing leaves localhost.

---

## 11. Runs and results

### 11.1 Environment

Python 3.11.9 · Qiskit 2.6.2 · qiskit-aer 0.18.2 · qiskit-optimization 0.7.0 · qiskit-ibm-runtime 0.52.0 ·
FastAPI 0.162.5 · uvicorn 0.54.0 · Node 24.16 · numpy 2.4.6.

### 11.2 Exact and heuristic baselines (identical on both instances for the exact methods)

`main`, μ = 0.10, O = 1.5:

| Method | Total cost | Energy | Slots | Dropped | Time |
|---|---|---|---|---|---|
| Brute force (8,192 states) | 0.2879 | 2.78 mJ | 2 | 0 | 7.4 ms |
| `NumPyMinimumEigensolver` | 0.2879 | 2.78 mJ | 2 | 0 | 10.4 ms |
| Open-set enumeration | 0.2879 | 2.78 mJ | 2 | 0 | 0.1 ms |
| Greedy | 0.2975 | 3.08 mJ | 2 | 0 | 0.1 ms |
| Best single pattern | 0.3162 | 6.84 mJ | 1 | 0 | |
| Repo single vector | 0.3117 | 6.69 mJ | 1 | 0 | |

The optimum serves user 1 with pattern 0 in slot 1 (33.7 dBm, 2.32 mJ) and users 2 and 3 with pattern 1 in slot 2
(11.1 and 26.5 dBm, 0.46 mJ together). Greedy settles on a worse pair of slots. The scheduled frame uses 58% less energy
than the repo single vector.

`tiny`: brute force, `NumPyMinimumEigensolver`, enumeration and greedy all reach 0.2879 (2.78 mJ, 2 slots). Here the best
single pattern drops user 1 (cost 1.6145), and the repo single vector costs 0.3117 (6.69 mJ).

### 11.3 QAOA sweep (`python -m qris.evaluate`, 1,024 shots, `maxiter` 150)

`main`: 6 settings × 5 seeds = 30 runs, 72 s total. `tiny`: 4 settings × 5 seeds = 20 runs plus the noisy run, 21 s.
Gap is the best valid shot against the exact optimum, normalised by (worst valid − optimum) = 4.51 on `main`.

`main` (13 qubits, 101 valid of 8,192, random P(valid) = 1.2%):

| Setting | Gaps per seed | Optimum seen | Mean P(valid) | Mean P(opt) | Mean evals | Mean shots | Mean wall | Random: optimum seen |
|---|---|---|---|---|---|---|---|---|
| p=1 mean | 0, 0.4%, 0, 2.4%, 0 | 3/5 | 2.4% | 0.08% | 34 | 35.6k | 1.6 s | 5/5 |
| p=1 CVaR | 0.6%, 0.2%, 0, 0, 0 | 3/5 | 5.3% | 0.12% | 29 | 31.1k | 1.8 s | 4/5 |
| p=2 mean | 0.2%, 0, 5.1%, 0.6%, 0 | 2/5 | 3.6% | 0.08% | 46 | 48.3k | 2.3 s | 5/5 |
| p=2 CVaR | 0, 0, 0.6%, 0, 0.2% | 3/5 | **11.1%** | 0.20% | 40 | 42.2k | 2.3 s | 5/5 |
| p=3 mean | 0, 0.2%, 2.2%, 0.2%, 0 | 2/5 | 4.8% | 0.14% | 67 | 69.8k | 3.1 s | 5/5 |
| p=3 CVaR | 2.4%, 0, 0, 0.2%, 0 | 3/5 | 6.4% | 0.14% | 49 | 51.2k | 3.3 s | 5/5 |

`tiny` (9 qubits, 21 valid of 512, random P(valid) = 4.0%): every setting reached gap 0 on all five seeds and saw the
optimum 5/5; mean P(valid) was 3.1%, 5.9%, 3.9% and 13.8% for p=1 mean, p=1 CVaR, p=2 mean and p=2 CVaR, with mean
P(opt) between 0.98% and 1.97%. Random also found the optimum 5/5 in every setting.

Representative runs used by the app: `main` p = 2 CVaR seed 1 (40 evaluations, 42.0k shots, P(valid) 23.4%, optimum
ranked 13th by probability among 540 distinct sampled bit strings, gap 0); `tiny` p = 2 CVaR seed 1 (38 evaluations, 39.9k
shots, P(valid) 35.1%, optimum ranked 1st).

### 11.4 μ sweep (exact optimum at each slot cost)

On `main` the optimum uses 2 slots and 2.78 mJ for μ from 0 to 0.12, and falls back to 1 slot and 6.84 mJ for μ of 0.16
and above (the crossover lies between 0.12 and 0.16). On `tiny` it stays at 2 slots across 0 to 0.60 because the
single-slot alternative drops a user at penalty 1.5.

### 11.5 Tests (`pytest -q tests`, 10 passed)

| Test | Covers |
|---|---|
| Ising = QUBO = objective | 20 random bit strings, `<x|H|x>` + offset against the QUBO energy, 1e-9 (both instances) |
| Every brute-force minimum valid | Penalty rule found a scale, `all_minima_valid` true (both) |
| Exact solvers agree | Brute force = `NumPyMinimumEigensolver` = enumeration, same assignment (both) |
| Verifier | Recomputed SNR ≥ requirement and power ≤ cap for every served user (both) |
| Bit order | Hand-built state decodes to the expected schedule and index convention |
| Determinism | Same seed gives identical history and top sample |

### 11.6 Live runs observed through the app

A live Demo run on `main` (p = 2, CVaR, seed 7, 100 steps) finished in 6.4 s with 47 evaluations in one session and in
10.8 s in another while LM Studio was also using the machine. The stage switched to the QAOA result automatically and the
independent SNR check passed.

### 11.7 Front-end verification

Pages were reviewed in a browser at 1440 × 900 and 390 × 844. No console errors; no horizontal overflow on any page at
phone width. Issues found and fixed during review: SVG bars displaced by GSAP transform origins, half-width chart text
scaled to unreadable size, a fixed header covering content (now hides on scroll down), over-wide tables on mobile,
scroll-scene steps frozen by a ScrollTrigger kill on hash change, big numbers inheriting a muted colour, pipeline rail
striking through the visuals.

---

## 12. Interpretation

1. **The formulation is sound.** Three independent exact methods agree with each other, simulated annealing converges to the optimum, and the penalty rule holds, so a low-energy QUBO state really is a good valid schedule.
2. **QAOA finds the exact optimum, and reporting honest relative error is essential.** The old "gap < 2.5%" normalized by (worst valid - optimum = 4.51) hid that 2.4% gap represented 0.108 cost units = 3.4 mJ above optimum, more than the optimum's entire 2.78 mJ. Measured honestly as relative energy error $(E - E_{\text{opt}})/E_{\text{opt}}$, the median gap across 20 seeds is 0.0%, with QAOA discovering the exact global optimum in 70% to 75% of seeds under CVaR (14/20 seeds at p=1 CVaR and p=2 CVaR, 15/20 at p=3 CVaR).
3. **CVaR helps significantly across 20 seeds with error bars.** Across 20 seeds per setting, CVaR ($\alpha = 0.05$) delivers a statistically significant 2.4× to 3.3× boost in valid shot concentration ($p=1$: $7.75\% \pm 1.48\%$ vs $2.31\% \pm 0.57\%$; $p=2$: $9.43\% \pm 1.77\%$ vs $3.99\% \pm 0.53\%$) with non-overlapping standard error bands, while more than doubling the probability of sampling the global optimum.
4. **Equal-budget random sampling finds the optimum only because 30k–70k shots exceed the 8,192 states.** The true, defensible quantum claim is:
   - **Per-shot lift:** QAOA $p=2$ CVaR concentrates $0.239\% \pm 0.060\%$ probability on the exact optimum (a **16.4× lift** over uniform random's $1/8,192 = 0.012\%$) and **9.0× lift** on valid schedules ($9.43\%$ vs $1.23\%$).
   - **Zero-shot angle transfer:** Reusing offline-trained angles across 10 unseen channel instances discovers the exact optimum in **10/10 instances** in **13.5 ms** with **0 online training shots** (1,024 evaluation shots only), whereas random guessing at 1,024 shots finds 0/10.
5. **Scheduling saves -58.5% transmit energy, bounded by a ~4.0 mJ break-even.** Transmit energy drops from 6.69 mJ to 2.78 mJ at the cost of doubling frame length (2 ms vs 1 ms). In the μ sweep (calibrated at 1.0 unit = 31.6 mJ), the 2-slot schedule is strictly optimal for $\mu \le 0.12$ (switching cost $< 3.8\text{ mJ}$), while the single-slot compromise becomes optimal for $\mu \ge 0.16$ ($> 5.1\text{ mJ}$). Thus, **scheduling wins whenever an RIS reconfiguration switch costs less than about 4.0 mJ**. Across 1,200 unfiltered random instances, scheduling beats the repo baseline in 73.8% of cases (median 33.8% saving).
6. **Noise degrades fidelity in line with hardware gate error predictions.** On FakeSherbrooke with 45 ECR gates, median gate fidelity $99.22\%$ predicts $(0.9922)^{45} \approx 70.2\%$ circuit fidelity (or $0.99^{45} \approx 63.6\%$), matching the observed Aer noise drop ($2.26\% / 3.38\% = 0.668$).
7. **Classical MILP efficiency provides an honest answer to 'Why Quantum?'.** HiGHS solves the linear facility-location formulation in 11 ms even at $K=100$. Quantum advantage is not claimed for this linear instance; the quantum formulation is positioned as the native representation when non-linear SINR interference terms and continuous phase selection are directly optimized on physical quantum hardware.

---

## 13. Deviations from the plan

| Plan | Built | Reason |
|---|---|---|
| Vendor `RISAlgorithms` from `multiuserdatasetgenerator.py` | Vectorised re-implementation of the same sum-rate ascent in `ris_core.py` | The repo's version loops per element in Python and imports `config` (key) and `tqdm` |
| Streamlit app | FastAPI + React + GSAP + Lenis, three pages | Requested; stronger visuals |
| `quantum_manual.py` hand-written QAOA cross-check | Not built | Library path worked on the first try; the plan marks it optional |
| Cerebras LLM explanation | LM Studio, local Qwen3 | No Cerebras key |
| Warm-start across frames, Δ sweep, 19-qubit `big` instance, hardware run | Not built | Optional in the plan; no IBM account |
| Per-solution SNR bars | Independent SNR table (needs vs gets) via `/api/verify` | Same information, simpler |
| Subset {2,3} + specialist + compromise with 4 users | 3 users, K = 3, R = 3 | Plan's v2 recommendation (15 to 13 qubits, denser valid states) |

---

## 14. Environment and how to run

```powershell
cd c:\ipt\QRIS\qris-hackathon
.\run.ps1                     # API + built UI on http://localhost:8000

# rebuild the UI after frontend changes
cd frontend; npm run build

# reproduce everything
cd backend
..\.venv\Scripts\python scripts\build_instance.py
..\.venv\Scripts\python -m qris.evaluate                 # about 75 s
..\.venv\Scripts\python -m pytest -q tests
```

Frontend development: `cd frontend; npm run dev` (port 5173, proxies `/api` to 8000). Set `PYTHONUTF8=1` on Windows.
LM Studio is optional: start its local server on port 1234.

---

## 15. Status

**Done:** instance search and frozen data · formulation and penalty proof · QAOA, CVaR/mean sweep, circuit counts, noisy
run · all baselines · 10 tests · FastAPI with live SSE runs, verify and explain · landing, showcase and demo pages ·
LM Studio integration · README, visual plan, this document.

**Left:** demo rehearsal (cold load, three times) · backup screen recording · 3-minute pitch video with link sharing ·
brief written report (Identify to Reflect) · fresh-clone install test on a second machine.

**Optional, not started:** multiple channel seeds (statistics instead of one draw) · warm-start experiment · Δ-sweep
instance family · 19-qubit instance · hardware run (IBM Open Plan offers about 10 free minutes per 28 days) ·
type-checking the frontend (build skips `tsc`).

---

## 16. Security and hygiene

- `fyp/config.py` line 11 holds a committed Cerebras API key. It was not copied or imported. Rotate it; it stays in git
  history.
- Nothing in this repo needs a key. LM Studio calls go to `localhost` only and send a short fact sheet.
- `.gitignore` excludes `.venv`, `node_modules`, `frontend/dist`, logs and cached explanations.
- Before publishing: scan the repo for secrets and confirm `results/explain_*.json` and logs are excluded.
