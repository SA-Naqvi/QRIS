"""Frozen problem instance: channels, codebook, power matrix. Built once, saved to npz."""
from __future__ import annotations

import itertools
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from . import ris_core as rc

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
P_CAP = 45.0  # dBm, repo power_range upper end
SLOT_MS = 1.0  # one frame slot = 1 ms -> energy[mJ] = P[W] * 1 ms

# Scenario users, copied from fyp/scenario.py (5U_A and 3U). Required SNR comes from
# fyp/required_snr_values.json at build time and is frozen into the npz.
SCENARIOS = {
    "5U_A": [
        {"id": 1, "coord": (20, 5, 1.5), "app": "AR/VR", "csi": {"blockage": "non_blocked", "los": "LoS", "fading": "Rician", "K_factor_dB": 12}},
        {"id": 2, "coord": (30, -10, 1.5), "app": "Voice call", "csi": {"blockage": "non_blocked", "los": "LoS", "fading": "Rician", "K_factor_dB": 12}},
        {"id": 3, "coord": (200, 40, 1.5), "app": "4K video", "csi": {"blockage": "blocked", "los": "NLoS", "fading": "Rayleigh"}},
        {"id": 4, "coord": (250, -60, 1.5), "app": "HD video", "csi": {"blockage": "blocked", "los": "NLoS", "fading": "Rayleigh"}},
        {"id": 5, "coord": (300, 30, 1.5), "app": "Audio streaming", "csi": {"blockage": "blocked", "los": "NLoS", "fading": "Rayleigh"}},
    ],
}
FALLBACK_REQ = {"5U_A": [25, 3, 20, 15, 5]}


def load_required_snr(scenario: str, n: int) -> list[float]:
    f = ROOT.parents[1] / "fyp" / "required_snr_values.json"
    try:
        users = json.loads(f.read_text())["scenarios"][scenario]["users"]
        by_id = {u["id"]: u["calculated_req_snr_dB"] for u in users}
        return [float(by_id[i + 1]) for i in range(n)]
    except Exception:
        return [float(x) for x in FALLBACK_REQ[scenario][:n]]


@dataclass
class Instance:
    name: str
    scenario: str
    seed: int
    users: list[dict]
    req_snr_dB: np.ndarray            # (K,)
    codebook_users: list[list[int]]   # which users each configuration was tuned for
    e: np.ndarray                     # (R, N) complex unit-modulus phases
    g: np.ndarray                     # (R, K) complex effective gain
    h_d: np.ndarray                   # (K,)
    H: np.ndarray                     # (N,)
    h_1: np.ndarray                   # (K, N)
    P_raw: np.ndarray                 # (K, R) dBm before offset
    delta: float                      # link-budget offset (dB) -- calibration, not physics
    meta: dict = field(default_factory=dict)

    @property
    def K(self) -> int: return len(self.users)
    @property
    def R(self) -> int: return self.e.shape[0]
    @property
    def P(self) -> np.ndarray: return self.P_raw + self.delta
    @property
    def feas(self) -> np.ndarray: return self.P <= P_CAP + 1e-9
    @property
    def c(self) -> np.ndarray:
        """Normalised linear cost: fraction of the power cap (0, 1] for feasible cells."""
        return np.where(self.feas, 10 ** ((self.P - P_CAP) / 10), np.nan)

    def save(self, path: Path | None = None):
        path = path or DATA / f"instance_{self.name}.npz"
        path.parent.mkdir(exist_ok=True, parents=True)
        np.savez_compressed(path, req=self.req_snr_dB, e=self.e, g=self.g, h_d=self.h_d, H=self.H,
                            h_1=self.h_1, P_raw=self.P_raw, delta=self.delta,
                            meta=json.dumps({**self.meta, "name": self.name, "scenario": self.scenario,
                                             "seed": self.seed, "users": self.users,
                                             "codebook_users": self.codebook_users}))

    @staticmethod
    def load(name: str) -> "Instance":
        z = np.load(DATA / f"instance_{name}.npz", allow_pickle=False)
        meta = json.loads(str(z["meta"]))
        users = meta.pop("users")
        for u in users:
            u["coord"] = tuple(u["coord"])
        return Instance(name=meta.pop("name"), scenario=meta.pop("scenario"), seed=meta.pop("seed"),
                        users=users, req_snr_dB=z["req"], codebook_users=meta.pop("codebook_users"),
                        e=z["e"], g=z["g"], h_d=z["h_d"], H=z["H"], h_1=z["h_1"],
                        P_raw=z["P_raw"], delta=float(z["delta"]), meta=meta)

    def subset(self, name: str, cols: list[int]) -> "Instance":
        """A smaller instance keeping only some configurations (used for `tiny`)."""
        return Instance(name=name, scenario=self.scenario, seed=self.seed, users=self.users,
                        req_snr_dB=self.req_snr_dB, codebook_users=[self.codebook_users[i] for i in cols],
                        e=self.e[cols], g=self.g[cols], h_d=self.h_d, H=self.H, h_1=self.h_1,
                        P_raw=self.P_raw[:, cols], delta=self.delta, meta=dict(self.meta))


def build(name: str, scenario: str, user_idx: list[int], seed: int, codebook_users: list[list[int]],
          target_best_dBm: float = 26.5, opt_iters: int = 300) -> Instance:
    users = [SCENARIOS[scenario][i] for i in user_idx]
    req = np.array(load_required_snr(scenario, len(SCENARIOS[scenario])))[user_idx]
    h_d, H, h_1 = rc.draw_channels(users, seed)
    h_r = rc.cascaded(H, h_1)
    e = np.stack([rc.optimise_phases(h_d, h_r, s, seed=seed * 100 + i, iters=opt_iters)
                  for i, s in enumerate(codebook_users)])
    g = np.stack([rc.effective_gain(h_d, h_r, e[r]) for r in range(len(e))])  # (R, K)
    P_raw = rc.required_power_dBm(g, req)
    delta = float(target_best_dBm - np.median(P_raw.min(axis=1)))
    # the repo's current behaviour: one phase vector tuned for ALL users
    e_all = rc.optimise_phases(h_d, h_r, list(range(len(users))), seed=seed * 100 + 99, iters=opt_iters)
    P_all_raw = rc.required_power_dBm(rc.effective_gain(h_d, h_r, e_all)[None, :], req)[:, 0]
    return Instance(name, scenario, seed, users, req, codebook_users, e, g, h_d, H, h_1, P_raw, delta,
                    {"user_idx": user_idx, "target_best_dBm": target_best_dBm, "P_cap_dBm": P_CAP,
                     "P_all_raw": P_all_raw.tolist()})


def all_codebooks(K: int, R: int):
    subsets = [list(s) for n in range(1, K + 1) for s in itertools.combinations(range(K), n)]
    return [list(cb) for cb in itertools.combinations(subsets, R)]
