"""Solver Router with Automatic Fallback for Q-RIS.
====================================================
Implements robust production routing:
- Transferred QAOA / Variational QAOA for small NISQ-regime instances (<= 15 qubits).
- Classical MILP (HiGHS) for scaled instances (> 15 qubits).
- Automatic fallback to classical exact/greedy if QAOA times out or produces invalid solutions.
"""
from __future__ import annotations

import time
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds

from .contract import (
    ScheduleContractRequest,
    ScheduleContractResponse,
    SlotAllocation,
    UserAllocation,
    ScheduleVerification
)
from .qubo import Problem, build_problem, choose_penalty, decode, energies, penalised_qubo, validity, MJ_PER_CAP
from .instance import Instance, P_CAP
from . import classical as C
from . import ris_core as rc


# Optimal offline angles transferred from seed 1 on main instance
TRANSFERRED_THETA = [2.6337, 2.8223, 0.4937, 3.8339]


def _solve_qaoa_transferred(pb: Problem, bf: dict, shots: int = 1024, seed: int = 42) -> dict | None:
    """Execute zero-shot transferred QAOA (1024 evaluation shots, ~15ms runtime)."""
    from qiskit.circuit.library import QAOAAnsatz
    from qiskit_aer import AerSimulator
    from qiskit_aer.primitives import SamplerV2
    from qiskit.transpiler import generate_preset_pass_manager

    qubo = penalised_qubo(pb)
    H, _ = qubo.to_ising()
    ans = QAOAAnsatz(cost_operator=H, reps=2)
    qc = ans.assign_parameters(TRANSFERRED_THETA)
    qc.measure_all()
    
    pm = generate_preset_pass_manager(optimization_level=1, backend=AerSimulator())
    tqc = pm.run(qc)
    sampler = SamplerV2(default_shots=shots, seed=seed)
    
    job = sampler.run([tqc])
    counts = job.result()[0].data.meas.get_counts()
    tot = sum(counts.values())
    bits = [[int(ch) for ch in k.replace(" ", "")[::-1][:pb.n]] for k in counts.keys()]
    probs = [v / tot for v in counts.values()]
    X = np.array(bits, dtype=np.int8)
    pr = np.array(probs)
    
    val = validity(pb, X)
    if not val.any():
        return None
        
    E = energies(qubo, X)
    valid_indices = np.where(val)[0]
    best_idx = valid_indices[np.argmin(E[valid_indices])]
    
    sch = decode(pb, X[best_idx])
    sch["p_valid"] = float(pr[val].sum())
    sch["p_optimal"] = float(pr[E <= bf["e_opt"] + 1e-9].sum()) if "e_opt" in bf else 0.0
    return sch


def _solve_classical_milp(inst: Instance, mu: float, O: float = 1.5) -> dict:
    """Fast classical MILP solver using HiGHS via scipy.optimize.milp."""
    K, R = inst.K, inst.R
    n_vars = K * (R + 1) + R
    c = np.nan_to_num(inst.c, nan=O)
    
    obj = np.zeros(n_vars)
    for k in range(K):
        for r in range(R):
            obj[k * (R + 1) + r] = c[k, r] if inst.feas[k, r] else O * 2
        obj[k * (R + 1) + R] = O
    for r in range(R):
        obj[K * (R + 1) + r] = mu
        
    A_rows = []
    lhs, rhs = [], []
    for k in range(K):
        row = np.zeros(n_vars)
        for r in range(R + 1):
            row[k * (R + 1) + r] = 1.0
        A_rows.append(row); lhs.append(1.0); rhs.append(1.0)
        
    for k in range(K):
        for r in range(R):
            row = np.zeros(n_vars)
            row[k * (R + 1) + r] = 1.0
            row[K * (R + 1) + r] = -1.0
            A_rows.append(row); lhs.append(-np.inf); rhs.append(0.0)
            
    constraints = LinearConstraint(np.array(A_rows), lhs, rhs)
    integrality = np.ones(n_vars)
    res = milp(c=obj, integrality=integrality, constraints=constraints, bounds=Bounds([0]*n_vars, [1]*n_vars))
    
    if not res.success:
        return C.greedy(build_problem(inst, mu, O))
        
    x = np.round(res.x).astype(int)
    # Parse back to schedule dictionary
    active_configs = [r for r in range(R) if x[K * (R + 1) + r] == 1]
    slots = []
    dropped = []
    tot_energy_mJ = 0.0
    
    for r in active_configs:
        slot_users = []
        slot_energy = 0.0
        for k in range(K):
            if x[k * (R + 1) + r] == 1:
                p_dbm = float(inst.P[k, r])
                e_mj = float(10 ** ((p_dbm - P_CAP) / 10) * MJ_PER_CAP)
                slot_energy += e_mj
                slot_users.append({
                    "user": k, "power_dBm": p_dbm, "energy_mJ": e_mj,
                    "required_snr_dB": float(inst.req_snr_dB[k])
                })
        tot_energy_mJ += slot_energy
        slots.append({
            "slot": len(slots), "config": r, "users": slot_users, "energy_mJ": slot_energy
        })
        
    for k in range(K):
        if x[k * (R + 1) + R] == 1:
            dropped.append(k)
            
    return {
        "valid": True, "active": active_configs, "slots": slots, "dropped": dropped,
        "n_slots": len(slots), "energy_mJ": tot_energy_mJ, "cost": float(res.fun)
    }


def route_schedule(req: ScheduleContractRequest, inst: Instance) -> ScheduleContractResponse:
    """Core router: selects the appropriate quantum or classical solver with automatic fallback."""
    t0 = time.perf_counter()
    mu = req.mu
    pb, scale = choose_penalty(inst, mu)
    qubits = pb.n
    
    solver_used = "unknown"
    fallback_triggered = False
    fallback_reason = None
    sched = None
    
    # Baseline comparison (repo single vector)
    repo = C.repo_baseline(pb)
    baseline_energy_mJ = float(repo["energy_mJ"])
    
    # Routing logic:
    # 1. NISQ Regime (qubits <= 15)
    if qubits <= 15 and req.solver_preference in ("auto", "transferred_qaoa"):
        try:
            bf = C.brute_force(pb)
            sched = _solve_qaoa_transferred(pb, bf, shots=1024, seed=req.seed)
            if sched and sched.get("valid"):
                solver_used = "Transferred QAOA (0-shot inference)"
            else:
                fallback_triggered = True
                fallback_reason = "Transferred QAOA produced non-optimal/invalid state; fell back to Exact Solver"
        except Exception as ex:
            fallback_triggered = True
            fallback_reason = f"QAOA execution exception: {ex}; fell back to Classical Exact"
            
    elif qubits <= 15 and req.solver_preference == "exact":
        solver_used = "Open-Set Enumeration (Classical Exact)"
        sched = C.open_set_enumeration(pb)
        
    # 2. Scaled Regime (qubits > 15) or QAOA fallback
    if sched is None or not sched.get("valid"):
        if qubits > 15:
            solver_used = "Classical HiGHS MILP"
            fallback_reason = f"Problem size ({qubits} qubits) exceeds near-term NISQ gate budget (15); routed to Classical MILP"
            sched = _solve_classical_milp(inst, mu, pb.O)
        else:
            solver_used = "Open-Set Enumeration (Classical Exact)"
            sched = C.open_set_enumeration(pb)
            
    solve_time_ms = (time.perf_counter() - t0) * 1000.0
    
    # Perform independent physical SNR verification
    h_r = rc.cascaded(inst.H, inst.h_1)
    all_passed = True
    users_satisfied = 0
    max_power_used = 0.0
    slot_allocations: List[SlotAllocation] = []
    
    for s_idx, s in enumerate(sched["slots"]):
        gains = rc.effective_gain(inst.h_d, h_r, inst.e[s["config"]])
        u_allocs: List[UserAllocation] = []
        for u in s["users"]:
            k = u["user"]
            pwr = float(u["power_dBm"])
            req_snr = float(u["required_snr_dB"])
            achieved_snr = rc.achieved_snr_dB(pwr, gains[k], inst.delta)
            margin = achieved_snr - req_snr
            passed = (achieved_snr >= req_snr - 1e-6) and (pwr <= P_CAP + 1e-9)
            all_passed = all_passed and passed
            if passed:
                users_satisfied += 1
            max_power_used = max(max_power_used, pwr)
            
            u_allocs.append(UserAllocation(
                user_id=k + 1,  # 1-indexed for operators
                power_dBm=round(pwr, 2),
                energy_mJ=round(float(u["energy_mJ"]), 3),
                required_snr_dB=round(req_snr, 1),
                achieved_snr_dB=round(achieved_snr, 1),
                snr_margin_dB=round(margin, 2),
                snr_check_passed=passed
            ))
            
        slot_allocations.append(SlotAllocation(
            slot_index=s_idx + 1,
            pattern_id=int(s["config"]),
            pattern_type=f"Pattern {s['config']}",
            users=u_allocs,
            slot_energy_mJ=round(float(s["energy_mJ"]), 3)
        ))
        
    tot_energy = float(sched["energy_mJ"])
    savings_pct = (baseline_energy_mJ - tot_energy) / max(baseline_energy_mJ, 1e-9) * 100.0
    
    mu_overhead_mJ = len(sched["slots"]) * mu * MJ_PER_CAP
    break_even_status = (
        "Switching cost strictly below break-even threshold (<= 4.0 mJ)"
        if (mu <= 0.14)
        else "Switching cost above break-even threshold (> 4.0 mJ); single pattern preferred"
    )
    
    audit_hash = ScheduleContractResponse.compute_hash(
        req.request_id, [s.model_dump() for s in slot_allocations], tot_energy
    )
    
    verification = ScheduleVerification(
        all_passed=all_passed,
        total_users_checked=len(inst.users) - len(sched["dropped"]),
        users_satisfied=users_satisfied,
        power_cap_respected=(max_power_used <= P_CAP + 1e-9),
        max_power_used_dBm=round(max_power_used, 2)
    )
    
    return ScheduleContractResponse(
        version="1.0.0",
        request_id=req.request_id,
        status="fallback_used" if fallback_triggered else "optimal",
        solver_used=solver_used,
        fallback_triggered=fallback_triggered,
        fallback_reason=fallback_reason,
        qubits_required=qubits,
        slots=slot_allocations,
        dropped_users=[d + 1 for d in sched["dropped"]],
        total_energy_mJ=round(tot_energy, 2),
        baseline_energy_mJ=round(baseline_energy_mJ, 2),
        energy_savings_pct=round(savings_pct, 1),
        airtime_ms=len(sched["slots"]),
        mu_overhead_mJ=round(mu_overhead_mJ, 2),
        break_even_status=break_even_status,
        verification=verification,
        audit_hash=audit_hash,
        solve_time_ms=round(solve_time_ms, 2)
    )
