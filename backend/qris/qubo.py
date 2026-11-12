"""Problem -> QuadraticProgram (the QUBO) plus dense helpers used by exact solvers and tests.

Objective (all in units of the power cap, see instance.Instance.c):
    sum c[k,r] q[k,r]  +  O sum_k q[k,drop]  +  mu sum_r u[r]  +  B sum q[k,r] (1 - u[r])
    s.t. sum_r q[k,r] + q[k,drop] = 1          (declared constraint -> QUBO penalty A)
`q <= u` is a penalty in the objective (no slack qubits).  Infeasible (k, r) cells are pruned.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from qiskit_optimization import QuadraticProgram
from qiskit_optimization.converters import QuadraticProgramToQubo

from .instance import Instance, P_CAP, SLOT_MS

MJ_PER_CAP = 10 ** ((P_CAP - 30) / 10) * SLOT_MS  # 1.0 cost unit == this many mJ per slot


@dataclass
class Problem:
    inst: Instance
    mu: float
    O: float
    A: float          # one-hot penalty (passed to the optimiser)
    B: float          # q <= u penalty (inside the objective)
    qp: QuadraticProgram
    names: list[str]
    q_idx: dict       # (k, r|'d') -> variable index
    u_idx: dict       # r -> variable index

    @property
    def n(self) -> int: return len(self.names)


def build_problem(inst: Instance, mu: float, O: float = 1.5, A: float | None = None, B: float | None = None) -> Problem:
    c, feas = inst.c, inst.feas
    scale = max(O, float(np.nanmax(c)))
    A = 1.2 * scale if A is None else A
    B = 1.2 * scale if B is None else B
    qp = QuadraticProgram("qris")
    q_idx, u_idx, names = {}, {}, []

    def add(name, key, store):
        qp.binary_var(name)
        store[key] = len(names)
        names.append(name)

    used_cfg = [r for r in range(inst.R) if feas[:, r].any()]
    for k in range(inst.K):
        for r in range(inst.R):
            if feas[k, r]:
                add(f"q_{k}_{r}", (k, r), q_idx)
        add(f"q_{k}_d", (k, "d"), q_idx)
    for r in used_cfg:
        add(f"u_{r}", r, u_idx)

    lin, quad = {}, {}
    for (k, r), i in q_idx.items():
        if r == "d":
            lin[names[i]] = O
        else:
            lin[names[i]] = float(c[k, r]) + B
            quad[(names[i], names[u_idx[r]])] = -B
    for r, i in u_idx.items():
        lin[names[i]] = mu
    qp.minimize(linear=lin, quadratic=quad)
    for k in range(inst.K):
        terms = {names[i]: 1 for (kk, _), i in q_idx.items() if kk == k}
        qp.linear_constraint(terms, "==", 1, f"onehot_{k}")
    return Problem(inst, mu, O, A, B, qp, names, q_idx, u_idx)


def penalised_qubo(pb: Problem):
    return QuadraticProgramToQubo(penalty=pb.A).convert(pb.qp)


def _mats(qp: QuadraticProgram):
    n = qp.get_num_binary_vars()
    lin = qp.objective.linear.to_array()
    Q = qp.objective.quadratic.to_array()
    return lin, Q, qp.objective.constant, n


def all_states(n: int) -> np.ndarray:
    s = np.arange(2 ** n, dtype=np.int64)
    return ((s[:, None] >> np.arange(n)[None, :]) & 1).astype(np.int8)  # bit i == variable i == qubit i


def energies(qp: QuadraticProgram, X: np.ndarray) -> np.ndarray:
    lin, Q, const, _ = _mats(qp)
    Xf = X.astype(float)
    return const + Xf @ lin + np.einsum("si,ij,sj->s", Xf, Q, Xf)


def validity(pb: Problem, X: np.ndarray) -> np.ndarray:
    """One-hot per user AND q <= u (our own check -- Qiskit only knows declared constraints)."""
    ok = np.ones(len(X), bool)
    for k in range(pb.inst.K):
        cols = [i for (kk, _), i in pb.q_idx.items() if kk == k]
        ok &= X[:, cols].sum(1) == 1
    for (k, r), i in pb.q_idx.items():
        if r != "d":
            ok &= X[:, i] <= X[:, pb.u_idx[r]]
    return ok


def choose_penalty(inst: Instance, mu: float, O: float = 1.5):
    """Smallest scale s (A = B = s * max(O, max c)) for which every QUBO minimum is a valid schedule."""
    pb0 = build_problem(inst, mu, O)
    X = all_states(pb0.n)
    base = max(O, float(np.nanmax(inst.c)))
    for s in (0.1, 0.15, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.2, 1.5, 2.0, 3.0):
        pb = build_problem(inst, mu, O, A=s * base, B=s * base)
        E = energies(penalised_qubo(pb), X)
        mins = E <= E.min() + 1e-9
        valid = validity(pb, X)
        true_best = energies(pb.qp, X)[valid].min()
        if valid[mins].all() and abs(E.min() - true_best) < 1e-9:
            return pb, s
    return pb, None


def decode(pb: Problem, x) -> dict:
    """x is in variable order (res.samples[i].x). Returns a schedule dict."""
    x = np.asarray(x).astype(int)
    inst = pb.inst
    slots, dropped, assign = {}, [], {}
    for (k, r), i in pb.q_idx.items():
        if x[i] == 1:
            if r == "d":
                dropped.append(k)
            else:
                slots.setdefault(r, []).append(k)
            assign[k] = r
    active = sorted(r for r, i in pb.u_idx.items() if x[i] == 1)
    valid = bool(validity(pb, x[None, :])[0])
    out_slots = []
    energy_mj = 0.0
    for r in sorted(slots):
        users = []
        e_slot = 0.0
        for k in slots[r]:
            p = float(inst.P[k, r])
            mj = float(10 ** ((p - 30) / 10) * SLOT_MS)
            e_slot += mj
            users.append({"user": k, "power_dBm": p, "energy_mJ": mj, "required_snr_dB": float(inst.req_snr_dB[k])})
        energy_mj += e_slot
        out_slots.append({"config": r, "users": users, "energy_mJ": e_slot})
    cost = (sum(float(inst.c[k, r]) for r, ks in slots.items() for k in ks)
            + pb.O * len(dropped) + pb.mu * len(slots))
    return {"valid": valid, "active": active, "slots": out_slots, "dropped": sorted(dropped),
            "n_slots": len(slots), "energy_mJ": energy_mj, "cost": float(cost), "assign": {int(k): v for k, v in assign.items()}}
