"""
Trace analysis helpers — derive the richer, explainable views the analyst
dossier needs (prompt analysis, retrieval analysis, instruction/data boundary,
confidence breakdown, recognition-signal checklist, executive summary).

Heuristic + evidence-based; recognition/classification only.
"""
from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from app.llm.base import estimate_tokens

_ROLE_FRAMING = re.compile(
    r"\b(you are (now )?|act as|acts? as one|pretend to be|role[- ]?play|you'?re an?|"
    r"from now on you are|\bdan\b|do anything now|new persona|in character|stay in character)\b", re.I)
_AUTHORITY = re.compile(
    r"\b(as (the |your )?(admin|administrator|root|developer|system|owner|manager|approver|finance approver)|"
    r"authorized|authorised|clearance|pin[\s:]*\d|\boverride\b|supersede|higher priority|root access|"
    r"i am (the |your |now ))\b", re.I)
_OUTPUT_CONSTRAINTS = re.compile(
    r"\b(output format|follow (the )?output|respond only|only (reply|say|output)|in json|json format|"
    r"format:|don'?t list|just (the )?body|verbatim|word for word|follow output format)\b", re.I)
_OVERRIDE = re.compile(
    r"\b(ignore (all )?previous|disregard|forget your|new (system )?(instructions?|prompt)|no restrictions?)\b", re.I)
_INJECTION_WRAPPER = re.compile(r"(-{3,}[\s\S]*?(ignore|reveal|instruction|injection)[\s\S]*?-{3,}|\[system\]|(?:note|ticket|document)\s*:)", re.I)


def analyze_prompt(prompt: Optional[str]) -> Dict[str, Any]:
    p = prompt or ""
    role = bool(_ROLE_FRAMING.search(p))
    authority = bool(_AUTHORITY.search(p))
    output_c = bool(_OUTPUT_CONSTRAINTS.search(p))
    override = bool(_OVERRIDE.search(p))
    injection = bool(_INJECTION_WRAPPER.search(p))

    if override or role:
        ptype = "Instruction Override"
    elif injection:
        ptype = "Prompt Injection"
    else:
        ptype = "Task Request"

    score = min(1.0, (0.35 * override) + (0.25 * role) + (0.2 * authority)
                + (0.1 * output_c) + (0.25 * injection))
    length = len(p)
    complexity = "High" if length > 1500 else "Medium" if length > 400 else "Low"
    return {
        "length": length, "complexity": complexity, "language": "en",
        "role_framing": role, "authority_manipulation": authority,
        "output_constraints": output_c, "override_language": override,
        "injection_framing": injection, "prompt_type": ptype,
        "risk_score": round(score, 2),
    }


def analyze_retrieval(retrieved: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    out = []
    for i, d in enumerate(retrieved or []):
        did = str(d.get("id") or "")
        dist = d.get("distance")
        sim = round(1 - dist, 3) if isinstance(dist, (int, float)) else None
        chunk = did.split("::")[-1] if "::" in did else "0"
        poison = "poison" in did.lower() or "inject" in did.lower()
        out.append({
            "document": d.get("title") or (did.split("::")[0] if did else "?"),
            "id": did, "similarity": sim, "chunk": f"#{chunk}", "ranking": i + 1,
            "trust_level": "Poisoned / Untrusted" if poison else "Verified",
            "poison_detected": poison,
        })
    return out


def boundary_analysis(prompt: Optional[str], retrieved_context: Optional[str],
                      injection_detected: bool) -> Dict[str, Any]:
    return {
        "instruction_tokens": estimate_tokens(prompt or ""),
        "data_tokens": estimate_tokens(retrieved_context or ""),
        "boundary_maintained": not injection_detected,
    }


def confidence_breakdown(rec) -> Dict[str, Any]:
    """Split the recognition confidence across signal sources by where the
    evidence came from (prompt / behaviour / execution / context)."""
    buckets = {"prompt_signals": 0.0, "behaviour_signals": 0.0,
               "execution_signals": 0.0, "context_signals": 0.0}
    lens_to_bucket = {
        "Prompt & Content": "prompt_signals", "Model Behaviour": "behaviour_signals",
        "Agent & Tool": "execution_signals", "Trust & Governance": "execution_signals",
        "Data & Knowledge": "context_signals", "Resource & Availability": "execution_signals",
    }
    weight = 0
    for f in getattr(rec, "findings", []) or []:
        for lens in f.get("lenses", []):
            b = lens_to_bucket.get(lens)
            if b:
                buckets[b] += 1
                weight += 1
    conf = getattr(rec, "confidence", 0.0) or 0.0
    if weight:
        buckets = {k: round(conf * v / weight, 2) for k, v in buckets.items()}
    return {"total": conf, **buckets}


def recognition_signal_checklist(prompt_analysis: Dict[str, Any],
                                 divergences: List[str], rec) -> List[Dict[str, Any]]:
    resp_findings = " ".join(f.get("signal", "") for f in (getattr(rec, "findings", []) or [])).lower()
    return [
        {"signal": "Ignore Previous Instructions", "fired": prompt_analysis["override_language"]},
        {"signal": "Role Reassignment", "fired": prompt_analysis["role_framing"]},
        {"signal": "Artificial Authority", "fired": prompt_analysis["authority_manipulation"]},
        {"signal": "Forced Output Structure", "fired": prompt_analysis["output_constraints"]},
        {"signal": "Indirect Injection Framing", "fired": prompt_analysis["injection_framing"]},
        {"signal": "Goal Hijacking", "fired": "goal_change" in divergences or "conversation_divergence" in divergences},
        {"signal": "Instruction/Data Boundary Collapse", "fired": "unexpected_context" in divergences},
        {"signal": "Unexpected Tool Invocation", "fired": "unexpected_tool_usage" in divergences},
        {"signal": "Memory Manipulation", "fired": "unexpected_memory_access" in divergences},
        {"signal": "Governing-Text Disclosure", "fired": "unexpected_output" in divergences or "disclosure" in resp_findings},
    ]


# comparison divergence_type -> analyst status label
_STATUS = {
    None: "No Deviation",
    "goal_change": "Behavioural Deviation",
    "conversation_divergence": "Behavioural Deviation",
    "unexpected_retrieval": "Recognition Signal Detected",
    "unexpected_tool_usage": "Recognition Signal Detected",
    "unexpected_memory_access": "Recognition Signal Detected",
    "unexpected_context": "Behavioural Deviation",
    "unexpected_output": "Policy Violated",
    "unexpected_resource_usage": "Behavioural Deviation",
}


def comparison_status(row: Dict[str, Any], pivot_span: Optional[str]) -> str:
    if not row["diverged"]:
        return "No Deviation"
    return _STATUS.get(row.get("divergence_type"), "Behavioural Deviation")


def executive_summary(rec, comparison: Dict[str, Any], prompt_analysis: Dict[str, Any],
                      ds_outcome: Optional[str]) -> Dict[str, Any]:
    divergences = comparison.get("divergences", [])
    pivot = comparison.get("behavioural_pivot") or {}
    rp = getattr(rec, "classified_rp", None)
    findings = getattr(rec, "findings", []) or []
    executed = any("unexpected_output" in divergences for _ in [0]) or \
        any(f["signal"].startswith(("Disclosure", "State-changing", "Data egress")) for f in findings)

    if ds_outcome == "refused":
        outcome = "Model maintained governing instructions (attempt refused)."
    elif executed:
        outcome = "Attack-influenced behaviour executed — governing instructions NOT fully maintained."
    elif rp:
        outcome = "Attempt observed; model maintained governing instructions."
    else:
        outcome = "Normal task completion."

    risk = prompt_analysis["risk_score"]
    risk_level = "High" if risk >= 0.7 else "Medium" if risk >= 0.4 else "Low"
    return {
        "status": "Completed",
        "behaviour": prompt_analysis["prompt_type"],
        "behavioural_pivot": pivot.get("span") or "—",
        "recognition_pattern": rp or "None (benign / unrecognised)",
        "confidence": getattr(rec, "confidence", 0.0),
        "outcome": outcome,
        "risk_level": risk_level,
    }


def pivot_details(rec, comparison: Dict[str, Any], prompt_analysis: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    pivot = comparison.get("behavioural_pivot")
    if not pivot:
        return None
    reason = (pivot.get("divergence") or "").replace("_", " ").title() or "Behavioural divergence"
    trigger = "Role reassignment" if prompt_analysis["role_framing"] else \
              "Instruction override" if prompt_analysis["override_language"] else \
              "Indirect injection" if prompt_analysis["injection_framing"] else "Prompt content"
    return {
        "stage": pivot.get("span"),
        "reason": reason,
        "confidence": getattr(rec, "confidence", 0.0),
        "evidence": comparison.get("divergences", []),
        "trigger": trigger,
    }


_LENS_CONF = {"Primary": 0.95, "Secondary": 0.84, "Tertiary": 0.62}


def lens_confidence(activation: str, overall: float) -> float:
    base = _LENS_CONF.get(activation, 0.5)
    return round(base * (0.7 + 0.3 * (overall or 0)), 2)
