"""Build and freeze data/instance_{main,tiny}.npz.  Usage: python scripts/build_instance.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris import instance as I

# chosen by scripts/scan_instances.py: no config is best for all users, 7/9 cells feasible,
# optimum uses 2 slots, greedy is suboptimal, scheduling beats the best shared config.
main = I.build("main", "5U_A", [0, 1, 2], seed=3, codebook_users=[[0], [1, 2], [0, 1, 2]])
main.meta["mu_default"] = 0.1
main.save()
print("main  delta=%.2f dB" % main.delta, "feasible", int(main.feas.sum()), "of", main.K * main.R)
tiny = main.subset("tiny", [0, 1])  # specialist for user 0 + pair {1,2}: 3 users x 2 configs = 11 qubits unpruned
tiny.meta["mu_default"] = 0.1
tiny.save()
print("tiny  feasible", int(tiny.feas.sum()), "of", tiny.K * tiny.R)
import numpy as np
np.set_printoptions(precision=1, suppress=True)
print("P main (dBm), rows=users cols=configs\n", main.P)
