# Q-RIS: Energy-Aware Scheduling of Reconfigurable Intelligent Surfaces in 6G Infrastructure

*The full formal hackathon report covering Brief Steps 01–06 (Identify, Formulate, Justify, Implement, Evaluate, Reflect) is located in [docs/REPORT.md](docs/REPORT.md).*

### Quick Navigation
- **Architecture Diagram:** [docs/architecture.svg](docs/architecture.svg)
- **3-Minute Video Pitch Script & Storyboard:** [docs/VIDEO_SCRIPT.md](docs/VIDEO_SCRIPT.md)
- **Architecture & System Reference:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)
- **One-Command Reproduction:** Run `python reproduce.py` at repo root.
- **Test Suite:** Run `pytest backend/tests` (12 tests passing).

---

## Key Findings At A Glance

1. **$-58.5\%$ Transmit Energy:** 2-slot scheduled RIS consumes **2.78 mJ** vs. **6.69 mJ** for the single-shared-vector baseline (at the cost of 2 ms airtime vs. 1 ms).
2. **Break-Even Switching Overhead:** Scheduling wins whenever an RIS reconfiguration switch costs less than **$\approx 4.0\text{ mJ}$** ($\mu \le 0.14$).
3. **Unfiltered Family Validation (1,200 Instances):** Scheduling beats the repo baseline in **73.8%** of instances with a **median saving of 33.8%** (and 53.4% median saving when beating the best single codebook pattern).
4. **Quantum Concentration Lift:** QAOA achieves a **$16.4\times$ per-shot lift** in finding the global optimum over uniform random guessing, and a **$9.0\times$ lift in valid state probability**.
5. **Zero-Shot Angle Transfer:** Angles trained once offline discover the exact optimum on **10 / 10 unseen random channel realizations** with **zero online training shots** in **13.5 ms**.
6. **Hardware Feasibility:** Transpiling to IBM's 127-qubit `FakeSherbrooke` requires 45 ECR gates, yielding an expected circuit fidelity of $\approx 64\% - 70\%$, matching observed Aer noise degradation ($2.26\% / 3.38\% = 0.67$).

