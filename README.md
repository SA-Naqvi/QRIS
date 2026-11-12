# Q-RIS: Energy-Aware Power-Use Scheduling of Network Infrastructure

Quantum scheduling of reconfigurable-intelligent-surface (RIS) reflector configurations for 6G network infrastructure.
Schedules which reflector pattern is active in each time slot, and which users it serves,
so that base-station transmit energy + switching overhead ($\mu$) + dropped-user penalty ($O$) is minimised.
Solved with QAOA (Qiskit 2.6, qiskit-optimization 0.7, Aer) and certified against three exact classical solvers.
Full-stack architecture: FastAPI backend with live SSE streaming, React 19 + GSAP + Lenis interactive dashboard.

## Deliverables & Quick Navigation

- **Written Report (Brief Steps 01–06):** [REPORT.md](REPORT.md) / [docs/REPORT.md](docs/REPORT.md)
- **Architecture Diagram:** [docs/architecture.svg](docs/architecture.svg)
- **3-Minute Video Pitch Script & Storyboard:** [docs/VIDEO_SCRIPT.md](docs/VIDEO_SCRIPT.md)
- **System Architecture & Run Log:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **One-Command Reproduction:** `python reproduce.py` (runs standalone without FastAPI, Node, or LM Studio)

## Quick Reproduction (Stand-Alone)

```powershell
# Clone and run reproduction in ~20 seconds:
python reproduce.py          # runs exact solvers, simulated annealing, QAOA, SNR checks & generates plots
pytest backend/tests         # runs 12 unit and regression tests
```

## Run the Full Interactive App (Windows)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\pip install -r backend/requirements.txt
# Pre-built frontend/dist is included in git; node is optional on fresh clone:
.\run.ps1                    # open http://localhost:8000
```
Frontend development (optional): `cd frontend; npm run dev` (proxies `/api` to 8000).

## Key Headline Findings

- **$-58.5\%$ Transmit Energy:** 2-slot scheduled RIS consumes **2.78 mJ** vs **6.69 mJ** for the repo's single-vector baseline (at the tradeoff of 2 ms airtime vs 1 ms).
- **$\mu$ Reconfiguration Break-Even:** Scheduling wins whenever an RIS pattern switch costs less than **$\approx 4.0\text{ mJ}$** (crossover at $\mu = 0.12–0.16$, where 1.0 unit = 31.6 mJ).
- **Unfiltered Family Validation:** Across **1,200 unfiltered random instances**, scheduling beats the single-vector baseline in **73.8% of cases** with a **median energy reduction of 33.8%**.
- **Quantum Lift:** QAOA achieves a **$16.4\times$ per-shot lift** in finding the global optimum over uniform random guessing, and a **$9.0\times$ lift on valid states**.
- **Zero-Shot Angle Transfer:** Variational angles trained once offline discover the exact global optimum on **10 / 10 unseen random channel realizations** with **0 online training shots** in **13.5 ms**.
- **Hardware Transpilation Fidelity:** Transpiling to IBM's 127-qubit `FakeSherbrooke` requires 45 ECR gates, yielding an expected circuit fidelity of $\approx 64\% - 70\%$, matching Aer noise degradation ($0.67$).

## Pages

- `#/` Overview: hero, a scroll-driven scene that walks through one frame, the pipeline, headline numbers
- `#/showcase` Evidence: setup, formulation, penalty proof, comparison against exact solvers, limits
- `#/demo` Workbench: run QAOA live, switch schedule source, change the slot cost, independent SNR check, LM Studio explanation

LM Studio is optional. Start its local server (`http://localhost:1234/v1`) and the Demo offers a model picker;
without it the explanation falls back to template text. Design notes: `docs/VISUAL_PLAN.md`.

## Reproduce results

```powershell
cd backend
..\.venv\Scripts\python scripts\build_instance.py       # freeze channels + codebook to data/*.npz
..\.venv\Scripts\python -m qris.evaluate                 # ~75 s, writes results/eval_{tiny,main}.json
..\.venv\Scripts\python -m pytest -q tests               # 10 tests
```

## Layout

- `backend/qris/ris_core.py` channel model + codebook optimiser (mirrors the fyp repo; never imports its config)
- `qubo.py` QuadraticProgram, penalty rule, decoding  ·  `classical.py` exact + heuristic baselines
- `quantum.py` QAOA, circuit facts, noisy simulation  ·  `explain.py` LM Studio explanation (template fallback)
- `backend/app.py` API: instance, formulation, baselines, cached results, live QAOA over SSE, verify, explain
- `frontend/src/sections/*` the page: setup, formulation, QAOA, schedule, comparison, explanation

## Honest scope

Simulated, small instances (9 and 13 qubits), noiseless unless marked. Powers are calibrated with one offset,
not physical. No quantum speedup is claimed: random sampling at QAOA's shot budget also finds the optimum here.
