"""QAOA via qiskit-optimization 0.7 (library path, plan §6.3) + circuit facts + noisy sampling."""
from __future__ import annotations

import time
from typing import Callable

import numpy as np
from qiskit.circuit.library import QAOAAnsatz
from qiskit.transpiler import generate_preset_pass_manager
from qiskit_aer import AerSimulator
from qiskit_aer.primitives import SamplerV2
from qiskit_optimization.algorithms import MinimumEigenOptimizer
from qiskit_optimization.converters import QuadraticProgramToQubo
from qiskit_optimization.minimum_eigensolvers import QAOA
from qiskit_optimization.optimizers import COBYLA

from .qubo import Problem, decode, penalised_qubo, validity


def run_qaoa(pb: Problem, bf: dict, reps: int = 2, cvar: float | None = 0.05, seed: int = 7,
             shots: int = 1024, maxiter: int = 150, x0: np.ndarray | None = None,
             on_eval: Callable[[int, float, np.ndarray], None] | None = None) -> dict:
    """Train + sample QAOA on the penalised QUBO. `bf` is the brute-force result for scoring."""
    history: list[tuple[int, float]] = []
    t0 = time.perf_counter()
    sampler = SamplerV2(seed=seed, default_shots=shots)
    pm = generate_preset_pass_manager(optimization_level=1, backend=AerSimulator())
    if x0 is None:
        x0 = np.random.default_rng(seed).uniform(0, np.pi, 2 * reps)

    def cb(n, params, value, meta):
        history.append((int(n), float(np.real(value))))
        if on_eval:
            on_eval(int(n), float(np.real(value)), np.asarray(params))

    qaoa = QAOA(sampler=sampler, optimizer=COBYLA(maxiter=maxiter), reps=reps, aggregation=cvar,
                initial_point=x0, pass_manager=pm, callback=cb)
    res = MinimumEigenOptimizer(qaoa, penalty=pb.A).solve(pb.qp)
    wall = time.perf_counter() - t0
    nfev = len(history)
    budget = (nfev + 1) * shots  # every evaluation + the final sampling pass

    # --- score every sampled bitstring with OUR validity check (Qiskit only knows declared constraints)
    X = np.array([s.x for s in res.samples], dtype=np.int8)
    prob = np.array([s.probability for s in res.samples], dtype=float)
    prob = prob / prob.sum()
    valid = validity(pb, X)
    # penalised energy is what QAOA actually minimised
    from .qubo import energies
    E = energies(penalised_qubo(pb), X)
    cost0 = energies(pb.qp, X)
    e_opt = bf["e_opt"]
    opt_mask = E <= e_opt + 1e-9
    order = np.argsort(-prob)
    top = []
    for i in order[:24]:
        d = decode(pb, X[i])
        top.append({"bits": "".join(map(str, X[i].tolist())), "prob": float(prob[i]), "energy": float(E[i]),
                    "cost": float(cost0[i]), "valid": bool(valid[i]), "optimal": bool(opt_mask[i]),
                    "slots": d["active"], "dropped": d["dropped"]})
    best_valid_i = int(np.argmin(np.where(valid, E, np.inf))) if valid.any() else None
    span = max(bf["e_worst_valid"] - e_opt, 1e-12)
    rank_opt = None
    if opt_mask.any():
        rank_opt = int(np.where(order == np.where(opt_mask)[0][0])[0][0]) + 1
    best = None
    if best_valid_i is not None:
        best = decode(pb, X[best_valid_i])
        best["gap"] = float((E[best_valid_i] - e_opt) / span)
        best["rel_gap"] = float((E[best_valid_i] - e_opt) / max(e_opt, 1e-12))
        from .qubo import MJ_PER_CAP
        best["gap_mJ"] = float((E[best_valid_i] - e_opt) * MJ_PER_CAP)
        best["bits"] = "".join(map(str, X[best_valid_i].tolist()))
    return {
        "reps": reps, "cvar": cvar, "seed": seed, "shots": shots, "maxiter": maxiter,
        "nfev": nfev, "shot_budget": int(budget), "wall_s": wall,
        "history": history, "theta": [float(v) for v in res.min_eigen_solver_result.optimal_point]
        if hasattr(res, "min_eigen_solver_result") and res.min_eigen_solver_result is not None else None,
        "p_valid": float(prob[valid].sum()), "p_optimal": float(prob[opt_mask].sum()),
        "rank_of_optimum": rank_opt, "found_optimum": bool(opt_mask.any()),
        "n_distinct": int(len(X)), "top": top, "best_valid": best,
        "returned": decode(pb, np.array(res.x)),
    }


def qaoa_circuit_facts(pb: Problem, reps_list=(1, 2, 3)) -> dict:
    """Qubits / Pauli terms / depth / 2q gates (library circuit decomposed twice, plan §6.4)."""
    qubo = penalised_qubo(pb)
    H, offset = qubo.to_ising()
    out = {"n_qubits": int(H.num_qubits), "n_pauli_terms": int(len(H)),
           "n_zz_terms": int(sum(1 for p in H.paulis if p.to_label().count("Z") == 2)), "offset": float(offset), "layers": []}
    for p in reps_list:
        ans = QAOAAnsatz(cost_operator=H, reps=p).decompose(reps=2)
        ops = {k: int(v) for k, v in ans.count_ops().items()}
        out["layers"].append({"p": p, "depth": int(ans.depth()), "ops": ops,
                              "two_qubit": int(sum(v for k, v in ops.items() if k in ("rzz", "cx", "cz", "ecr")))})
    return out


def ising(pb: Problem):
    return penalised_qubo(pb).to_ising()


def circuit_for_drawing(pb: Problem, reps: int = 1):
    """Return the standard QAOA ansatz (one level of decomposition) as an OpenQASM-free summary of layers."""
    H, _ = ising(pb)
    ans = QAOAAnsatz(cost_operator=H, reps=reps)
    return ans, H


def noisy_vs_ideal(pb: Problem, bf: dict, theta: list[float], reps: int, shots: int = 8192, seed: int = 7,
                   backend_name: str = "FakeSherbrooke") -> dict:
    """Sample the SAME optimised angles ideally and with a fake-backend noise model; hardware transpile counts."""
    from qiskit_ibm_runtime import fake_provider as fp
    fake = getattr(fp, backend_name)()
    H, _ = ising(pb)
    ans = QAOAAnsatz(cost_operator=H, reps=reps)
    qc = ans.assign_parameters(list(theta))
    qc.measure_all()

    def run(backend, seed_):
        pm = generate_preset_pass_manager(optimization_level=1, backend=backend, seed_transpiler=seed_)
        tqc = pm.run(qc)
        counts = SamplerV2.from_backend(backend, default_shots=shots, seed=seed_).run([tqc]).result()[0].data.meas.get_counts() \
            if hasattr(SamplerV2, "from_backend") else None
        if counts is None:
            counts = backend.run(tqc, shots=shots, seed_simulator=seed_).result().get_counts()
        return tqc, counts

    ideal_backend = AerSimulator()
    noisy_backend = AerSimulator.from_backend(fake)
    _, c_ideal = run(ideal_backend, seed)
    t_noisy, c_noisy = run(noisy_backend, seed)

    def summarise(counts):
        n = pb.n
        tot = sum(counts.values())
        bits = []
        probs = []
        for key, v in counts.items():
            k = key.replace(" ", "")[::-1]  # Qiskit little-endian: rightmost char is qubit 0 -> reverse
            bits.append([int(ch) for ch in k[:n]])
            probs.append(v / tot)
        X = np.array(bits, dtype=np.int8)
        pr = np.array(probs)
        valid = validity(pb, X)
        from .qubo import energies
        E = energies(penalised_qubo(pb), X)
        opt = E <= bf["e_opt"] + 1e-9
        return {"p_valid": float(pr[valid].sum()), "p_optimal": float(pr[opt].sum())}

    ops = {k: int(v) for k, v in t_noisy.count_ops().items()}
    return {"backend": backend_name, "ideal": summarise(c_ideal), "noisy": summarise(c_noisy),
            "transpiled_depth": int(t_noisy.depth()), "transpiled_ops": ops,
            "two_qubit_after_routing": int(sum(v for k, v in ops.items() if k in ("ecr", "cx", "cz", "rzz")))}
