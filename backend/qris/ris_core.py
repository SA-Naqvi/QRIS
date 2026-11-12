"""RIS channel model + codebook builder.

Channel generation mirrors fyp/scenario.py (generate_csi) and fyp/tools.py
(_prepare_channel_data_all). The phase optimiser maximises the same sum-rate
objective as RISAlgorithms.manifold_optimization_adam_multi but is vectorised
(no per-element Python loop). Constants are copied from fyp/config.py; this
module never imports that file (it contains an API key).
"""
from __future__ import annotations

import numpy as np

SIM = {
    "bs_coord": (0, 0, 10),
    "ris_coord": (50, 0, 10),
    "ris_elements": 128,
    "noise_power_dBm": -94.0,
    "PL0_dB": 100.0,
    "gamma": 3.5,
}


def _dist(a, b) -> float:
    return float(np.linalg.norm(np.array(a, float) - np.array(b, float)))


def _pathloss(d: float) -> float:
    return SIM["PL0_dB"] + 10 * SIM["gamma"] * np.log10(d)


def generate_direct_channel(user: dict) -> complex:
    """Effective direct component, same recipe as scenario.generate_csi."""
    pl_bs = _pathloss(_dist(user["coord"], SIM["bs_coord"]))
    pl_ris = _pathloss(_dist(user["coord"], SIM["ris_coord"]))
    csi = user["csi"]
    if csi["fading"] == "Rician":
        K = 10 ** (csi.get("K_factor_dB", 6) / 10)
        h_los = np.exp(1j * 2 * np.pi * np.random.rand())
        h_nlos = (np.random.randn() + 1j * np.random.randn()) / np.sqrt(2)
        h = np.sqrt(K / (K + 1)) * h_los + np.sqrt(1 / (K + 1)) * h_nlos
    else:
        h = (np.random.randn() + 1j * np.random.randn()) / np.sqrt(2)
    if csi["blockage"] == "blocked":
        h *= 0.1
    ris_phase = np.exp(1j * 2 * np.pi * np.random.rand(SIM["ris_elements"]))
    h_ris = np.sum(ris_phase) / np.sqrt(SIM["ris_elements"])
    return complex(h * 10 ** (-pl_bs / 20) + h_ris * 10 ** (-pl_ris / 20))


def draw_channels(users: list[dict], seed: int):
    """Seeded draw of h_d (K,), H (N,), h_1 (K,N). Call once and persist."""
    np.random.seed(seed)
    N = SIM["ris_elements"]
    h_d = np.array([generate_direct_channel(u) for u in users])
    h_1 = (np.random.randn(len(users), N) + 1j * np.random.randn(len(users), N)) / np.sqrt(2)
    H = (np.random.randn(N) + 1j * np.random.randn(N)) / np.sqrt(2)
    return h_d, H, h_1


def cascaded(H: np.ndarray, h_1: np.ndarray) -> np.ndarray:
    """h_r[k, n] = h_1[k, n] * H[n]   (cf. RISAlgorithms.compute_cascaded_channel)."""
    return h_1 * H[None, :]


def effective_gain(h_d: np.ndarray, h_r: np.ndarray, e: np.ndarray) -> np.ndarray:
    """g[k] = h_d[k] + h_r[k] . e   (cf. compute_effective_channel)."""
    return h_d + h_r @ e


def optimise_phases(h_d, h_r, users_idx, seed, iters=300, lr=0.05) -> np.ndarray:
    """Adam ascent on theta for sum_k log2(1 + |g_k|^2 / sigma), k in subset.

    Uses a normalised gain so the log is well conditioned (the repo's channels
    are ~1e-5; the optimum of sum log(1+snr) is scale-dependent, so we fix the
    SNR operating point at 20 dB for the strongest user in the subset)."""
    rng = np.random.default_rng(seed)
    N = h_r.shape[1]
    hd = h_d[users_idx]
    hr = h_r[users_idx]
    # per-user normalisation so every user in the subset matters comparably
    norm = 1.0 / (np.abs(hd) + np.abs(hr).mean(1) * np.sqrt(N) + 1e-15)
    hd_n, hr_n = hd * norm, hr * norm[:, None]
    theta = rng.uniform(0, 2 * np.pi, N)
    m = np.zeros(N)
    v = np.zeros(N)
    for t in range(1, iters + 1):
        e = np.exp(1j * theta)
        g = hd_n + hr_n @ e
        snr = np.abs(g) ** 2 * 100.0
        w = 100.0 / (1.0 + snr) / np.log(2)                       # (K,)
        d = 2 * np.real(1j * hr_n * e[None, :] * np.conj(g)[:, None])  # (K,N)
        grad = (w[:, None] * d).sum(0)
        m = 0.9 * m + 0.1 * grad
        v = 0.999 * v + 0.001 * grad**2
        theta = np.mod(theta + lr * (m / (1 - 0.9**t)) / (np.sqrt(v / (1 - 0.999**t)) + 1e-8), 2 * np.pi)
    return np.exp(1j * theta)


def required_power_dBm(g: np.ndarray, req_snr_dB: np.ndarray) -> np.ndarray:
    """P[k, r] (dBm, before the link-budget offset) so that SNR_k == req_k.

    SNR is exactly linear in power for fixed phases:
        P_dBm = req + noise_dBm - 20 log10 |g|
    g has shape (R, K)."""
    return req_snr_dB[:, None] + SIM["noise_power_dBm"] - 20 * np.log10(np.abs(g).T + 1e-30)


def achieved_snr_dB(p_dBm: float, gain: complex, delta: float) -> float:
    """Independent verification: SNR actually reached at power p (offset-adjusted)."""
    return float(p_dBm + 20 * np.log10(abs(gain) + 1e-30) - SIM["noise_power_dBm"] - delta)
