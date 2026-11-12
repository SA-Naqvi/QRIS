"""Run 20 seeds per setting for QAOA on main instance to report mean +- standard error.
"""
import sys
import time
import json
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris.instance import Instance
from qris.qubo import build_problem, choose_penalty, decode
from qris import classical as C
from qris.quantum import run_qaoa

inst = Instance.load("main")
pb, scale = choose_penalty(inst, 0.10)
bf = C.brute_force(pb)

settings = [
    (1, None),
    (1, 0.05),
    (2, None),
    (2, 0.05),
    (3, None),
    (3, 0.05),
]

n_seeds = 20
results = {}

print(f"Starting 20 seeds per setting on 'main' instance (13 qubits)...")
t0_all = time.perf_counter()

for reps, cvar in settings:
    tag = f"p{reps}_{'cvar' if cvar else 'mean'}"
    print(f"\nEvaluating {tag} across {n_seeds} seeds...")
    runs = []
    t0_setting = time.perf_counter()
    for s in range(n_seeds):
        r = run_qaoa(pb, bf, reps=reps, cvar=cvar, seed=s, shots=1024, maxiter=100)
        
        # Calculate relative energy gap above optimum: (E - E_opt) / E_opt
        e_found = r["best_valid"]["energy_mJ"] if r["best_valid"] else None
        rel_gap = ((e_found - 2.78) / 2.78) if e_found is not None else None
        
        runs.append({
            "seed": s,
            "p_valid": r["p_valid"],
            "p_optimal": r["p_optimal"],
            "found_optimum": r["found_optimum"],
            "energy_mJ": e_found,
            "rel_gap": rel_gap,
            "nfev": r["nfev"],
            "wall_s": r["wall_s"]
        })
        
    p_val_arr = np.array([x["p_valid"] for x in runs])
    p_opt_arr = np.array([x["p_optimal"] for x in runs])
    opt_found_arr = np.array([x["found_optimum"] for x in runs])
    gaps_arr = np.array([x["rel_gap"] for x in runs if x["rel_gap"] is not None])
    
    mean_val = float(np.mean(p_val_arr))
    se_val = float(np.std(p_val_arr, ddof=1) / np.sqrt(n_seeds))
    mean_opt = float(np.mean(p_opt_arr))
    se_opt = float(np.std(p_opt_arr, ddof=1) / np.sqrt(n_seeds))
    
    results[tag] = {
        "reps": reps,
        "cvar": cvar,
        "n_seeds": n_seeds,
        "mean_p_valid": mean_val,
        "se_p_valid": se_val,
        "mean_p_opt": mean_opt,
        "se_p_opt": se_opt,
        "found_optimum_rate": float(np.mean(opt_found_arr)),
        "found_optimum_count": int(np.sum(opt_found_arr)),
        "mean_rel_gap": float(np.mean(gaps_arr)) if len(gaps_arr) > 0 else None,
        "median_rel_gap": float(np.median(gaps_arr)) if len(gaps_arr) > 0 else None,
        "runs": runs
    }
    
    print(f"{tag}: P(valid) = {mean_val*100:.2f}% +- {se_val*100:.2f}%, "
          f"P(opt) = {mean_opt*100:.3f}% +- {se_opt*100:.3f}%, "
          f"Opt found: {int(np.sum(opt_found_arr))}/{n_seeds} ({time.perf_counter() - t0_setting:.1f}s)")

tot_time = time.perf_counter() - t0_all
print(f"\nAll 20-seed runs complete in {tot_time:.1f}s!")

out_file = Path(__file__).resolve().parents[2] / "results" / "eval_20seeds_main.json"
out_file.write_text(json.dumps(results, indent=2))
print("Saved to", out_file)

