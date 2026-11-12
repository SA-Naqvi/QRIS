import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris.instance import Instance
from qris.qubo import build_problem, choose_penalty, decode, energies, penalised_qubo
from qris import classical as C

inst = Instance.load('main')
pb, scale = choose_penalty(inst, 0.10)
bf = C.brute_force(pb)
qubo = penalised_qubo(pb)

def simulated_annealing(pb, bf, steps=500, seed=42):
    t0 = time.perf_counter()
    rng = np.random.default_rng(seed)
    n = pb.n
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
    d['time_s'] = wall
    d['best_e'] = float(best_e)
    d['is_optimal'] = bool(abs(best_e - bf['e_opt']) < 1e-9)
    return d

print("Testing Simulated Annealing (5 seeds, 500 steps):")
for s in range(5):
    res = simulated_annealing(pb, bf, steps=500, seed=s)
    print("Seed", s, ": valid=", res['valid'], "cost=", round(res['cost'], 4), "opt=", res['is_optimal'], "time_ms=", round(res['time_s']*1000, 2))

