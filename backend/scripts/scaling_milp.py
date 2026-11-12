"""Scaling analysis: qubit / ZZ counts and scipy.optimize.milp timing as K scales to 100.
"""
import sys
import time
from pathlib import Path
import numpy as np
from scipy.optimize import milp, LinearConstraint

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

def run_milp(K, R, mu=0.10, O=1.5, seed=42):
    rng = np.random.default_rng(seed)
    # Generate synthetic normalized costs c[k, r] in (0, 1]
    c = rng.uniform(0.05, 0.95, size=(K, R))
    
    # Decision variables:
    # x = [q_{k,0}..q_{k,R-1}, q_{k,drop} (for each k), u_0..u_{R-1}]
    # Total binary variables: K*(R+1) + R
    n_vars = K * (R + 1) + R
    
    # Objective coefficients
    obj = np.zeros(n_vars)
    for k in range(K):
        for r in range(R):
            obj[k * (R + 1) + r] = c[k, r]
        obj[k * (R + 1) + R] = O  # drop penalty
    for r in range(R):
        obj[K * (R + 1) + r] = mu
        
    # Constraints:
    # 1. Exactly one choice per user: sum_{r=0..R} q_{k, r} = 1
    # 2. q_{k, r} <= u_r  ==>  q_{k, r} - u_r <= 0
    A_rows = []
    lhs = []
    rhs = []
    
    for k in range(K):
        row = np.zeros(n_vars)
        for r in range(R + 1):
            row[k * (R + 1) + r] = 1.0
        A_rows.append(row)
        lhs.append(1.0)
        rhs.append(1.0)
        
    for k in range(K):
        for r in range(R):
            row = np.zeros(n_vars)
            row[k * (R + 1) + r] = 1.0
            row[K * (R + 1) + r] = -1.0
            A_rows.append(row)
            lhs.append(-np.inf)
            rhs.append(0.0)
            
    A_eq = np.array(A_rows)
    constraints = LinearConstraint(A_eq, lhs, rhs)
    integrality = np.ones(n_vars) # all binary
    bounds = [(0, 1) for _ in range(n_vars)]
    
    from scipy.optimize import Bounds
    lb = [0] * n_vars
    ub = [1] * n_vars
    
    t0 = time.perf_counter()
    res = milp(c=obj, integrality=integrality, constraints=constraints, bounds=Bounds(lb, ub))
    dt = time.perf_counter() - t0
    
    return {
        "K": K,
        "R": R,
        "n_vars": n_vars,
        "zz_terms": int(K * R * (R + 3) / 2),
        "hilbert_dim": f"2^{n_vars}",
        "success": res.success,
        "cost": float(res.fun) if res.success else None,
        "time_s": dt
    }

print("K   | R | Qubits | ZZ Gates | Hilbert Space | MILP Time (ms) | MILP Status")
print("-" * 75)
for K in [3, 5, 10, 20, 50, 100, 200]:
    R = 3
    res = run_milp(K, R)
    print(f"{K:3d} | {R:1d} | {res['n_vars']:6d} | {res['zz_terms']:8d} | {res['hilbert_dim']:13s} | {res['time_s']*1000:14.2f} | {res['success']}")

