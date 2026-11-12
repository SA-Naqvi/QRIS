import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qiskit.quantum_info import Statevector
from qiskit_optimization.algorithms import MinimumEigenOptimizer
from qiskit_optimization.minimum_eigensolvers import NumPyMinimumEigensolver

from qris import classical as C
from qris import ris_core as rc
from qris.instance import Instance
from qris.qubo import all_states, decode, energies, penalised_qubo, build_problem, choose_penalty, validity
from qris.quantum import run_qaoa

NAMES = ["tiny", "main"]


@pytest.fixture(scope="module", params=NAMES)
def setup(request):
    inst = Instance.load(request.param)
    pb, scale = choose_penalty(inst, inst.meta["mu_default"])
    return inst, pb, C.brute_force(pb), scale


def test_ising_equals_qubo_equals_objective(setup):
    inst, pb, bf, _ = setup
    qubo = penalised_qubo(pb)
    H, offset = qubo.to_ising()
    rng = np.random.default_rng(0)
    for s in rng.integers(0, 2 ** pb.n, 20):
        x = all_states(pb.n)[s]
        e_q = energies(qubo, x[None, :])[0]
        # <x|H|x> + offset via the diagonal of H on the computational basis state with qubit i = x_i
        idx = int(sum(int(b) << i for i, b in enumerate(x)))
        sv = Statevector.from_int(idx, 2 ** pb.n)
        e_h = float(np.real(sv.expectation_value(H))) + offset
        assert abs(e_q - e_h) < 1e-9


def test_every_bruteforce_minimum_is_valid(setup):
    _, pb, bf, scale = setup
    assert scale is not None and bf["all_minima_valid"]


def test_exact_solvers_agree(setup):
    inst, pb, bf, _ = setup
    enum = C.open_set_enumeration(pb)
    bfs = decode(pb, bf["best_x"])
    np_res = MinimumEigenOptimizer(NumPyMinimumEigensolver(), penalty=pb.A).solve(pb.qp)
    nps = decode(pb, np.array(np_res.x))
    assert abs(enum["cost"] - bfs["cost"]) < 1e-9 and abs(nps["cost"] - bfs["cost"]) < 1e-9
    assert enum["assign"] == bfs["assign"]


def test_verifier_snr_meets_requirement(setup):
    inst, pb, bf, _ = setup
    sched = decode(pb, bf["best_x"])
    h_r = rc.cascaded(inst.H, inst.h_1)
    for slot in sched["slots"]:
        gains = rc.effective_gain(inst.h_d, h_r, inst.e[slot["config"]])
        for u in slot["users"]:
            snr = rc.achieved_snr_dB(u["power_dBm"], gains[u["user"]], inst.delta)
            assert snr >= u["required_snr_dB"] - 1e-6
            assert u["power_dBm"] <= 45 + 1e-9


def test_bit_order_decodes_expected_schedule():
    inst = Instance.load("tiny")
    pb = build_problem(inst, 0.1)
    x = np.zeros(pb.n, int)
    # user k=1 served by its feasible config, everyone else dropped, that config active
    (k, r), i = next((kr, i) for kr, i in pb.q_idx.items() if kr[1] != "d" and kr[0] == 1)
    x[i] = 1
    x[pb.u_idx[r]] = 1
    for kk in range(inst.K):
        if kk != k:
            x[pb.q_idx[(kk, "d")]] = 1
    d = decode(pb, x)
    assert d["valid"] and d["dropped"] == sorted(set(range(inst.K)) - {k}) and d["active"] == [r]
    # integer index convention: bit i of the state index is variable i
    idx = int(sum(int(b) << j for j, b in enumerate(x)))
    assert (all_states(pb.n)[idx] == x).all()


def test_determinism():
    inst = Instance.load("tiny")
    pb, _ = choose_penalty(inst, 0.1)
    bf = C.brute_force(pb)
    a = run_qaoa(pb, bf, reps=1, cvar=0.05, seed=3, maxiter=20)
    b = run_qaoa(pb, bf, reps=1, cvar=0.05, seed=3, maxiter=20)
    assert a["history"] == b["history"] and a["top"][0]["bits"] == b["top"][0]["bits"]
