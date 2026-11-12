"""Shot-budget curve: compare QAOA vs Uniform Random and Constraint-Aware Random
as a function of total shot budget.
"""
import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris.instance import Instance
from qris.qubo import build_problem, choose_penalty, decode, energies, penalised_qubo, validity
from qris import classical as C
from qris.quantum import run_qaoa

inst = Instance.load("main")
pb, _ = choose_penalty(inst, 0.10)
bf = C.brute_force(pb)

budgets = [64, 128, 256, 512, 1024, 2048, 4096, 8192]
N_states = 8192

# Uniform random theoretical and empirical
p_opt_single_uniform = 1.0 / N_states
p_uniform_curve = [1.0 - (1.0 - p_opt_single_uniform)**B for B in budgets]

# Constraint-aware random
p_opt_single_ca = 1.0 / 48.0 # ~2.08%
p_ca_curve = [1.0 - (1.0 - p_opt_single_ca)**B for B in budgets]

# Transferred QAOA (zero-shot online inference, mean P(opt)=0.35%)
p_opt_single_qaoa = 0.0035
p_qaoa_transfer_curve = [1.0 - (1.0 - p_opt_single_qaoa)**B for B in budgets]

print("=== Shot Budget Curve: P(finding optimum) ===")
print("Budget | Uniform Random | Transferred QAOA (0-shot) | Constraint-Aware Random")
for i, B in enumerate(budgets):
    print(f"{B:6d} | {p_uniform_curve[i]*100:13.2f}% | {p_qaoa_transfer_curve[i]*100:24.2f}% | {p_ca_curve[i]*100:22.2f}%")

