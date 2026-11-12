"""Classical references: brute force, open-set enumeration, greedy, equal-budget random, shared config."""
from __future__ import annotations

import itertools
import time

import numpy as np

from .qubo import (Problem, all_states, build_problem, decode, energies, penalised_qubo, validity,
                   MJ_PER_CAP)


def _sched_from_assign(pb: Problem, assign: dict, active: list[int]) -> dict:
    """Build the same schedule dict as qubo.decode from {k: r|'d'}."""
    x = np.zeros(pb.n, int)
    for k, r in assign.items():
        x[pb.q_idx[(k, r)]] = 1
    for r in active:
        if r in pb.u_idx:
            x[pb.u_idx[r]] = 1
    return decode(pb, x)


def open_set_enumeration(pb: Problem) -> dict:
    """Exact solution of the ORIGINAL problem (no QUBO): try every subset of active configs."""
    t0 = time.perf_counter()
    inst = pb.inst
    c, feas = inst.c, inst.feas
    best = None
    for m in range(inst.R + 1):
        for S in itertools.combinations(range(inst.R), m):
            cost, assign = pb.mu * len(S), {}
            for k in range(inst.K):
                opts = [(float(c[k, r]), r) for r in S if feas[k, r]]
                ck, rk = min(opts) if opts and min(opts)[0] < pb.O else (pb.O, "d")
                cost += ck
                assign[k] = rk
            if best is None or cost < best[0] - 1e-12:
                best = (cost, assign, list(S))
    used = sorted({r for r in best[1].values() if r != "d"})
    sch = _sched_from_assign(pb, best[1], used)
    sch["time_s"] = time.perf_counter() - t0
    return sch


def greedy(pb: Problem) -> dict:
    t0 = time.perf_counter()
    inst = pb.inst
    c, feas = inst.c, inst.feas

    def evaluate(S):
        cost, assign = pb.mu * len(S), {}
        for k in range(inst.K):
            opts = [(float(c[k, r]), r) for r in S if feas[k, r]]
            ck, rk = min(opts) if opts and min(opts)[0] < pb.O else (pb.O, "d")
            cost += ck
            assign[k] = rk
        return cost, assign

    S, (cur, assign) = [], evaluate([])
    while True:
        cands = [(evaluate(S + [r])[0], r) for r in range(inst.R) if r not in S]
        if not cands or min(cands)[0] >= cur - 1e-12:
            break
        cur, r = min(cands)
        S.append(r)
        cur, assign = evaluate(S)
    used = sorted({r for r in assign.values() if r != "d"})
    sch = _sched_from_assign(pb, assign, used)
    sch["time_s"] = time.perf_counter() - t0
    return sch


def shared_config(pb: Problem) -> dict:
    """Best single configuration for everyone (users it cannot serve are dropped)."""
    inst = pb.inst
    best = None
    for r in range(inst.R):
        cost, assign = pb.mu, {}
        for k in range(inst.K):
            if inst.feas[k, r] and inst.c[k, r] < pb.O:
                cost += float(inst.c[k, r]); assign[k] = r
            else:
                cost += pb.O; assign[k] = "d"
        if best is None or cost < best[0]:
            best = (cost, assign, r)
    sch = _sched_from_assign(pb, best[1], [best[2]])
    sch["config"] = best[2]
    return sch


def repo_baseline(pb: Problem) -> dict:
    """Existing repo behaviour: ONE phase vector optimised for all users (stored at build time)."""
    inst = pb.inst
    praw = np.array(inst.meta["P_all_raw"])
    P = praw + inst.delta
    from .instance import P_CAP
    slots, drops, e_mj, cost = [], [], 0.0, pb.mu
    users = []
    for k in range(inst.K):
        if P[k] <= P_CAP + 1e-9:
            cc = 10 ** ((P[k] - P_CAP) / 10)
            mj = float(cc * MJ_PER_CAP)
            e_mj += mj; cost += cc
            users.append({"user": k, "power_dBm": float(P[k]), "energy_mJ": mj, "required_snr_dB": float(inst.req_snr_dB[k])})
        else:
            drops.append(k); cost += pb.O
    return {"valid": True, "active": [], "slots": [{"config": "all", "users": users, "energy_mJ": e_mj}],
            "dropped": drops, "n_slots": 1, "energy_mJ": e_mj, "cost": float(cost)}


def brute_force(pb: Problem) -> dict:
    """Exhaustive search over all 2^n states of the PENALISED QUBO (ground truth for QAOA)."""
    t0 = time.perf_counter()
    X = all_states(pb.n)
    E = energies(penalised_qubo(pb), X)
    valid = validity(pb, X)
    cost0 = energies(pb.qp, X)
    i_best = int(np.argmin(E))
    return {"X": X, "E": E, "valid": valid, "cost0": cost0, "best": i_best,
            "best_x": X[i_best].tolist(), "e_opt": float(E[i_best]),
            "e_worst_valid": float(E[valid].max()), "n_valid": int(valid.sum()),
            "all_minima_valid": bool(valid[E <= E.min() + 1e-9].all()),
            "time_s": time.perf_counter() - t0}


def random_equal_budget(pb: Problem, bf: dict, budget: int, seed: int) -> dict:
    """Uniform random bitstrings, same number of samples QAOA consumed (training included)."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, 2 ** pb.n, size=budget)
    E, valid = bf["E"][idx], bf["valid"][idx]
    best_valid = float(E[valid].min()) if valid.any() else None
    e_opt = bf["e_opt"]
    return {
        "budget": int(budget),
        "p_valid": float(valid.mean()),
        "found_optimum": bool(np.any(idx == bf["best"])) or (best_valid is not None and abs(best_valid - e_opt) < 1e-9),
        "best_valid_E": best_valid,
        "gap": None if best_valid is None else float((best_valid - e_opt) / max(bf["e_worst_valid"] - e_opt, 1e-12)),
        "rel_gap": None if best_valid is None else float((best_valid - e_opt) / max(e_opt, 1e-12)),
        "gap_mJ": None if best_valid is None else float((best_valid - e_opt) * MJ_PER_CAP),
        "distinct_states_seen": int(len(np.unique(idx))),
        "n_states": int(2 ** pb.n),
    }


def constraint_aware_random(pb: Problem, bf: dict, budget: int, seed: int) -> dict:
    """Constraint-aware random sampling: each user independently picks one valid option uniformly at random."""
    rng = np.random.default_rng(seed)
    inst = pb.inst
    samples = []
    qubo = penalised_qubo(pb)
    
    for _ in range(budget):
        x = np.zeros(pb.n, dtype=int)
        active = set()
        for k in range(inst.K):
            feas_r = [r for r in range(inst.R) if inst.feas[k, r]] + ["d"]
            choice = feas_r[rng.integers(0, len(feas_r))]
            x[pb.q_idx[(k, choice)]] = 1
            if choice != "d":
                active.add(choice)
        for r in active:
            x[pb.u_idx[r]] = 1
        samples.append(x)
        
    X = np.array(samples, dtype=np.int8)
    E = energies(qubo, X)
    e_opt = bf["e_opt"]
    opt_hits = np.isclose(E, e_opt, atol=1e-9)
    best_e = float(E.min())
    
    return {
        "budget": int(budget),
        "p_valid": 1.0,
        "p_optimal": float(opt_hits.mean()),
        "found_optimum": bool(opt_hits.any()),
        "best_valid_E": best_e,
        "rel_gap": float((best_e - e_opt) / max(e_opt, 1e-12)),
        "gap_mJ": float((best_e - e_opt) * MJ_PER_CAP),
    }


def simulated_annealing(pb: Problem, bf: dict, steps: int = 500, seed: int = 42) -> dict:
    """Simulated annealing on the penalised QUBO."""
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    n = pb.n
    qubo = penalised_qubo(pb)
    x = rng.integers(0, 2, size=n)
    cur_e = energies(qubo, x[None, :])[0]
    best_x = x.copy()
    best_e = cur_e
    
    T_init = 2.0
    T_min = 0.01
    for step in range(steps):
        T = T_init * ((T_min / T_init) ** (step / steps))
        i = rng.integers(0, n)
        x_cand = x.copy()
        x_cand[i] = 1 - x_cand[i]
        cand_e = energies(qubo, x_cand[None, :])[0]
        de = cand_e - cur_e
        if de < 0 or rng.random() < np.exp(-de / max(T, 1e-6)):
            x = x_cand
            cur_e = cand_e
            if cur_e < best_e:
                best_e = cur_e
                best_x = x.copy()
                
    wall = time.perf_counter() - t0
    d = decode(pb, best_x)
    d["time_s"] = wall
    d["best_e"] = float(best_e)
    d["is_optimal"] = bool(abs(best_e - bf["e_opt"]) < 1e-9)
    d["rel_gap"] = float((best_e - bf["e_opt"]) / max(bf["e_opt"], 1e-12))
    d["gap_mJ"] = float((best_e - bf["e_opt"]) * MJ_PER_CAP)
    return d

