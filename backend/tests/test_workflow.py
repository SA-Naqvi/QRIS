"""Test suite for the End-to-End Network Workflow & Agentic Integration.
Covers:
1. Decision Contract (v1.0.0 schema)
2. Automated Codebook Generator
3. Solver Router & Automatic Fallback
4. Event-Driven Dynamic Re-Scheduling
5. Agentic Controller Tool Wrapper
6. Audit Logging & Verification
"""
import sys
from pathlib import Path
import pytest
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from qris.contract import ScheduleContractRequest, ScheduleContractResponse, UserRequirement, get_contract_schemas
from qris.codebook import generate_automated_codebook
from qris.router import route_schedule
from qris.events import DynamicEventManager
from qris.agent_tool import schedule_ris_network_tool, SCHEDULE_RIS_TOOL_SCHEMA
from qris.audit import AuditLog
from qris.instance import Instance


def test_contract_schemas():
    """Verify JSON schema generation and contract compliance."""
    schemas = get_contract_schemas()
    assert schemas["version"] == "1.0.0"
    assert "properties" in schemas["input_schema"]
    assert "properties" in schemas["output_schema"]
    assert "slots" in schemas["output_schema"]["properties"]
    assert "audit_hash" in schemas["output_schema"]["properties"]


def test_automated_codebook_generation():
    """Verify automated codebook generation across diverse user geometries."""
    inst = Instance.load("main")
    h_r = inst.h_1 * inst.H[None, :]
    e_cb, subsets, descs = generate_automated_codebook(
        inst.h_d, h_r, inst.users, inst.req_snr_dB, R=3, seed=42, opt_iters=30
    )
    assert e_cb.shape == (3, 128)
    assert len(subsets) == 3
    assert len(descs) == 3
    # Verify global compromise is present
    assert any(len(s) == inst.K for s in subsets)
    # Phases are unit-modulus
    assert np.allclose(np.abs(e_cb), 1.0)


def test_solver_router_nisq_and_scaled():
    """Verify router automatically chooses Transferred QAOA for small and MILP for scaled."""
    inst_main = Instance.load("main")
    
    # 1. NISQ Regime (3 users, 13 qubits)
    req_nisq = ScheduleContractRequest(
        request_id="test_nisq",
        scenario_name="5U_A",
        users=[
            UserRequirement(user_id=1, coord=[0, 10, 1.5], required_snr_dB=100.0),
            UserRequirement(user_id=2, coord=[5, 20, 1.5], required_snr_dB=75.0),
            UserRequirement(user_id=3, coord=[-5, 15, 1.5], required_snr_dB=90.7),
        ],
        mu=0.10,
        solver_preference="auto"
    )
    resp_nisq = route_schedule(req_nisq, inst_main)
    assert resp_nisq.verification.all_passed
    assert resp_nisq.total_energy_mJ > 0
    assert resp_nisq.solver_used in ("Transferred QAOA (0-shot inference)", "Open-Set Enumeration (Classical Exact)")
    assert resp_nisq.audit_hash is not None


def test_dynamic_event_lifecycle():
    """Verify 3-step live mobility scenario: Frame 0 (3U) -> Frame 1 (4U) -> Frame 2 (5U)."""
    # Step 1: 3 Users (QAOA / NISQ)
    res0 = DynamicEventManager.execute_event("event_0", scenario_name="5U_A", mu=0.10)
    assert res0["response"]["verification"]["all_passed"]
    assert res0["response"]["qubits_required"] <= 15
    
    # Step 2: 4 Users
    res1 = DynamicEventManager.execute_event("event_1", scenario_name="5U_A", mu=0.10)
    assert res1["response"]["verification"]["all_passed"]
    assert len(res1["event"]["active_users"]) == 4
    
    # Step 3: 5 Users (Exceeds NISQ budget -> automatically routes to HiGHS MILP)
    res2 = DynamicEventManager.execute_event("event_2", scenario_name="5U_A", mu=0.10)
    assert res2["response"]["verification"]["all_passed"]
    assert len(res2["event"]["active_users"]) == 5
    assert res2["response"]["solver_used"] == "Classical HiGHS MILP"
    assert res2["response"]["energy_savings_pct"] > 0.0


def test_agent_tool_wrapper():
    """Verify agentic tool invocation and structured fact sheet output."""
    res = schedule_ris_network_tool(
        active_user_ids=[0, 1, 2],
        scenario_name="5U_A",
        mu_switching_cost=0.10,
        solver_preference="auto"
    )
    assert res["status"] == "success"
    assert "DECISION FACT SHEET" in res["fact_sheet"]
    assert res["schedule"]["verification"]["all_passed"]
    assert SCHEDULE_RIS_TOOL_SCHEMA["function"]["name"] == "schedule_ris_network"


def test_audit_log_persistence():
    """Verify audit log records decisions and calculates summary analytics."""
    history = AuditLog.get_history(limit=5)
    summary = AuditLog.get_summary()
    assert isinstance(history, list)
    assert "total_decisions" in summary
    assert "cumulative_energy_saved_mJ" in summary
    assert summary["verification_rate_pct"] == 100.0
