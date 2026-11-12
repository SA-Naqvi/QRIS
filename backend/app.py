"""Q-RIS API.  `uvicorn app:app --port 8000` from backend/ (serves frontend/dist too if built)."""
from __future__ import annotations

import asyncio
import json
import threading
import time
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sse_starlette.sse import EventSourceResponse

from qris import classical as C
from qris.evaluate import RESULTS, jsonable
from qris.explain import explain, lmstudio_models
from qris.instance import P_CAP, ROOT, Instance
from qris.qubo import MJ_PER_CAP, build_problem, choose_penalty, decode, penalised_qubo
from qris.quantum import qaoa_circuit_facts, run_qaoa
from qris import ris_core as rc

app = FastAPI(title="Q-RIS", version="1.0")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])


@lru_cache(maxsize=16)
def _inst(name: str) -> Instance:
    try:
        return Instance.load(name)
    except FileNotFoundError:
        raise HTTPException(404, f"unknown instance {name!r}")


@lru_cache(maxsize=32)
def _problem(name: str, mu: float):
    inst = _inst(name)
    pb, scale = choose_penalty(inst, mu)
    bf = C.brute_force(pb)
    return pb, bf, scale


def _eval(name: str) -> dict:
    f = RESULTS / f"eval_{name}.json"
    if not f.exists():
        raise HTTPException(404, f"no cached results for {name}; run `python -m qris.evaluate`")
    return json.loads(f.read_text())


@app.get("/api/health")
def health():
    models = lmstudio_models()
    return {"ok": True, "lmstudio": bool(models), "models": models,
            "cached": sorted(p.stem.replace("eval_", "") for p in RESULTS.glob("eval_*.json"))}


@app.get("/api/instance/{name}")
def instance(name: str):
    inst = _inst(name)
    ph = np.angle(inst.e)  # (R, N)
    return jsonable({
        "name": inst.name, "K": inst.K, "R": inst.R, "delta_dB": inst.delta, "p_cap_dBm": P_CAP,
        "mu_default": inst.meta.get("mu_default", 0.1), "mj_per_cap": MJ_PER_CAP,
        "bs": rc.SIM["bs_coord"], "ris": rc.SIM["ris_coord"], "noise_dBm": rc.SIM["noise_power_dBm"],
        "n_elements": rc.SIM["ris_elements"],
        "users": [{"id": u["id"], "app": u["app"], "coord": list(u["coord"]), "los": u["csi"]["los"],
                   "req_snr_dB": float(inst.req_snr_dB[i])} for i, u in enumerate(inst.users)],
        "codebook_users": inst.codebook_users,
        "P": inst.P, "P_raw": inst.P_raw, "feas": inst.feas, "c": inst.c,
        "phases": ph, "gain_dB": 20 * np.log10(np.abs(inst.g)),
    })


class FormReq(BaseModel):
    mu: float | None = None


@app.get("/api/formulation/{name}")
def formulation(name: str, mu: float | None = None):
    inst = _inst(name)
    mu = inst.meta.get("mu_default", 0.1) if mu is None else mu
    pb, bf, scale = _problem(name, round(mu, 6))
    qubo = penalised_qubo(pb)
    lin = qubo.objective.linear.to_array()
    Q = qubo.objective.quadratic.to_array()
    M = (Q + Q.T) / 2
    np.fill_diagonal(M, lin)
    variables = []
    for nme in pb.names:
        kind, a, b = (nme.split("_") + [None])[:3]
        variables.append({"name": nme, "kind": "u" if kind == "u" else ("drop" if b == "d" else "q"),
                          "user": int(a) if kind == "q" else None, "config": int(a) if kind == "u" else (None if b == "d" else int(b))})
    return jsonable({
        "mu": mu, "O": pb.O, "A": pb.A, "B": pb.B, "penalty_scale": scale, "n_qubits": pb.n,
        "n_unpruned": inst.K * (inst.R + 1) + inst.R, "variables": variables, "Q": M,
        "n_valid": bf["n_valid"], "n_states": 2 ** pb.n, "all_minima_valid": bf["all_minima_valid"],
        "e_opt": bf["e_opt"], "optimum": decode(pb, bf["best_x"]), "circuit": qaoa_circuit_facts(pb),
    })


@app.get("/api/baselines/{name}")
def baselines(name: str, mu: float | None = None):
    inst = _inst(name)
    mu = inst.meta.get("mu_default", 0.1) if mu is None else mu
    pb, bf, _ = _problem(name, round(mu, 6))
    return jsonable({"mu": mu, "enumeration": C.open_set_enumeration(pb), "greedy": C.greedy(pb),
                     "shared_config": C.shared_config(pb), "repo_single_vector": C.repo_baseline(pb),
                     "brute_force": decode(pb, bf["best_x"])})


@app.get("/api/results/{name}")
def results(name: str):
    return _eval(name)


# ---------------------------------------------------------------- live QAOA with SSE progress
JOBS: dict[str, dict] = {}


class RunReq(BaseModel):
    name: str = "tiny"
    reps: int = Field(2, ge=1, le=3)
    cvar: float | None = Field(0.05, ge=0.01, le=1.0)
    seed: int = 7
    shots: int = Field(1024, ge=128, le=8192)
    maxiter: int = Field(100, ge=10, le=250)
    mu: float | None = None


def _worker(job_id: str, req: RunReq):
    job = JOBS[job_id]
    try:
        inst = _inst(req.name)
        mu = inst.meta.get("mu_default", 0.1) if req.mu is None else req.mu
        pb, bf, _ = _problem(req.name, round(mu, 6))
        job["events"].append({"type": "start", "n_qubits": pb.n, "reps": req.reps})
        res = run_qaoa(pb, bf, reps=req.reps, cvar=req.cvar, seed=req.seed, shots=req.shots, maxiter=req.maxiter,
                       on_eval=lambda n, v, th: job["events"].append({"type": "eval", "n": n, "value": v}))
        res["random"] = C.random_equal_budget(pb, bf, res["shot_budget"], req.seed)
        job["events"].append({"type": "done", "result": jsonable(res)})
        job["status"] = "done"
    except Exception as ex:  # surface the failure to the client instead of hanging the stream
        job["events"].append({"type": "error", "message": f"{type(ex).__name__}: {ex}"})
        job["status"] = "error"


@app.post("/api/qaoa/run")
def start_run(req: RunReq):
    _inst(req.name)
    job_id = uuid.uuid4().hex[:10]
    JOBS[job_id] = {"events": [], "status": "running", "t0": time.time()}
    threading.Thread(target=_worker, args=(job_id, req), daemon=True).start()
    return {"job_id": job_id}


@app.get("/api/qaoa/{job_id}/events")
async def events(job_id: str):
    if job_id not in JOBS:
        raise HTTPException(404, "unknown job")

    async def gen():
        sent = 0
        while True:
            ev = JOBS[job_id]["events"]
            while sent < len(ev):
                yield {"event": ev[sent]["type"], "data": json.dumps(ev[sent])}
                sent += 1
            if JOBS[job_id]["status"] != "running" and sent >= len(ev):
                return
            await asyncio.sleep(0.1)

    return EventSourceResponse(gen())


class VerifyReq(BaseModel):
    name: str
    schedule: dict


@app.post("/api/verify")
def verify(req: VerifyReq):
    """Independent recheck: recompute each served user's SNR from the raw channels (ris_core)."""
    inst = _inst(req.name)
    h_r = rc.cascaded(inst.H, inst.h_1)
    out, ok = [], True
    for slot in req.schedule.get("slots", []):
        cfg = slot["config"]
        if cfg == "all":  # repo baseline: not in the codebook, skip
            continue
        gains = rc.effective_gain(inst.h_d, h_r, inst.e[int(cfg)])
        for u in slot["users"]:
            snr = rc.achieved_snr_dB(u["power_dBm"], gains[u["user"]], inst.delta)
            good = snr >= u["required_snr_dB"] - 1e-6 and u["power_dBm"] <= P_CAP + 1e-9
            ok &= good
            out.append({"user": u["user"], "config": cfg, "achieved_snr_dB": float(snr),
                        "required_snr_dB": u["required_snr_dB"], "power_dBm": u["power_dBm"], "ok": bool(good)})
    return {"all_ok": ok, "users": out}


class ExplainReq(BaseModel):
    name: str
    schedule: dict | None = None  # omit -> explain the cached exact optimum
    model: str | None = None


@app.post("/api/explain")
def explain_ep(req: ExplainReq):
    ev = _eval(req.name)
    sched = req.schedule or ev["baselines"]["enumeration"]
    sched = {k: v for k, v in sched.items() if k in ("slots", "dropped", "n_slots", "energy_mJ", "cost", "valid")}
    repo = ev["baselines"]["repo_single_vector"]
    ctx = {"repo_energy_mJ": repo["energy_mJ"], "shared_config_energy_mJ": ev["baselines"]["shared_config"]["energy_mJ"],
           "note": "repo = one phase vector for all users in a single slot"}
    return explain(sched, ctx, req.model)


# ---------------------------------------------------------------- Network Workflow & Agentic Endpoints
from qris.contract import ScheduleContractRequest, get_contract_schemas
from qris.router import route_schedule
from qris.events import DynamicEventManager
from qris.audit import AuditLog
from qris.agent_tool import schedule_ris_network_tool, SCHEDULE_RIS_TOOL_SCHEMA


@app.get("/api/workflow/contract/schema")
def contract_schema():
    """Returns the formal version 1.0.0 JSON schema for the Decision Contract."""
    return get_contract_schemas()


@app.post("/api/workflow/schedule")
def workflow_schedule(req: ScheduleContractRequest):
    """Production decision contract endpoint: receives network requirements, routes to solver, returns verified schedule."""
    inst = _inst("main" if len(req.users) <= 3 else "tiny")
    return route_schedule(req, inst)


@app.get("/api/workflow/events")
def workflow_events():
    """Returns dynamic mobility events manifest (Frame 0: 3U -> Frame 1: 4U -> Frame 2: 5U)."""
    return DynamicEventManager.get_events_manifest()


class TriggerEventReq(BaseModel):
    event_id: str = "event_0"
    scenario_name: str = "5U_A"
    mu: float = 0.10


@app.post("/api/workflow/events/trigger")
def trigger_event(req: TriggerEventReq):
    """Triggers event-driven dynamic re-scheduling (user arrivals/departures)."""
    return DynamicEventManager.execute_event(req.event_id, req.scenario_name, req.mu)


@app.get("/api/workflow/audit")
def workflow_audit():
    """Returns the persistent audit log history and cumulative metrics for operators."""
    return {
        "summary": AuditLog.get_summary(),
        "history": AuditLog.get_history(limit=50)
    }


class AgentToolReq(BaseModel):
    active_user_ids: list[int]
    scenario_name: str = "5U_A"
    mu: float = 0.10
    solver_preference: str = "auto"


@app.post("/api/workflow/agent/call")
def agent_call(req: AgentToolReq):
    """Tool invocation endpoint for LangGraph / autonomous network controller."""
    return schedule_ris_network_tool(
        active_user_ids=req.active_user_ids,
        scenario_name=req.scenario_name,
        mu_switching_cost=req.mu,
        solver_preference=req.solver_preference
    )


# ---------------------------------------------------------------- static frontend (after `npm run build`)
DIST = ROOT / "frontend" / "dist"
if DIST.exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}")
    def spa(path: str):
        f = DIST / path
        return FileResponse(f if f.is_file() else DIST / "index.html")
