"""Angle transfer experiment: train QAOA once on the main instance,
then evaluate the fixed angles across 10 unseen problem instances with ZERO training.
"""
import itertools
import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris.instance import Instance
from qris.qubo import build_problem, choose_penalty, decode, energies, penalised_qubo, validity
from qris.quantum import ising, circuit_for_drawing, run_qaoa
from qris import classical as C
from qiskit.circuit.library import QAOAAnsatz
from qiskit_aer import AerSimulator
from qiskit_aer.primitives import SamplerV2
from qiskit.transpiler import generate_preset_pass_manager

# 1. Train once on main instance
print("Training QAOA on main instance (p=2, CVaR=0.05, seed=3)...")
inst_main = Instance.load("main")
pb_main, _ = choose_penalty(inst_main, 0.10)
bf_main = C.brute_force(pb_main)
train_res = run_qaoa(pb_main, bf_main, reps=2, cvar=0.05, seed=3, shots=1024, maxiter=100)
opt_theta = train_res["theta"]
print(f"Optimal angles found ({len(opt_theta)} params):", [round(t, 4) for t in opt_theta])
print(f"Main train stats: P(valid)={train_res['p_valid']:.3f}, P(opt)={train_res['p_optimal']:.4f}")

# 2. Pick 10 unseen test instances from different seeds / triples
from qris import instance as I
test_instances = []
subsets = [[0], [1], [2], [0, 1], [1, 2], [0, 2], [0, 1, 2]]
for seed in [11, 12, 13, 14, 15]:
    for triple in [[0, 1, 3], [1, 2, 4]]:
        base = I.build(f"transfer_s{seed}", "5U_A", triple, seed, subsets, opt_iters=80)
        # pick a 3-config codebook with column 6
        cols = [0, 4, 6]
        inst = base.subset(f"s{seed}", cols)
        test_instances.append(inst)
        if len(test_instances) >= 10:
            break
    if len(test_instances) >= 10:
        break

print(f"\nEvaluating zero-shot transfer across {len(test_instances)} unseen instances (1024 evaluation shots each)...")

transfer_results = []
pm = generate_preset_pass_manager(optimization_level=1, backend=AerSimulator())

for idx, inst in enumerate(test_instances):
    pb = build_problem(inst, 0.10)
    bf = C.brute_force(pb)
    qubo = penalised_qubo(pb)
    H, offset = qubo.to_ising()
    
    # QAOA with transferred angles (zero training!)
    ans = QAOAAnsatz(cost_operator=H, reps=2)
    qc = ans.assign_parameters(opt_theta)
    qc.measure_all()
    tqc = pm.run(qc)
    
    sampler = SamplerV2(default_shots=1024, seed=42 + idx)
    t0 = time.perf_counter()
    job = sampler.run([tqc])
    pub_result = job.result()[0]
    eval_time = time.perf_counter() - t0
    
    counts = pub_result.data.meas.get_counts()
    tot = sum(counts.values())
    bits = []
    probs = []
    for key, v in counts.items():
        k = key.replace(" ", "")[::-1]
        bits.append([int(ch) for ch in k[:pb.n]])
        probs.append(v / tot)
    X = np.array(bits, dtype=np.int8)
    pr = np.array(probs)
    
    val = validity(pb, X)
    E = energies(qubo, X)
    opt_mask = E <= bf["e_opt"] + 1e-9
    
    p_valid_transferred = float(pr[val].sum())
    p_opt_transferred = float(pr[opt_mask].sum())
    
    # Uniform random control for 1024 shots
    rnd = C.random_equal_budget(pb, bf, 1024, seed=42 + idx)
    
    transfer_results.append({
        "instance": idx,
        "n_qubits": pb.n,
        "eval_time_s": eval_time,
        "p_valid_transferred": p_valid_transferred,
        "p_opt_transferred": p_opt_transferred,
        "opt_found_qaoa": bool(opt_mask.any()),
        "p_valid_random": rnd["p_valid"],
        "opt_found_random": rnd["found_optimum"],
        "e_opt": bf["e_opt"]
    })
    
    print(f"Inst {idx:02d} ({pb.n}q): Transferred P(valid)={p_valid_transferred*100:4.1f}% (rand {rnd['p_valid']*100:4.1f}%) | "
          f"P(opt)={p_opt_transferred*100:5.2f}% | Opt found? QAOA={bool(opt_mask.any())} Rand={rnd['found_optimum']} | {eval_time*1000:4.1f}ms")

mean_p_valid = np.mean([r["p_valid_transferred"] for r in transfer_results])
mean_rand_valid = np.mean([r["p_valid_random"] for r in transfer_results])
mean_p_opt = np.mean([r["p_opt_transferred"] for r in transfer_results])
qaoa_opt_count = sum(r["opt_found_qaoa"] for r in transfer_results)
rand_opt_count = sum(r["opt_found_random"] for r in transfer_results)

print("\n--- Summary of Angle Transfer ---")
print(f"Mean P(valid) transferred: {mean_p_valid*100:.1f}% vs Random {mean_rand_valid*100:.1f}% ({mean_p_valid/max(mean_rand_valid, 1e-6):.1f}x lift)")
print(f"Mean P(opt) transferred: {mean_p_opt*100:.2f}%")
print(f"Optimum found in 1024 shots: QAOA={qaoa_opt_count}/10 vs Random={rand_opt_count}/10")
print(f"Per-frame execution time: ~{np.mean([r['eval_time_s'] for r in transfer_results])*1000:.1f} ms with ZERO training shots!")

