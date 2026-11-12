"""Run every experiment and cache results/*.json (plan §7-§8). `python -m qris.evaluate [--quick]`."""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
from qiskit_optimization.algorithms import MinimumEigenOptimizer
from qiskit_optimization.minimum_eigensolvers import NumPyMinimumEigensolver

from . import classical as C
from .instance import ROOT, Instance
from .qubo import MJ_PER_CAP, build_problem, choose_penalty, decode, energies, penalised_qubo
from .quantum import noisy_vs_ideal, qaoa_circuit_facts, run_qaoa

RESULTS = ROOT / "results"


def jsonable(o):
    if isinstance(o, dict):
        return {str(k): jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return jsonable(o.tolist())
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


def landscape(pb, bf, nbins=40):
    """Energy histogram of ALL valid states + position of the optimum (for the 'where QAOA lands' chart)."""
    Ev = bf["E"][bf["valid"]]
    Ea = bf["E"]
    return {"valid_E": np.sort(Ev).tolist(), "n_states": int(len(Ea)), "n_valid": int(bf["valid"].sum()),
            "e_min": float(Ea.min()), "e_max": float(Ea.max()), "e_opt": bf["e_opt"], "e_worst_valid": bf["e_worst_valid"]}


def mu_sweep(inst: Instance, O=1.5):
    rows = []
    for mu in np.round(np.arange(0.0, 0.62, 0.04), 3):
        pb = build_problem(inst, float(mu), O)
        opt = C.open_set_enumeration(pb)
        sh = C.shared_config(pb)
        rows.append({"mu": float(mu), "slots": opt["n_slots"], "energy_mJ": opt["energy_mJ"], "cost": opt["cost"],
                     "dropped": opt["dropped"], "active": opt["active"], "shared_cost": sh["cost"],
                     "shared_energy_mJ": sh["energy_mJ"]})
    return rows


def evaluate_instance(name: str, seeds: int, reps_list, quick=False, mu: float | None = None):
    inst = Instance.load(name)
    mu = inst.meta.get("mu_default", 0.1) if mu is None else mu
    pb, scale = choose_penalty(inst, mu)
    bf = C.brute_force(pb)
    opt = C.open_set_enumeration(pb)
    greedy = C.greedy(pb)
    shared = C.shared_config(pb)
    repo = C.repo_baseline(pb)
    # NumPyMinimumEigensolver through the same Qiskit optimiser -> exact reference inside Qiskit
    t0 = time.perf_counter()
    exact_q = MinimumEigenOptimizer(NumPyMinimumEigensolver(), penalty=pb.A).solve(pb.qp)
    exact_sched = decode(pb, np.array(exact_q.x))
    exact_sched["time_s"] = time.perf_counter() - t0
    bf_sched = decode(pb, bf["best_x"])
    bf_sched["time_s"] = bf["time_s"]

    runs = []
    for reps in reps_list:
        for cvar in (None, 0.05):
            for seed in range(seeds):
                r = run_qaoa(pb, bf, reps=reps, cvar=cvar, seed=seed, shots=1024, maxiter=60 if quick else 150)
                rnd = C.random_equal_budget(pb, bf, r["shot_budget"], seed)
                r["random"] = rnd
                runs.append(r)
                print(f"  {name} p={reps} cvar={cvar} seed={seed}: gap={r['best_valid']['gap'] if r['best_valid'] else None} "
                      f"P(valid)={r['p_valid']:.3f} P(opt)={r['p_optimal']:.4f} nfev={r['nfev']} {r['wall_s']:.1f}s", flush=True)

    summary = {}
    for reps in reps_list:
        for cvar in (None, 0.05):
            sel = [r for r in runs if r["reps"] == reps and r["cvar"] == cvar]
            gaps = [r["best_valid"]["gap"] if r["best_valid"] else 1.0 for r in sel]
            summary[f"p{reps}_{'cvar' if cvar else 'mean'}"] = {
                "reps": reps, "cvar": cvar, "gaps": gaps, "median_gap": float(np.median(gaps)),
                "found_optimum": int(sum(r["found_optimum"] for r in sel)), "n": len(sel),
                "mean_p_valid": float(np.mean([r["p_valid"] for r in sel])),
                "mean_p_optimal": float(np.mean([r["p_optimal"] for r in sel])),
                "mean_nfev": float(np.mean([r["nfev"] for r in sel])),
                "mean_budget": float(np.mean([r["shot_budget"] for r in sel])),
                "mean_wall_s": float(np.mean([r["wall_s"] for r in sel])),
                "random_gaps": [r["random"]["gap"] if r["random"]["gap"] is not None else 1.0 for r in sel],
                "random_found_optimum": int(sum(r["random"]["found_optimum"] for r in sel)),
                "random_p_valid": float(np.mean([r["random"]["p_valid"] for r in sel])),
            }
    # representative run for the app: lowest gap, highest P(optimal), p=2 CVaR if present
    cand = [r for r in runs if r["cvar"] == 0.05] or runs
    rep_run = sorted(cand, key=lambda r: ((r["best_valid"]["gap"] if r["best_valid"] else 9), -r["p_optimal"]))[0]

    out = {
        "name": name, "mu": mu, "O": pb.O, "A": pb.A, "B": pb.B, "penalty_scale": scale, "n_qubits": pb.n,
        "brute_force": {k: v for k, v in bf.items() if k in ("e_opt", "e_worst_valid", "n_valid", "all_minima_valid", "time_s")},
        "landscape": landscape(pb, bf),
        "baselines": {"brute_force": bf_sched, "numpy_exact": exact_sched, "enumeration": opt, "greedy": greedy,
                      "shared_config": shared, "repo_single_vector": repo},
        "qaoa_runs": runs, "qaoa_summary": summary, "representative": rep_run,
        "circuit": qaoa_circuit_facts(pb),
        "mu_sweep": mu_sweep(inst),
        "mj_per_cap": MJ_PER_CAP,
    }
    # noisy run: same optimised angles, tiny only (plan experiment 5)
    if name == "tiny":
        try:
            out["noisy"] = noisy_vs_ideal(pb, bf, rep_run["theta"], rep_run["reps"])
        except Exception as ex:  # never let the optional experiment kill the batch
            out["noisy"] = {"error": repr(ex)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    plan = {"tiny": (3 if a.quick else 5, (1, 2)), "main": (2 if a.quick else 5, (1, 2) if a.quick else (1, 2, 3))}
    for name, (seeds, reps) in plan.items():
        if a.only and a.only != name:
            continue
        t0 = time.perf_counter()
        res = evaluate_instance(name, seeds, reps, quick=a.quick)
        res["eval_wall_s"] = time.perf_counter() - t0
        (RESULTS / f"eval_{name}.json").write_text(json.dumps(jsonable(res)))
        print(f"{name}: done in {res['eval_wall_s']:.0f}s", flush=True)


if __name__ == "__main__":
    main()
