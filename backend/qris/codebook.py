"""Automated Codebook Generator for Q-RIS.
==========================================
Generates diverse, high-performance RIS phase configurations algorithmically
from arbitrary user scenarios, eliminating hand-picked codebook weaknesses.
"""
from __future__ import annotations

import itertools
from typing import List, Tuple
import numpy as np

from . import ris_core as rc


def generate_automated_codebook(
    h_d: np.ndarray,
    h_r: np.ndarray,
    users: list[dict],
    req_snr_dB: np.ndarray,
    R: int = 3,
    seed: int = 42,
    opt_iters: int = 150,
) -> Tuple[np.ndarray, List[List[int]], List[str]]:
    """Automatically constructs an R-configuration codebook from user geometry & channels.

    Returns:
        e: (R, N) complex unit-modulus phases.
        subsets: List of user index lists corresponding to each configuration.
        descriptions: Human-readable pattern roles (e.g. 'Specialist U1', 'Pairwise U2+U3', 'All-Users Compromise').
    """
    K = len(users)
    N = h_r.shape[1]
    
    # 1. Candidate subset generator
    candidates: List[Tuple[List[int], str]] = []
    
    # A. Global compromise (all active users) -- always included for baseline compatibility
    all_users = list(range(K))
    candidates.append((all_users, "Global Compromise (All Users)"))
    
    # B. Specialist candidates: single users sorted by SNR requirement
    sorted_by_req = sorted(range(K), key=lambda k: req_snr_dB[k], reverse=True)
    for k in sorted_by_req[:min(K, 3)]:
        candidates.append(([k], f"Specialist (User {k+1})"))
        
    # C. Pairwise candidates: pairs of users
    if K >= 2:
        for pair in itertools.combinations(range(K), 2):
            candidates.append((list(pair), f"Pairwise ({pair[0]+1}+{pair[1]+1})"))
            
    # Deduplicate candidate subsets
    seen = set()
    unique_candidates = []
    for s, desc in candidates:
        key = tuple(sorted(s))
        if key not in seen:
            seen.add(key)
            unique_candidates.append((s, desc))
            
    # 2. Optimize phases for each unique candidate subset
    optimized_patterns = []
    for idx, (subset, desc) in enumerate(unique_candidates):
        e_pat = rc.optimise_phases(h_d, h_r, subset, seed=seed * 100 + idx, iters=opt_iters)
        # Compute achieved gain across all users
        g_all = rc.effective_gain(h_d, h_r, e_pat)
        # Score the pattern: sum of log SNR gains for its targeted subset
        snr_linear = np.abs(g_all[subset])**2 * 100.0
        score = float(np.sum(np.log2(1.0 + snr_linear)))
        optimized_patterns.append({
            "subset": subset,
            "desc": desc,
            "phases": e_pat,
            "score": score,
            "is_global": (len(subset) == K)
        })
        
    # 3. Codebook Selection Strategy:
    # Always include the global compromise configuration.
    # Select R - 1 additional configurations maximizing diversity / target coverage.
    selected = [p for p in optimized_patterns if p["is_global"]][:1]
    remaining = [p for p in optimized_patterns if not p["is_global"]]
    
    # Sort remaining by score
    remaining.sort(key=lambda p: p["score"], reverse=True)
    
    # Greedily pick patterns that cover different users
    covered_users = set()
    for p in remaining:
        if len(selected) >= R:
            break
        # Prefer patterns covering novel users
        subset_set = set(p["subset"])
        if not subset_set.issubset(covered_users) or len(selected) + len(remaining) <= R:
            selected.append(p)
            covered_users.update(subset_set)
            
    # If still need more to reach R, fill with highest scoring remaining
    for p in remaining:
        if len(selected) >= R:
            break
        if p not in selected:
            selected.append(p)
            
    # Sort selected so single/pair configs come first, global compromise comes last
    selected.sort(key=lambda p: len(p["subset"]))
    
    e_out = np.stack([p["phases"] for p in selected])
    subsets_out = [p["subset"] for p in selected]
    desc_out = [p["desc"] for p in selected]
    
    return e_out, subsets_out, desc_out
