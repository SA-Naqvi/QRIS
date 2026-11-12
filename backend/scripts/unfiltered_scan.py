"""Evaluate the unfiltered instance family to test whether the headline finding holds
beyond the filtered 291 candidates.
"""
import itertools
import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris import instance as I
from qris.classical import greedy, open_set_enumeration, shared_config, repo_baseline
from qris.qubo import build_problem

t0 = time.perf_counter()

total_instances = 0
scheduling_beats_shared = 0
scheduling_beats_repo = 0
energy_savings_shared = []
energy_savings_repo = []
greedy_suboptimal = 0
valid_candidate_count = 0

# Test across 8 seeds x 10 user triples x 15 codebooks = 1200 configurations at mu = 0.10
mu = 0.10
results = []

for seed in range(1, 9):
    for triple in itertools.combinations(range(5), 3):
        K = 3
        subsets = [[0], [1], [2], [0, 1], [1, 2], [0, 2], [0, 1, 2]]
        base = I.build("scan", "5U_A", list(triple), seed, subsets, opt_iters=100)
        for cols in itertools.combinations(range(7), 3):
            if 6 not in cols:
                continue
            inst = base.subset("scan", list(cols))
            total_instances += 1
            
            pb = build_problem(inst, mu)
            opt = open_set_enumeration(pb)
            sh = shared_config(pb)
            repo = repo_baseline(pb)
            gr = greedy(pb)
            
            # Check feasibility / drop status
            has_drops = len(opt["dropped"]) > 0
            opt_energy = opt["energy_mJ"]
            sh_energy = sh["energy_mJ"]
            repo_energy = repo["energy_mJ"]
            
            # Did scheduling save energy vs shared?
            beats_sh = opt["cost"] < sh["cost"] - 1e-9
            beats_rp = opt["cost"] < repo["cost"] - 1e-9
            
            if beats_sh:
                scheduling_beats_shared += 1
                if not has_drops and not sh["dropped"]:
                    pct_sh = (sh_energy - opt_energy) / sh_energy * 100.0
                    energy_savings_shared.append(pct_sh)
            
            if beats_rp:
                scheduling_beats_repo += 1
                if not has_drops and not repo["dropped"]:
                    pct_rp = (repo_energy - opt_energy) / repo_energy * 100.0
                    energy_savings_repo.append(pct_rp)
                    
            if gr["cost"] > opt["cost"] + 1e-9:
                greedy_suboptimal += 1

print(f"Total evaluated instances: {total_instances}")
print(f"Scheduling beats best shared config: {scheduling_beats_shared}/{total_instances} ({scheduling_beats_shared/total_instances*100:.1f}%)")
print(f"Scheduling beats repo baseline: {scheduling_beats_repo}/{total_instances} ({scheduling_beats_repo/total_instances*100:.1f}%)")
if energy_savings_shared:
    print(f"Energy savings vs shared (when both valid): median={np.median(energy_savings_shared):.1f}%, mean={np.mean(energy_savings_shared):.1f}%, max={np.max(energy_savings_shared):.1f}%")
if energy_savings_repo:
    print(f"Energy savings vs repo baseline (when both valid): median={np.median(energy_savings_repo):.1f}%, mean={np.mean(energy_savings_repo):.1f}%, max={np.max(energy_savings_repo):.1f}%")
print(f"Greedy heuristic misses global optimum: {greedy_suboptimal}/{total_instances} ({greedy_suboptimal/total_instances*100:.1f}%)")
print(f"Wall time: {time.perf_counter() - t0:.1f}s")

