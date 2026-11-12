# Q-RIS: Energy-Aware Power-Use Scheduling of Network Infrastructure

[![Tests: 18 Passed](https://img.shields.io/badge/pytest-18%20passed-brightgreen.svg)](backend/tests/)
[![Python: 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/)
[![Qiskit: 2.6](https://img.shields.io/badge/Qiskit-2.6.2-purple.svg)](https://qiskit.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Quantum scheduling of Reconfigurable Intelligent Surface (RIS) reflector configurations for 6G network infrastructure.
Schedules which reflector pattern is active in each time slot, and which users it serves, so that base-station transmit energy + switching overhead ($\mu$) + dropped-user penalty ($O$) is minimised.
Solved with QAOA (Qiskit 2.6, qiskit-optimization 0.7, Aer) and certified against three exact classical solvers.
Full-stack architecture: FastAPI backend with live SSE streaming, React 19 + GSAP + Lenis interactive dashboard.

---

## Deliverables & Quick Navigation

- **Written Report (Challenge Steps 01–06):** [REPORT.md](REPORT.md) / [docs/REPORT.md](docs/REPORT.md)
- **Architecture Diagram:** [docs/architecture.svg](docs/architecture.svg)
- **3-Minute Video Pitch Script & Storyboard:** [docs/VIDEO_SCRIPT.md](docs/VIDEO_SCRIPT.md)
- **System Architecture & Detailed Plan:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **One-Command Standalone Reproduction:** `python reproduce.py` (runs without FastAPI, Node, or LM Studio)

---

## One-Command Reproduction (Stand-Alone)

Run the full benchmark, exact solvers, simulated annealing, QAOA, SNR checks, contract router, mobility event lifecycle, and generate summary plots in ~20 seconds:

```bash
# Clone the repository
git clone https://github.com/SA-Naqvi/QRIS.git
cd QRIS

# (Optional: create and activate virtual environment)
python -m venv .venv
# Windows:
.\.venv\Scripts\activate
# Linux/macOS:
# source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run one-command reproduction (~20 seconds, outputs results/reproduce_summary.png):
python reproduce.py

# Run all 18 automated unit and workflow tests:
python -m pytest backend/tests
```

---

## Key Findings & Rigorous Benchmarks

| Metric | Scheduled RIS (Q-RIS) | Single-Pattern Baseline | Difference / Lift | Defensibility & Verification |
|---|---|---|---|---|
| **Transmit Energy** | **2.78 mJ** | **6.69 mJ** | **-58.5% Energy** | Validated across 3 exact solvers (Brute-Force, NumPy, CPLEX) |
| **Airtime Latency** | 2 ms (2 slots) | 1 ms (1 slot) | +1 ms airtime | Disclosed physical trade-off |
| **$\mu$ Reconfig Break-Even** | Win: $\mu \le 0.14$ ($4.0\text{ mJ}$) | Win: $\mu \ge 0.16$ ($5.1\text{ mJ}$) | Threshold: **$4.0\text{ mJ}$** | Continuous sweep over $\mu \in [0.00, 0.40]$ |
| **Unfiltered Family (1,200 runs)** | **73.8% Win Rate** | 26.2% Win Rate | **33.8% Median Saving** | Scanned 1,200 random Rayleigh/Rician channels |
| **Per-Shot Quantum Concentration** | **$0.239\%$** (QAOA $p=2$ CVaR) | $0.0122\%$ ($1/8192$) | **$16.4\times$ to $48\times$ Lift** | True quantum sampling advantage over random search |
| **Valid State Probability** | **$9.43\% - 23.4\%$** | $1.23\%$ (Uniform random) | **$9.0\times$ to $19\times$ Lift** | Certified penalty rule: $O \ge 1.439$ guarantees 0 invalid states |
| **Zero-Shot Angle Transfer** | **10 / 10 Optimal (100%)** | 0 online training shots | **13.5 ms execution** | Angles trained on seed 1 transferred to 10 unseen channels |
| **Classical MILP Boundary** | Solved in **10.9 ms** at $K=100$ | 403 qubits / 900 ZZ gates | HiGHS linear solver | Quantum advantage enters when multi-user non-linear interference is modeled |
| **IBM FakeSherbrooke Transpile** | 45 native `ecr` gates | $99.22\%$ gate fidelity | $\approx 64\% - 70\%$ est. fidelity | Matches Aer thermal/depolarizing noise degradation ($0.668$) |

---

## Network-Control Workflow Architecture

Q-RIS integrates into existing 6G network control pipelines as a swappable, verified scheduler:

```
app requests -> required SNR -> channel state -> codebook -> SCHEDULER -> verify -> RIS controller -> explain/log
 (existing)     (existing)     (existing)     (classical)   (quantum   (built)   (agentic,       (LLM, built)
                                                             subpart)            existing)
```

1. **Versioned Decision Contract** ([`backend/qris/contract.py`](backend/qris/contract.py)): Schema v1.0.0 defines strictly typed JSON input/output schemas for wireless operators.
2. **Dynamic Solver Router** ([`backend/qris/router.py`](backend/qris/router.py)):
   - $\le 15$ qubits: Zero-shot transferred QAOA.
   - $> 15$ qubits: Scaled HiGHS MILP (`scipy.optimize.milp`).
   - Fallback: Classical greedy heuristic on timeout or unfeasible states.
3. **Automated Codebook Generator** ([`backend/qris/codebook.py`](backend/qris/codebook.py)): Dynamic Adam gradient ascent synthesizing specialist, pairwise, and compromise beam-steering configurations.
4. **Dynamic Mobility Event Lifecycle** ([`backend/qris/events.py`](backend/qris/events.py)): Simulates user arrivals across consecutive frames (Frame 0: 3 users $\to$ Frame 1: 4 users $\to$ Frame 2: 5 users).
5. **Agentic Tool Wrapper** ([`backend/qris/agent_tool.py`](backend/qris/agent_tool.py)): OpenAI / LangGraph tool specification (`schedule_ris_network_tool`) enabling conversational agents to command the RIS array.
6. **Operator Audit Trail** ([`backend/qris/audit.py`](backend/qris/audit.py)): Logs solver identity, execution runtime, energy metrics, and independent SNR verification to `results/audit_log.jsonl`.

---

## Run the Full Full-Stack Interactive App

A production pre-compiled bundle is included in `frontend/dist`—no Node.js or npm installation is required to run on a fresh clone!

### Windows (One-Click)
```powershell
# Set up Python virtual environment and run:
.\run.ps1
```
Open **`http://localhost:8000`** in your browser.

### Manual / Cross-Platform
```bash
# Start backend API (serves static UI automatically):
python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

### UI Features:
- `#/` **Landing Overview**: Interactive 16×8 RIS tile phase visualizer, animated scroll-driven frame narrative, headline metric cards.
- `#/showcase` **Deep Evidence & Charts**: 5 publication-grade SVG charts (Budget curve, CVaR 20-seed error bars, 1,200 unfiltered instance distribution, zero-shot angle transfer, and MILP scaling boundary).
- `#/demo` **Live Workbench**: Real-time SSE streaming of QAOA COBYLA convergence, interactive $\mu$ sensitivity slider with $\le 4.0\text{ mJ}$ break-even alert, independent ground-truth physical SNR verifier, and local LLM explanation briefings.

---

## Directory Layout

```
.
├── backend/
│   ├── app.py                     # FastAPI application (SSE streaming, REST endpoints)
│   ├── qris/
│   │   ├── ris_core.py            # 6G Channel model & non-convex Adam phase optimizer
│   │   ├── qubo.py                # QuadraticProgram formulation & penalty scaling theorem
│   │   ├── classical.py           # Exact (Brute-Force, NumPy, CPLEX), SA & Greedy baselines
│   │   ├── quantum.py             # QAOA (Qiskit 2.6, Aer, CVaR aggregation, FakeSherbrooke)
│   │   ├── contract.py            # Versioned decision contract v1.0.0
│   │   ├── router.py              # Dynamic solver router (Transferred QAOA / MILP / Greedy)
│   │   ├── codebook.py            # Automated multi-user phase codebook generator
│   │   ├── events.py              # Event-driven mobility rescheduling lifecycle
│   │   ├── agent_tool.py          # LangGraph / OpenAI function-calling tool wrapper
│   │   ├── audit.py               # Persistent audit logging store
│   │   └── explain.py             # Local LLM explanation briefing (LM Studio / template)
│   └── tests/                     # 18 automated unit and workflow tests
├── frontend/
│   ├── src/                       # React 19 + TypeScript + Tailwind CSS UI
│   │   ├── charts.tsx             # 5 publication-grade SVG analytical charts
│   │   ├── sections/              # Interactive story components
│   │   └── pages/                 # Landing, Showcase, and Demo Workbench pages
│   └── dist/                      # Pre-compiled static assets (tracked in git)
├── docs/
│   ├── REPORT.md                  # Comprehensive challenge report (Steps 01–06)
│   ├── VIDEO_SCRIPT.md            # 3-Minute video script and storyboard
│   ├── architecture.svg           # Drawn SVG system architecture diagram
│   └── ARCHITECTURE.md            # In-depth architectural design log
├── results/                       # Cached benchmarks, evaluation logs, and plots
├── reproduce.py                   # Standalone one-command reproduction script
├── requirements.txt               # Python package dependencies
├── run.ps1                        # Windows launch script
└── README.md
```

---

## Citation & License

Developed for the **Quantum Optimization Challenge (Energy & Smart Infrastructure)**.  
Released under the [MIT License](LICENSE).
