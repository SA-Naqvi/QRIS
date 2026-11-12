"""Audit Log Store for Q-RIS.
============================
Records every network scheduling decision with instance hash, solver used,
energy metrics, baseline comparison, and independent SNR verification status.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from .contract import ScheduleContractResponse
from .instance import ROOT

AUDIT_FILE = ROOT / "results" / "audit_log.jsonl"
_LOCK = threading.Lock()


class AuditLog:
    """Thread-safe persistent audit logger."""

    @classmethod
    def record(
        cls,
        resp: ScheduleContractResponse,
        scenario: str = "5U_A",
        event_name: str = "Periodic Optimization",
        active_user_ids: List[int] | None = None
    ) -> Dict[str, Any]:
        AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
        entry = {
            "timestamp": datetime.fromtimestamp(resp.timestamp).isoformat(),
            "request_id": resp.request_id,
            "scenario": scenario,
            "event": event_name,
            "active_users": active_user_ids or [],
            "solver_used": resp.solver_used,
            "fallback_triggered": resp.fallback_triggered,
            "fallback_reason": resp.fallback_reason,
            "qubits": resp.qubits_required,
            "slots_used": len(resp.slots),
            "airtime_ms": resp.airtime_ms,
            "energy_mJ": resp.total_energy_mJ,
            "baseline_mJ": resp.baseline_energy_mJ,
            "savings_pct": resp.energy_savings_pct,
            "snr_verified": resp.verification.all_passed,
            "audit_hash": resp.audit_hash,
            "solve_time_ms": resp.solve_time_ms
        }
        with _LOCK:
            with open(AUDIT_FILE, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry) + "\n")
        return entry

    @classmethod
    def get_history(cls, limit: int = 50) -> List[Dict[str, Any]]:
        if not AUDIT_FILE.exists():
            return []
        entries = []
        with _LOCK:
            with open(AUDIT_FILE, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line:
                        try:
                            entries.append(json.loads(line))
                        except Exception:
                            continue
        return entries[-limit:][::-1]

    @classmethod
    def get_summary(cls) -> Dict[str, Any]:
        history = cls.get_history(limit=500)
        if not history:
            return {
                "total_decisions": 0, "cumulative_energy_saved_mJ": 0.0,
                "mean_savings_pct": 0.0, "verification_rate_pct": 100.0,
                "solver_breakdown": {}
            }
        tot_saved = sum(max(0.0, e["baseline_mJ"] - e["energy_mJ"]) for e in history)
        savings = [e["savings_pct"] for e in history]
        verified_count = sum(1 for e in history if e["snr_verified"])
        breakdown = {}
        for e in history:
            s = e["solver_used"]
            breakdown[s] = breakdown.get(s, 0) + 1
        return {
            "total_decisions": len(history),
            "cumulative_energy_saved_mJ": round(tot_saved, 2),
            "mean_savings_pct": round(float(sum(savings) / len(savings)), 1),
            "verification_rate_pct": round(float(verified_count / len(history) * 100), 1),
            "solver_breakdown": breakdown
        }
