"""Agentic RIS Controller Tool Wrapper for Q-RIS.
==================================================
Exposes the quantum-classical scheduler as an agentic tool compatible with
LangGraph, LangChain, and OpenAI/Cerebras function-calling schemas.
The agentic controller calls this tool to optimize multi-slot RIS reflector
configurations instead of selecting a single static compromise vector.
"""
from __future__ import annotations

import json
import uuid
from typing import Any, Dict, List, Optional
import numpy as np

from .contract import ScheduleContractRequest, ScheduleContractResponse, UserRequirement
from .instance import Instance, SCENARIOS, load_required_snr, build as build_inst
from .router import route_schedule
from .audit import AuditLog
from .codebook import generate_automated_codebook


# Tool schema for OpenAI, Cerebras, and Anthropic function calling
SCHEDULE_RIS_TOOL_SCHEMA = {
    "type": "function",
    "function": {
        "name": "schedule_ris_network",
        "description": (
            "Energy-aware quantum-classical scheduler for 6G Reconfigurable Intelligent Surface (RIS) infrastructure. "
            "Schedules which reflector configurations are active in each time slot and which users each slot serves, "
            "minimizing RF transmit power and switching overhead subject to user SNR targets and a 45 dBm power cap."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "scenario_name": {
                    "type": "string",
                    "description": "Cell scenario identifier (e.g., '5U_A', '3U', '5U_B')",
                    "default": "5U_A"
                },
                "active_user_ids": {
                    "type": "array",
                    "items": {"type": "integer"},
                    "description": "List of active user indices (0-indexed, e.g. [0, 1, 2])"
                },
                "mu_switching_cost": {
                    "type": "number",
                    "description": "Normalized cost per active time-slot / reconfiguration overhead",
                    "default": 0.10
                },
                "solver_preference": {
                    "type": "string",
                    "enum": ["auto", "transferred_qaoa", "exact", "milp", "greedy"],
                    "description": "Solver preference ('auto' selects Transferred QAOA for <= 15 qubits, MILP for > 15 qubits)",
                    "default": "auto"
                }
            },
            "required": ["active_user_ids"]
        }
    }
}


def schedule_ris_network_tool(
    active_user_ids: List[int],
    scenario_name: str = "5U_A",
    mu_switching_cost: float = 0.10,
    solver_preference: str = "auto",
    seed: int = 42
) -> Dict[str, Any]:
    """Callable agent tool: executes the decision contract and returns verified schedule telemetry."""
    full_users = SCENARIOS.get(scenario_name, SCENARIOS["5U_A"])
    full_req_snr = load_required_snr(scenario_name, len(full_users))
    
    # Filter active users
    active_users = [full_users[i] for i in active_user_ids]
    active_reqs = [full_req_snr[i] for i in active_user_ids]
    
    # Automatically generate codebook
    from . import ris_core as rc
    h_d, H, h_1 = rc.draw_channels(active_users, seed)
    h_r = rc.cascaded(H, h_1)
    e_cb, cb_subsets, cb_descs = generate_automated_codebook(
        h_d, h_r, active_users, np.array(active_reqs), R=3, seed=seed
    )
    
    inst = build_inst(
        name=f"agent_call_{uuid.uuid4().hex[:6]}",
        scenario=scenario_name,
        user_idx=active_user_ids,
        seed=seed,
        codebook_users=cb_subsets,
        opt_iters=100
    )
    
    user_specs = [
        UserRequirement(
            user_id=i + 1,
            coord=list(full_users[i]["coord"]),
            required_snr_dB=float(full_req_snr[i]),
            app_type=full_users[i]["app"]
        )
        for i in active_user_ids
    ]
    
    req = ScheduleContractRequest(
        version="1.0.0",
        request_id=f"agent_{uuid.uuid4().hex[:8]}",
        scenario_name=scenario_name,
        users=user_specs,
        mu=mu_switching_cost,
        solver_preference=solver_preference, # type: ignore
        seed=seed
    )
    
    # Route and solve
    resp: ScheduleContractResponse = route_schedule(req, inst)
    
    # Log to audit history
    AuditLog.record(
        resp=resp,
        scenario=scenario_name,
        event_name="Agent Autonomous Decision",
        active_user_ids=[i + 1 for i in active_user_ids]
    )
    
    # Build clean fact sheet for the LLM
    fact_sheet = (
        f"DECISION FACT SHEET [ID: {resp.request_id}]\n"
        f"- Active Users: {len(active_user_ids)} users ({[i+1 for i in active_user_ids]})\n"
        f"- Solver Executed: {resp.solver_used} ({resp.solve_time_ms} ms)\n"
        f"- Allocation: {len(resp.slots)} slots used, {len(resp.dropped_users)} dropped\n"
        f"- RF Transmit Energy: {resp.total_energy_mJ} mJ (vs {resp.baseline_energy_mJ} mJ single-vector baseline)\n"
        f"- Energy Saved: {resp.energy_savings_pct}%\n"
        f"- Frame Airtime: {resp.airtime_ms} ms\n"
        f"- Physical Verification: {'PASSED (All users meet SNR targets under 45 dBm cap)' if resp.verification.all_passed else 'FAILED'}\n"
        f"- Audit Hash: {resp.audit_hash}"
    )
    
    return {
        "status": "success",
        "fact_sheet": fact_sheet,
        "schedule": resp.model_dump(),
        "tool_schema": SCHEDULE_RIS_TOOL_SCHEMA
    }
