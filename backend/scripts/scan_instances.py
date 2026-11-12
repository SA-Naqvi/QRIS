"""Search seeds x user triples x codebooks for a non-degenerate 3-user instance (plan §5.2 / §16.1).

Good = no single configuration best for everyone, >=1 infeasible cell, optimum uses exactly 2 slots,
scheduling beats the best shared config by a clear margin, and best/second-best valid gap is not tiny.
"""
import itertools
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris import instance as I
from qris.classical import greedy, open_set_enumeration, shared_config, repo_baseline
from qris.qubo import build_problem

rows = []
for seed in range(1, 9):
    for triple in itertools.combinations(range(5), 3):
        # specialist / pair / compromise candidates, tried as R=3 codebooks
        K = 3
        subsets = [[0], [1], [2], [0, 1], [1, 2], [0, 2], [0, 1, 2]]
        base = I.build("scan", "5U_A", list(triple), seed, subsets, opt_iters=150)  # all 7 columns
        for cols in itertools.combinations(range(7), 3):
            if 6 not in cols:
                continue  # codebook must contain the all-users compromise (the repo's current behaviour)
            inst = base.subset("scan", list(cols))
            if inst.feas.sum() > 8 or inst.feas.sum() < 6:
                continue
            best_per_user = inst.P.argmin(axis=1)
            if len(set(best_per_user.tolist())) < 2:
                continue
            for mu in (0.1, 0.15, 0.2, 0.3):
                pb = build_problem(inst, mu)
                opt = open_set_enumeration(pb)
                sh = shared_config(pb)
                gr = greedy(pb)
                if opt["n_slots"] != 2 or opt["dropped"]:
                    continue
                gain = (sh["cost"] - opt["cost"]) / sh["cost"]
                if gain < 0.1 or sh['dropped'] or opt['cost'] >= repo_baseline(pb)['cost'] - 0.02:
                    continue
                rows.append(((1 if gr["cost"] > opt["cost"] + 1e-9 else 0) + gain, seed, triple, cols, mu,
                             inst.delta, int(inst.feas.sum())))
rows.sort(reverse=True)
for r in rows[:15]:
    print(r)
print(len(rows), "candidates")
