import sys
import time
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris.instance import Instance
from qris.qubo import build_problem, choose_penalty, decode, energies, penalised_qubo, validity
from qris import classical as C
from qiskit.circuit.library import QAOAAnsatz
from qiskit_aer import AerSimulator
from qiskit_aer.primitives import SamplerV2
from qiskit.transpiler import generate_preset_pass_manager
from qris import instance as I

# Load trained theta from seed 1 on main
th = [2.6337, 2.8223, 0.4937, 3.8339]
pm = generate_preset_pass_manager(optimization_level=1, backend=AerSimulator())

# Generate test instances across seeds with same codebook structure
found = []
for seed in range(4, 25):
    inst = I.build(f"transfer_s{seed}", "5U_A", [0, 1, 2], seed=seed, codebook_users=[[0], [1, 2], [0, 1, 2]], opt_iters=80)
    pb, _ = choose_penalty(inst, 0.10)
    found.append((seed, inst, pb))
    if len(found) >= 10:
        break

print(f"Running zero-shot angle transfer across {len(found)} unseen channel seeds (1024 evaluation shots each)...")
qaoa_valids = []
rand_valids = []
qaoa_opts = []
rand_opts = []
times = []

for idx, (s, inst, pb) in enumerate(found):
    bf = C.brute_force(pb)
    qubo = penalised_qubo(pb)
    H, offset = qubo.to_ising()
    ans = QAOAAnsatz(cost_operator=H, reps=2)
    qc = ans.assign_parameters(th)
    qc.measure_all()
    tqc = pm.run(qc)
    sampler = SamplerV2(default_shots=1024, seed=100 + idx)
    t0 = time.perf_counter()
    job = sampler.run([tqc])
    counts = job.result()[0].data.meas.get_counts()
    dt = time.perf_counter() - t0
    tot = sum(counts.values())
    bits = [[int(ch) for ch in k.replace(' ', '')[::-1][:pb.n]] for k in counts.keys()]
    probs = [v/tot for v in counts.values()]
    X = np.array(bits, dtype=np.int8)
    pr = np.array(probs)
    val = validity(pb, X)
    E = energies(qubo, X)
    opt_mask = E <= bf['e_opt'] + 1e-9
    p_val = float(pr[val].sum())
    p_opt = float(pr[opt_mask].sum())
    rnd = C.random_equal_budget(pb, bf, 1024, seed=100 + idx)
    
    qaoa_valids.append(p_val)
    rand_valids.append(rnd['p_valid'])
    qaoa_opts.append(bool(opt_mask.any()))
    rand_opts.append(rnd['found_optimum'])
    times.append(dt)
    
    print(f"Seed {s:02d} ({pb.n}q): Transferred P(valid)={p_val*100:4.1f}% (rand {rnd['p_valid']*100:4.1f}%) | "
          f"P(opt)={p_opt*100:5.2f}% | Opt QAOA={bool(opt_mask.any())} Rand={rnd['found_optimum']} | {dt*1000:4.1f}ms")

print("\n--- Angle Transfer Summary ---")
print(f"Mean P(valid): QAOA {np.mean(qaoa_valids)*100:.1f}% vs Random {np.mean(rand_valids)*100:.1f}% ({np.mean(qaoa_valids)/max(np.mean(rand_valids), 1e-6):.1f}x lift)")
print(f"Optimum discovered in 1024 shots: QAOA {sum(qaoa_opts)}/10 vs Random {sum(rand_opts)}/10")
print(f"Mean execution time: {np.mean(times)*1000:.1f} ms per instance (0 training shots!)")
