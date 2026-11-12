"""Decision Contract for Q-RIS Scheduler.
========================================
Version: 1.0.0
Defines the formal input and output JSON schema contracts connecting
network management/agentic controllers to the quantum-classical scheduler.
"""
from __future__ import annotations

import hashlib
import json
import time
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class UserRequirement(BaseModel):
    user_id: int = Field(..., description="0-indexed or 1-indexed user identifier")
    coord: List[float] = Field(..., description="[x, y, z] spatial coordinates in meters")
    required_snr_dB: float = Field(..., description="Minimum target SNR in dB")
    app_type: Optional[str] = Field("standard", description="e.g. URLLC, eMBB, voice, video")


class CodebookPattern(BaseModel):
    pattern_id: int = Field(..., description="Identifier of the RIS phase configuration")
    target_users: List[int] = Field(..., description="User indices this pattern was optimized for")
    description: Optional[str] = Field(None, description="e.g. Specialist, Pairwise compromise, Global")


class ScheduleContractRequest(BaseModel):
    """Input Contract: All information the network controller supplies to request a schedule."""
    version: str = Field("1.0.0", description="Contract schema version")
    request_id: str = Field(..., description="Unique idempotency and tracking identifier")
    scenario_name: str = Field("5U_A", description="Network scenario identifier")
    users: List[UserRequirement] = Field(..., description="Active mobile users in this frame")
    mu: float = Field(0.10, ge=0.0, le=2.0, description="Normalized slot / reconfiguration cost overhead")
    p_cap_dBm: float = Field(45.0, description="Base station maximum transmit power cap in dBm")
    solver_preference: Literal["auto", "qaoa", "exact", "transferred_qaoa", "milp", "greedy"] = Field(
        "auto", description="Preferred solver strategy"
    )
    custom_codebook: Optional[List[CodebookPattern]] = Field(
        None, description="Optional custom codebook; if None, automatically generated"
    )
    seed: int = Field(42, description="Channel realization random seed")


class UserAllocation(BaseModel):
    user_id: int
    power_dBm: float
    energy_mJ: float
    required_snr_dB: float
    achieved_snr_dB: float
    snr_margin_dB: float
    snr_check_passed: bool


class SlotAllocation(BaseModel):
    slot_index: int
    pattern_id: int
    pattern_type: str
    users: List[UserAllocation]
    slot_energy_mJ: float


class ScheduleVerification(BaseModel):
    all_passed: bool
    total_users_checked: int
    users_satisfied: int
    power_cap_respected: bool
    max_power_used_dBm: float


class ScheduleContractResponse(BaseModel):
    """Output Contract: The deterministic, independently verified schedule returned to the controller."""
    version: str = Field("1.0.0", description="Contract schema version")
    request_id: str
    timestamp: float = Field(default_factory=time.time)
    status: Literal["optimal", "suboptimal", "fallback_used", "failed"] = "optimal"
    solver_used: str
    fallback_triggered: bool = False
    fallback_reason: Optional[str] = None
    qubits_required: int
    slots: List[SlotAllocation]
    dropped_users: List[int]
    total_energy_mJ: float
    baseline_energy_mJ: float
    energy_savings_pct: float
    airtime_ms: int
    mu_overhead_mJ: float
    break_even_status: str
    verification: ScheduleVerification
    audit_hash: str
    solve_time_ms: float

    @classmethod
    def compute_hash(cls, req_id: str, slots_data: Any, total_e: float) -> str:
        payload = json.dumps([req_id, slots_data, round(total_e, 4)], sort_keys=True)
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


def get_contract_schemas() -> Dict[str, Any]:
    """Return JSON schemas for validation and API documentation."""
    return {
        "version": "1.0.0",
        "input_schema": ScheduleContractRequest.model_json_schema(),
        "output_schema": ScheduleContractResponse.model_json_schema(),
    }
