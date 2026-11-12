"""Plain-language explanation of a schedule. LM Studio (OpenAI-compatible, local) with a template fallback.

Only a short fact sheet derived from the result JSON is sent, and only to localhost.
LLM answers are cached in results/explain_*.json; fallback text is never cached.
"""
from __future__ import annotations

import hashlib
import json
import os
import re

import httpx

from .instance import ROOT

LM_URL = os.environ.get("LMSTUDIO_URL", "http://localhost:1234/v1")
CACHE = ROOT / "results"


def lmstudio_models() -> list[str]:
    try:
        r = httpx.get(f"{LM_URL}/models", timeout=2.0)
        return [m["id"] for m in r.json().get("data", []) if "embed" not in m["id"].lower()]
    except Exception:
        return []


def facts(sched: dict, ctx: dict) -> str:
    """Compact, 1-indexed fact sheet. The model is told to use nothing else."""
    lines = []
    for i, s in enumerate(sched["slots"], 1):
        cfg = "the all-users pattern" if s["config"] == "all" else f"pattern {s['config']}"
        us = "; ".join(f"user {u['user'] + 1} at {u['power_dBm']:.1f} dBm ({u['energy_mJ']:.2f} mJ)" for u in s["users"])
        lines.append(f"Slot {i} holds {cfg} and serves {us}. Slot energy {s['energy_mJ']:.2f} mJ.")
    if sched["dropped"]:
        lines.append("Dropped users (no pattern reaches them under the 45 dBm cap): " + ", ".join(str(d + 1) for d in sched["dropped"]) + ".")
    else:
        lines.append("No user is dropped.")
    lines.append(f"Total this frame: {sched['energy_mJ']:.2f} mJ in {sched['n_slots']} slot(s).")
    if ctx.get("repo_energy_mJ"):
        lines.append(f"Baseline: one pattern for all users in a single slot uses {ctx['repo_energy_mJ']:.2f} mJ.")
    return "\n".join(lines)


def template(sched: dict, ctx: dict) -> str:
    base = facts(sched, ctx).replace("\n", " ")
    sav = ""
    if ctx.get("repo_energy_mJ") and sched["energy_mJ"] < ctx["repo_energy_mJ"]:
        sav = f" That saves {100 * (1 - sched['energy_mJ'] / ctx['repo_energy_mJ']):.0f}% energy at the price of {sched['n_slots'] - 1} extra slot(s)."
    return base + sav


def explain(sched: dict, ctx: dict, model: str | None = None) -> dict:
    key = hashlib.sha1(json.dumps([facts(sched, ctx), model], sort_keys=True).encode()).hexdigest()[:12]
    f = CACHE / f"explain_{key}.json"
    if f.exists():
        return json.loads(f.read_text())
    out = {"source": "template", "model": None, "text": template(sched, ctx)}
    models = lmstudio_models()
    if not models:
        out["note"] = "LM Studio is not reachable on localhost:1234, so this is template text."
        return out
    use = model if model in models else next((m for m in models if "4b" in m), models[0])
    prompt = ("You are explaining a 6G scheduling decision to a network operator.\n"
              "Write 4 to 5 plain sentences: who shares which slot, what it saves against the baseline, "
              "what the extra slot costs, and whether anyone is dropped. Use ONLY the facts below, number users "
              "as given, do not guess reasons that are not stated, and do not add numbers. "
              "The cost of an extra slot is one pattern switch (time), never energy; slot energies are already part of the total.\n\n"
              f"{facts(sched, ctx)}\n\n/no_think")
    try:
        r = httpx.post(f"{LM_URL}/chat/completions", timeout=90.0, json={
            "model": use, "temperature": 0.2, "max_tokens": 400,
            "messages": [{"role": "user", "content": prompt}]})
        text = r.json()["choices"][0]["message"]["content"]
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()  # Qwen3 reasoning block
        if text:
            out = {"source": "lmstudio", "model": use, "text": text}
            f.write_text(json.dumps(out))
        else:
            out["note"] = "The model returned no text, so this is template text."
    except Exception as ex:
        out["note"] = f"LM Studio call failed ({type(ex).__name__}), so this is template text."
    return out
