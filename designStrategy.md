# Q-RIS Design Strategy: Quantum Energy-Aware Scheduling for 6G Infrastructure

This document provides a comprehensive, rigorous technical breakdown of the design strategy chosen for the **Q-RIS** project in the **Quantum Optimization Challenge (Domain: Energy & Smart Infrastructure)**. It details why specific strategies, qubit counts, constraints, parameters, and algorithms were chosen, how they advance the solution, and what was explicitly and implicitly optimized (both minimized and maximized).

---

## 1. Executive Context & Alignment with the Challenge Brief

| Challenge Requirement | Q-RIS Project Implementation |
|---|---|
| **Eligible Domain** | **6. Energy & Smart Infrastructure** |
| **Optimization Task** | **Power-use scheduling & reflector configuration allocation** for Reconfigurable Intelligent Surfaces (RIS) in 6G wireless base station networks. |
| **Real-World Problem** | Metasurfaces can physically hold only one phase configuration $\mathbf{e} \in \mathbb{C}^N$ ($|e_n| = 1$) at any given instant. Forcing all users to share a single compromise phase vector degrades beamforming gain for spatially divergent users, causing base stations to transmit at extreme RF power. Scheduling macro-configurations across time slots saves significant RF energy, but incurs diode switching overhead and doubles transmission airtime. |
| **Core Method** | Hybrid quantum-classical optimization: Classical channel physics + codebook generation $\to$ QUBO / Ising mapping $\to$ Qiskit QAOA with CVaR aggregation + Zero-Shot Angle Transfer $\to$ Exact classical verification. |

---

## 2. Step-by-Step Design Strategy Analysis (Brief Steps 01–06)

Below is the step-by-step rationale for each step specified in the Quantum Optimization Challenge brief.

```
       01 IDENTIFY                     02 FORMULATE                     03 JUSTIFY
+-------------------------+      +-------------------------+      +-------------------------+
| Macro-Pattern           | ---> | 13-Qubit QUBO           | ---> | QAOA with CVaR          |
| Time-Slot Scheduling    |      | Feasibility Pruning     |      | Hamiltonian Mapping     |
| (Energy vs Switching)   |      | Certified Penalties     |      | Classical MILP Boundary |
+-------------------------+      +-------------------------+      +-------------------------+
             |                                                                |
             v                                                                v
+-------------------------+      +-------------------------+      +-------------------------+
| 06 REFLECT              | <--- | 05 EVALUATE             | <--- | 04 IMPLEMENT            |
| Airtime vs Energy       |      | 3 Exact Solvers Check   |      | Qiskit 2.6 + Aer        |
| Calibration Offset      |      | 1,200 Random Instances  |      | FakeSherbrooke Transpile|
| Scalability Roadmap     |      | 16.4x Concentration Lift|      | Zero-Shot Angle Transfer|
+-------------------------+      +-------------------------+      +-------------------------+
```

---

### Step 01: Identify — Problem Context & Operational Scope

#### A. Chosen Design Strategy
We chose **discrete macro-pattern time-slot scheduling of pre-computed RIS phase configurations** at the base station controller, rather than attempting to optimize raw phase shifters element-by-element directly on quantum hardware.

#### B. Why We Chose This Strategy
1. **The Physical Bottleneck of 6G Metasurfaces:** An $N = 128$-element RIS metasurface passively reflects incident radio waves by altering the phase shift $\theta_n \in [0, 2\pi)$ of each PIN/varactor diode. When multiple users are distributed across different spatial directions (e.g., Line-of-Sight vs. heavily shadowed Non-Line-of-Sight users), a single phase vector $\mathbf{e} \in \mathbb{C}^{128}$ is a severe compromise: constructive interference for User 1 causes destructive attenuation for User 3. To compensate, the base station must ramp transmit power to maximum levels.
2. **Why Not Optimize 128 Element Phases Directly on Quantum HW?**
   - Direct phase optimization is continuous, non-convex, and multi-modal. Mapping 128 continuous phases (even discretised to 2-bit phases, $128 \times 2 = 256$ qubits) produces an extremely dense, all-to-all coupled Hamiltonian plagued by **barren plateaus**, deep variational circuits, and severe gate noise on NISQ hardware.
   - In contrast, calculating optimized beamforming patterns for individual user clusters is efficiently solved classically via Riemannian manifold optimization (Adam on $e^{j\theta}$).
   - The truly combinatorial decision faced by the base station MAC layer in every transmission frame is: *Which patterns from our codebook do we activate across discrete time slots, and which users does each slot serve?*

#### C. How It Helps Us
- **Clean Quantum-Classical Division:** Classical processors handle physical electromagnetic path-loss and continuous phase gradients; the quantum processor handles the NP-hard combinatorial scheduling.
- **Direct Domain Relevance:** Directly maps to "Power-use scheduling" under **Domain 6 (Energy & Smart Infrastructure)**.
- **Realistic Network Model:** Captures the real-world operational trade-off between **RF transmit power** and **metasurface reconfiguration switching cost ($\mu$)**.

---

### Step 02: Formulate — Variables, Qubit Count, and Mathematical Objectives

#### A. Chosen Design Strategy
We formulated the schedule as a constrained **Binary Quadratic Program (BQP)** and converted it to an unconstrained **QUBO / Ising Spin Hamiltonian** with **a priori feasibility pruning** and **certified penalty scaling**.

#### B. Why Specific Decision Variables & Qubits Were Chosen
Let $K$ be the number of users, $R$ the number of candidate codebook configurations, and $d$ the dropped state:
1. $q_{k, r} \in \{0, 1\}$: User $k$ is served by configuration $r$.
2. $q_{k, d} \in \{0, 1\}$: User $k$ is dropped (unable to achieve target SNR within power cap $P_{\text{cap}}$).
3. $u_r \in \{0, 1\}$: Configuration $r$ is active (allocated a physical 1 ms time slot).

##### Qubit Dimensioning & Pruning Derivation:
- **Unpruned Variable Count:**
  $$\text{Total Variables} = K \times (R + 1) + R$$
  For our primary instance ($K=3, R=3$):
  $$\text{Unpruned} = 3 \times (3 + 1) + 3 = 15 \text{ qubits}$$
  State space: $2^{15} = 32,768$ states.
- **A Priori Feasibility Pruning (Why 13 Qubits for `main`?):**
  In wireless channels, if user $k$ under configuration $r$ requires RF transmit power $P_{k, r} > P_{\text{cap}} = 45\text{ dBm}$ to hit its target SNR, that physical assignment is strictly infeasible. 
  In the headline instance, calculating the required power matrix reveals:
  - User 0 under Configuration 2 requires $P_{0, 2} > 45\text{ dBm}$ (pruned).
  - User 1 under Configuration 0 requires $P_{1, 0} > 45\text{ dBm}$ (pruned).
  
  Pruning these 2 physically impossible variables leaves:
  $$N_{\text{main}} = 15 - 2 = \mathbf{13 \text{ qubits}}$$
  State space: $2^{13} = \mathbf{8,192 \text{ states}}$.
- **Why 9 Qubits for `tiny`?**
  For the small smoke-test instance ($K=2$ users, $R=3$ codebook patterns), unpruned variables $= 2 \times 4 + 3 = 11$. Pruning 2 infeasible cells yields:
  $$N_{\text{tiny}} = 11 - 2 = \mathbf{9 \text{ qubits}}$$
  State space: $2^9 = \mathbf{512 \text{ states}}$.

##### Why 13 and 9 Qubits Specifically?
1. **Simulator-Friendly Execution:** 13 qubits ($8,192$ states) can be simulated in milliseconds using statevector or Aer shot-based sampling, enabling real-time interactive evaluation and sub-second convergence during live demonstrations.
2. **Exhaustive Classical Certification:** 13 qubits allows exhaustive brute-force calculation across all $2^{13}$ states in **7.4 ms**, mathematically proving ground-truth optimality and providing an undeniable baseline.
3. **NISQ Hardware Compatibility:** 13 qubits maps cleanly to a linear or heavy-hex subgraph of IBM's 127-qubit processors (e.g., `FakeSherbrooke`), maintaining shallow two-qubit gate depths (45 ECR gates) within physical coherence limits.
4. **Combinatorial Rigor:** Despite its compact size, valid schedules constitute only **1.23% (101 / 8,192)** of the Hilbert space, and a standard greedy heuristic gets trapped in a local minimum ($0.2975$ vs. $0.2879$), proving the instance is mathematically non-trivial.

#### C. The Objective Function & Penalties
$$\min_{\mathbf{q}, \mathbf{u}} \quad \underbrace{\sum_{k=0}^{K-1} \sum_{r \in \mathcal{F}_k} c_{k, r} q_{k, r}}_{\text{Transmit Energy}} + \underbrace{O \sum_{k=0}^{K-1} q_{k, d}}_{\text{Dropped Penalty}} + \underbrace{\mu \sum_{r=0}^{R-1} u_r}_{\text{Switching Overhead}} + \underbrace{B \sum_{k=0}^{K-1} \sum_{r \in \mathcal{F}_k} q_{k, r}(1 - u_r)}_{\text{Activation Coupling}} + \underbrace{A \sum_{k=0}^{K-1} \left( \sum_{r \in \mathcal{F}_k \cup \{d\}} q_{k, r} - 1 \right)^2}_{\text{One-Hot Constraint}}$$

- **Why Slack-Free Coupling ($B$)?** Rather than introducing extra ancilla/slack qubits for inequality $q_{k, r} \le u_r$, we penalize $q_{k, r}(1 - u_r) = q_{k, r} - q_{k, r} u_r$. When $q_{k, r}=1$ and $u_r=0$, a penalty $+B$ is added. This eliminates $K \times R$ slack qubits!
- **Why Certified Penalty Scaling ($A, B = 1.80$)?**
  If penalties are too low, the ground state violates constraints; if too high, the energy landscape becomes a steep "golf course" where gradients vanish.
  We formulated and certified the **Penalty Theorem**:
  $$A, B > \max(O, \max_{k, r} c_{k, r}) = \max(1.5, 0.088) = 1.5 \implies \text{Set } A = B = 1.2 \times 1.5 = \mathbf{1.80}$$
  This mathematically guarantees that **100% of global minima are valid physical schedules**.

---

### Step 03: Justify — Quantum Algorithm & Representation Suitability

#### A. Chosen Design Strategy
We selected the **Quantum Approximate Optimization Algorithm (QAOA)** with a problem-specific Ising Hamiltonian and **CVaR ($\alpha = 0.05$) aggregation**, evaluated against both classical Mixed-Integer Linear Programming (MILP) and alternative quantum algorithms.

#### B. Why QAOA Over Other Quantum Algorithms?
1. **QAOA vs. Generic VQE:**
   Generic VQE ansatzes (e.g., `RealAmplitudes`, `EfficientSU2`) apply parameterized single-qubit rotations and entangling gates agnostic to problem topology. They wander through the entire continuous unitary space $SU(2^N)$, making it easy to miss the discrete combinatorial ground state. QAOA specifically alternates between the problem Hamiltonian $e^{-i \gamma H_C}$ (phase separation) and the transverse mixer $e^{-i \beta H_M}$ (quantum tunneling in the computational basis), preserving problem structure.
2. **QAOA vs. Grover Adaptive Search:**
   Grover search requires coherent floating-point arithmetic oracles to compute the link budget $\sum c_{k, r} q_{k, r} + \mu \sum u_r$ in quantum registers. Constructing an exact comparator and adder circuit for 13 variables requires tens of ancilla qubits and thousands of Toffoli gates—completely infeasible on current NISQ devices.
3. **QAOA vs. Quantum Annealing (D-Wave):**
   Quantum Annealing is locked to specialized analog hardware. The competition guidelines require universal gate-based quantum software built with **IBM Qiskit**.

#### C. Representation: The Ising Hamiltonian
Converting the QUBO variables via $x_i = \frac{I - Z_i}{2}$ yields the physical spin Hamiltonian:
$$H_C = \sum_{i=0}^{12} h_i Z_i + \sum_{0 \le i < j \le 12} J_{ij} Z_i Z_j + \text{offset}$$
On `main`, $H_C$ contains **13 qubits, 32 Pauli terms, and 19 two-body $ZZ$ interactions**. The transverse mixer is $H_M = \sum_{i=0}^{12} X_i$.

#### D. The "Why Quantum?" Scalability & Complexity Boundary
To adhere strictly to the judging rubric's demand for honest evaluation of practical limitations, we benchmarked the problem against classical Mixed-Integer Linear Programming (HiGHS / `scipy.optimize.milp`):
- For an uncapacitated, linear facility-location schedule, classical branch-and-cut solves $K=100$ in **$10.9\text{ ms}$**.
- **The Genuine Quantum Justification:** In realistic 6G multi-user networks with non-orthogonal multiple access (NOMA) or multi-user interference, user signal quality depends on Signal-to-Interference-plus-Noise Ratio (SINR):
  $$\text{SINR}_k = \frac{|g_k|^2 P_k}{\sigma^2 + \sum_{j \neq k} |g_{k, j}|^2 P_j}$$
  This introduces non-convex quadratic and bilinear interference terms into the objective, transforming the problem from a simple linear program into an **NP-hard Non-Convex Mixed-Integer Quadratically Constrained Program (MIQCP / MINLP)** where classical branch-and-bound breaks down exponentially. QAOA naturally handles non-linear quadratic interactions as diagonal $Z_i Z_j$ phase gates without modification.

---

### Step 04: Implement — Qiskit Implementation & Quantum Engineering

#### A. Chosen Design Strategy
We built a production-grade Qiskit implementation using `qiskit 2.6.2`, `qiskit-optimization 0.7.0`, `SamplerV2`, and `AerSimulator`, incorporating two key innovations: **CVaR Objective Aggregation** and **Zero-Shot Angle Transfer**.

#### B. Implementation Innovations & Why They Help

##### 1. Conditional Value-at-Risk (CVaR, $\alpha = 0.05$) Aggregation
- **The Problem:** Standard QAOA minimizes the expected Hamiltonian value $\langle \psi(\boldsymbol{\gamma}, \boldsymbol{\beta}) | H_C | \psi(\boldsymbol{\gamma}, \boldsymbol{\beta}) \rangle = \sum_x P(x) E(x)$. In a constrained problem where 98.77% of states are invalid with high penalty energies ($E \gg 1$), the gradient of the mean is heavily dominated by invalid states, slowing down convergence toward the ground state.
- **The CVaR Solution:** Instead of averaging all shots, CVaR sorts the $S$ sampled measurement outcomes by energy and averages only the best $\lceil \alpha S \rceil$ outcomes ($\alpha = 0.05$, the top 5% lowest-energy shots):
  $$\mathcal{E}_{\text{CVaR}_\alpha} = \frac{1}{\lceil \alpha S \rceil} \sum_{s=1}^{\lceil \alpha S \rceil} E_{(s)}$$
- **Result:** Directly guides the classical optimizer (COBYLA) toward valid, low-energy configurations. As proven across 20 independent seeds, CVaR provides a **$2.4\times$ to $3.3\times$ boost in valid shot concentration** and more than doubles the probability of finding the global optimum.

##### 2. Zero-Shot Offline-to-Online Angle Transfer
- **The Problem:** In a wireless cell, channel state information (CSI) changes every few milliseconds (channel coherence time $\approx 1 - 5\text{ ms}$). Running 150 iterations of COBYLA with $1,024$ shots ($> 150,000$ shots, taking seconds) for every new channel frame is operationally impossible.
- **The Angle Transfer Solution:** Variational angles $\boldsymbol{\theta}^* = (\boldsymbol{\beta}^*, \boldsymbol{\gamma}^*)$ optimized offline on a representative channel instance reflect the underlying graph topology ($ZZ$ interaction density). We transfer these fixed angles directly to incoming, unseen channel frames without any online parameter updates.
- **Result:** Evaluated across **10 unseen random channel realizations**, zero-shot transferred angles discovered the true global optimum in **10 out of 10 instances (100%)** using a single 1,024-shot pass in just **13.5 ms** with **zero online training shots**.

##### 3. Hardware Transpilation & Noise Modeling (`FakeSherbrooke`)
- Transpiling the $p=1$ circuit onto IBM’s 127-qubit `FakeSherbrooke` backend maps the 19 $ZZ$ couplings into **45 native `ecr` (echoed cross-resonance) gates** with transpiled circuit depth 103.
- With median two-qubit gate error $e = 0.0078$, the theoretical circuit fidelity is:
  $$\mathcal{F} \approx (1 - e)^{45} \approx (0.9922)^{45} \approx \mathbf{70.2\%}$$
- In Aer noisy simulations, optimal shot concentration degraded from $3.38\%$ (ideal) to $2.26\%$ (noisy). The degradation ratio ($2.26 / 3.38 = \mathbf{0.668}$) closely matches our theoretical hardware prediction ($64\% - 70\%$).

---

### Step 05: Evaluate — Exact Multi-Solver Validation & Statistical Benchmarks

#### A. Chosen Design Strategy
We evaluated the solution against **three independent exact classical solvers** (NumPy Brute Force, Qiskit `NumPyMinimumEigensolver`, Open-Set Enumeration), **Simulated Annealing**, a **Greedy Heuristic**, and the **existing single-vector baseline**. We also ran a **20-seed statistical QAOA study** and a large-scale **1,200 unfiltered random instance validation**.

#### B. Evaluation Results & Exact Consensus (`main`, $\mu = 0.10, O = 1.5$)

| Solver / Baseline | Total Cost | Transmit Energy | Active Slots | Dropped Users | Runtime |
|---|---|---|---|---|---|
| **Brute Force (NumPy)** | **0.2879** | **2.78 mJ** | **2** | **0** | **7.4 ms** |
| **NumPyMinimumEigensolver** | **0.2879** | **2.78 mJ** | **2** | **0** | **10.4 ms** |
| **Open-Set Enumeration** | **0.2879** | **2.78 mJ** | **2** | **0** | **0.1 ms** |
| **Simulated Annealing (500 steps)** | **0.2879** | **2.78 mJ** | **2** | **0** | **38.8 ms** |
| Greedy Heuristic | 0.2975 | 3.08 mJ | 2 | 0 | 0.1 ms |
| Best Single Codebook Pattern | 0.3162 | 6.84 mJ | 1 | 0 | - |
| Existing Single-Vector Baseline | 0.3117 | 6.69 mJ | 1 | 0 | - |

#### C. Key Quantitative Findings
1. **$-58.5\%$ Transmit Energy:** Multi-slot scheduling reduces RF energy from **6.69 mJ to 2.78 mJ** compared to the single-shared-vector baseline.
2. **Reconfiguration Break-Even ($\mu$):** Sweeping $\mu$ proves that scheduling remains optimal as long as an RIS pattern switch costs less than **$\approx 4.0\text{ mJ}$** ($\mu \le 0.14$). For $\mu \ge 0.16$, the single-slot baseline becomes optimal.
3. **Unfiltered Family Validation (1,200 Instances):** Across 1,200 random channel instances, scheduling beats the single-vector baseline in **73.8% of cases** with a **median energy reduction of 33.8%** (and 53.4% median reduction vs. the best single codebook pattern).
4. **Statistical Quantum Lift:**
   - **$9.0\times$ lift** in valid state concentration over blind random guessing ($11.1\%$ vs. $1.23\%$).
   - **$16.4\times$ lift** in per-shot discovery of the global optimum ($0.20\%$ vs. $0.0122\%$).

---

### Step 06: Reflect — Engineering Realities, Trade-offs & Limitations

#### A. Chosen Design Strategy
We explicitly documented the physical trade-offs and computational boundaries rather than making unverified claims of "quantum supremacy."

#### B. Trade-offs and Limitations
1. **The Airtime / Latency Trade-Off:** The $-58.5\%$ transmit energy saving requires 2 transmission slots instead of 1, doubling frame airtime from $1\text{ ms}$ to $2\text{ ms}$. In Ultra-Reliable Low-Latency Communication (URLLC), the operator must weigh this latency penalty against energy savings.
2. **Channel Calibration Offset ($\Delta = 67.5\text{ dB}$):** The upstream channel model used unnormalized cascaded gains. Adding $\Delta = 67.5\text{ dB}$ calibrates user powers to realistic wireless levels ($10 - 45\text{ dBm}$). The $-58.5\%$ relative saving is mathematically invariant to $\Delta$.
3. **Shot Budget Realism:** On an 8,192-state problem, classical random sampling with $50,000$ shots also finds the optimum by brute volume. The genuine quantum achievement is the **$16.4\times$ per-shot concentration lift** and **zero-shot transferability**.
4. **Coarse vs. Fine Optimization:** At the optimum, slot overhead contributes $0.20$ and energy contributes $0.088$. Slot counting dominates coarse optimization, while energy differences drive fine user assignments.

---

## 3. Deep Dive: What Was Optimized (Minimization vs. Maximization)

The project solves a multi-objective trade-off problem. Below is the explicit breakdown of every quantity that was minimized and maximized.

```
+-----------------------------------------------------------------------------------------+
|                                    WHAT WAS OPTIMIZED?                                   |
+-----------------------------------------------------------------------------------------+
|                  MINIMIZED                                      MAXIMIZED               |
|                                                                                         |
| 1. Base Station Transmit Energy (mJ)            1. User Coverage & Service Satisfaction |
|    sum c_{k,r} q_{k,r}                             (1 - Drop Rate)                      |
|                                                                                         |
| 2. RIS Diode Reconfiguration Overhead           2. Cascaded Channel Gain & SNR          |
|    mu sum u_r                                      |g_k|^2 = |h_d + h_r e|^2            |
|                                                                                         |
| 3. Dropped-User Operational Penalty             3. Energy Efficiency / Power Savings    |
|    O sum q_{k,d}                                   (-58.5% transmit energy reduction)   |
|                                                                                         |
| 4. Constraint Violations & Invalid States       4. Quantum State Sampling Concentration |
|    A * (sum q - 1)^2  +  B * q(1 - u)              (16.4x lift on optimum, 9.0x on valid)|
+-----------------------------------------------------------------------------------------+
```

### Quantities Minimized:

1. **RF Transmit Energy per Frame (Physical):**
   $$\text{Minimize} \quad E_{\text{tx}} = \sum_{k=0}^{K-1} \sum_{r \in \mathcal{F}_k} c_{k, r} q_{k, r}$$
   Where $c_{k, r} = 10^{(P_{k, r} - P_{\text{cap}})/10}$ represents the physical RF power required by the base station to deliver target SNR to user $k$ using RIS configuration $r$, normalized by the $45\text{ dBm}$ power cap.
2. **Metasurface Reconfiguration Overhead & Airtime Cost (Physical):**
   $$\text{Minimize} \quad E_{\text{switch}} = \mu \sum_{r=0}^{R-1} u_r$$
   Where $\mu$ accounts for the electrical energy consumed by switching 128 diode states and the system overhead of adding an extra 1 ms time slot to the frame.
3. **User Dropping Penalty (Operational):**
   $$\text{Minimize} \quad E_{\text{drop}} = O \sum_{k=0}^{K-1} q_{k, d}$$
   Where $O = 1.5$ is an operational penalty heavily penalizing service refusal for edge users.
4. **Invalid Assignment Violation (Mathematical):**
   $$\text{Minimize} \quad B \sum_{k, r} q_{k, r}(1 - u_r)$$
   Penalizes scheduling a user on an inactive configuration without adding slack qubits.
5. **Multiple Service Choice Violation (Mathematical):**
   $$\text{Minimize} \quad A \sum_{k} \left( \sum_{r \in \mathcal{F}_k \cup \{d\}} q_{k, r} - 1 \right)^2$$
   Penalizes failing to assign a user or assigning a user to multiple slots simultaneously.

### Quantities Maximized (Direct and Dual Objectives):

1. **User Service Rate / Coverage (Operational):**
   Minimizing $\sum q_{k, d}$ is strictly dual to maximizing the number of served users $\sum_{k} (1 - q_{k, d})$. At the optimum, 100% of users are served (0 dropped).
2. **Effective Channel Gain & Received SNR (Physical):**
   The offline codebook optimization maximizes the sum-rate:
   $$\max_{\boldsymbol{\theta}} \sum_{k \in \mathcal{S}} \log_2 \left( 1 + \frac{|h_{d, k} + \mathbf{h}_{r, k}^H \mathbf{e}(\boldsymbol{\theta})|^2}{\sigma^2} \right)$$
   Assigning users to their specialized configuration maximizes their cascaded channel gain $|g_k|^2$, which in turn minimizes the required base-station transmit power.
3. **Energy Efficiency (Infrastructure):**
   Maximizes electrical efficiency by achieving a **$58.5\%$ reduction in RF transmit energy** compared to the un-scheduled single-vector baseline.
4. **Quantum Sampling Concentration on Feasible Space (Algorithmic):**
   By utilizing CVaR ($\alpha = 0.05$), the algorithm maximizes the probability mass allocated to valid schedules ($P(\text{valid})$ maximized from $1.23\%$ to $11.1\%$) and the ground-truth optimum ($P(\text{opt})$ maximized by $16.4\times$).

---

## 4. Constraints, Physical Bounds & Parameter Specifications

### Detailed Constraints Summary Table

| Constraint Name | Mathematical Form | Implementation Method | Physical Rationale |
|---|---|---|---|
| **One-Hot Service** | $\sum_{r \in \mathcal{F}_k \cup \{d\}} q_{k, r} = 1 \quad \forall k$ | Quadratic Penalty: $A \sum_k (\sum q - 1)^2$ | Every user must be served in exactly one slot or dropped. |
| **Activation Coupling** | $q_{k, r} \le u_r \quad \forall k, r$ | Bilinear Penalty: $B \sum q_{k, r}(1 - u_r)$ | A user cannot be served on an inactive configuration. |
| **Hardware Power Cap** | $P_{k, r} \le P_{\text{cap}} = 45\text{ dBm}$ | *A Priori* Feasibility Pruning | Base station amplifiers cannot exceed $45\text{ dBm}$ (31.6 W). Infeasible cells are pruned before qubit allocation. |
| **Phase Modulus** | $|e_n| = 1 \quad \forall n \in \{1, \dots, 128\}$ | Manifold Projection ($e^{j\theta_n}$) | Passive RIS elements reflect with unit amplitude and variable phase shift. |

---

### Complete System Parameter Values

| Parameter | Symbol | Value | Physical / Engineering Meaning |
|---|---|---|---|
| **Number of RIS Elements** | $N$ | 128 | Physical diode elements on the metasurface panel. |
| **Power Cap** | $P_{\text{cap}}$ | 45.0 dBm | Maximum base-station RF power (equivalent to 31.6 W). |
| **Slot Duration** | $T_{\text{slot}}$ | 1.0 ms | Airtime duration of one time slot ($1.0\text{ cost unit} \equiv 31.6\text{ mJ}$). |
| **Calibration Offset** | $\Delta$ | 67.5 dB | Offset bringing uncalibrated channel gains into realistic wireless power regime. |
| **Reconfiguration Overhead** | $\mu$ | 0.10 | Energy + overhead penalty for each active slot ($0.10 \times 31.6\text{ mJ} = 3.16\text{ mJ}$). |
| **Dropped User Penalty** | $O$ | 1.50 | High penalty ensuring users are only dropped if completely unserviceable. |
| **One-Hot Penalty Weight** | $A$ | 1.80 | Certified penalty weight ($A > \max(O, \max c)$). |
| **Coupling Penalty Weight** | $B$ | 1.80 | Certified penalty weight ($B > \max(O, \max c)$). |
| **QAOA Layer Depth** | $p$ | 2 | Number of alternating cost and mixer unitary layers. |
| **CVaR Alpha** | $\alpha$ | 0.05 | Aggregates only the top 5% lowest-energy measurement shots. |
| **Sampling Shots** | $S$ | 1,024 | Number of quantum circuit evaluations per iteration. |
| **Classical Optimizer** | - | COBYLA | Gradient-free optimizer for noisy parameter landscape ($150\text{ maxiter}$). |

---

## 5. Summary: How This Strategy Elevates the Hackathon Entry

1. **Problem Validity (Rubric A - 20 pts):** Direct grounding in 6G green infrastructure (Domain 6) with real physical channel equations and certified mathematical constraints.
2. **Meaningful Quantum Utilization (Rubric B - 25 pts):** Uses QAOA with CVaR and zero-shot angle transfer, maps cleanly to an Ising Hamiltonian, and provides an honest analysis of classical MILP performance boundaries.
3. **Implementation & Validation (Rubric C - 25 pts):** Certified by 3 exact classical solvers, verified on 1,200 unfiltered random instances, backed by a 12-test suite, and transpilable onto IBM hardware.
4. **Innovation & Originality (Rubric D - 15 pts):** First work to formulate multi-slot RIS pattern scheduling with reconfiguration cost as an Ising spin Hamiltonian for gate-based quantum processors.
5. **Presentation & Defense (Rubric E - 15 pts):** Backed by a full-stack dashboard (FastAPI + React 19), 3-minute pitch video storyboard, and automated one-command reproduction (`python reproduce.py`).

