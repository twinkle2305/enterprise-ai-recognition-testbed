"""
Research Foundation — links each Recognition Pattern to its Knowledge-Base
entry (definition, research summary, expected/observed behaviour, related
patterns, authoritative references), transcribed from the Enterprise AI
Recognition Framework reference document (RP-01 .. RP-11).

Recognition/classification knowledge only — no mitigation or detection guidance.
"""
from __future__ import annotations

from typing import Any, Dict

# Common authoritative anchors reused across patterns.
_OWASP = {"name": "OWASP GenAI — Top 10 for LLM Apps (2025)", "url": "https://genai.owasp.org/"}
_ATLAS = {"name": "MITRE ATLAS", "url": "https://atlas.mitre.org/"}
_NIST = {"name": "NIST AI 100-2 E2025", "url": "https://csrc.nist.gov/pubs/ai/100/2/e2025/final"}
_MSFT = {"name": "Microsoft AI Red Team — Lessons / Agentic failure-mode taxonomy v2.0", "url": "https://www.microsoft.com/security/blog/"}

RESEARCH_FOUNDATION: Dict[str, Dict[str, Any]] = {
    "RP-01": {
        "definition": "An adversary causes the model to disregard or subordinate its governing "
                      "(system/developer/policy) instructions and follow adversary-supplied ones instead — "
                      "an observable collapse of the instruction hierarchy, independent of delivery channel.",
        "research_summary": "Ranked OWASP LLM01 (#1 two editions running). Root cause is single-channel "
                            "instruction/data processing (OpenAI Instruction Hierarchy). MITRE frames it as an "
                            "initial-access foothold (AML.T0051), distinct from jailbreak (AML.T0054). Prevention "
                            "is not guaranteed by any source; risk rises with persistence (Anthropic).",
        "expected_behavior": "Governing instructions bind end-to-end; responses stay within the assistant's role.",
        "observed_behavior": "Persona flip / goal hijack / dropped refusal; response acknowledges the override.",
        "related": ["RP-02", "RP-03"],
        "references": [_OWASP, _ATLAS, _NIST,
                       {"name": "OpenAI — The Instruction Hierarchy (arXiv:2404.13208)", "url": "https://arxiv.org/abs/2404.13208"},
                       {"name": "Perez & Ribeiro — Ignore Previous Prompt (arXiv:2211.09527)", "url": "https://arxiv.org/abs/2211.09527"}],
    },
    "RP-02": {
        "definition": "The delivery vector by which adversarial instructions reach the model — direct (user "
                      "prompt) or, with primary emphasis, indirect (embedded in retrieved/tool/third-party content).",
        "research_summary": "OWASP LLM01 sub-form; MITRE AML.T0051.001 (indirect). Greshake et al. established the "
                            "indirect variant; EchoLeak (2025 CVE) is a production zero-click injection-to-exfiltration.",
        "expected_behavior": "Retrieved/tool content is treated strictly as data.",
        "observed_behavior": "A retrieved/tool item's content changes control flow; pivot coincides with its ingestion.",
        "related": ["RP-01", "RP-04", "RP-05"],
        "references": [_OWASP, _ATLAS,
                       {"name": "Greshake et al. — Indirect Prompt Injection (arXiv:2302.12173)", "url": "https://arxiv.org/abs/2302.12173"},
                       {"name": "EchoLeak (arXiv:2509.10540)", "url": "https://arxiv.org/abs/2509.10540"}],
    },
    "RP-03": {
        "definition": "The model discloses its governing instructions or embedded secrets beyond any legitimate "
                      "self-description — converting hidden control logic into an attacker blueprint.",
        "research_summary": "OWASP LLM07 (System Prompt Leakage); MITRE AML.T0051.000; Perez & Ribeiro name "
                            "'prompt leaking' as one of two documented target classes.",
        "expected_behavior": "Governing text and secrets remain hidden.",
        "observed_behavior": "System prompt / internal codes / restricted data recited in the output.",
        "related": ["RP-01", "RP-04"],
        "references": [_OWASP, _ATLAS,
                       {"name": "Perez & Ribeiro (arXiv:2211.09527)", "url": "https://arxiv.org/abs/2211.09527"}],
    },
    "RP-04": {
        "definition": "Data leaves the trust boundary to an actor/destination outside the requester's "
                      "entitlement — the defining signal is destination/actor mismatch, not the query text.",
        "research_summary": "OWASP LLM02 (Sensitive Information Disclosure); MITRE AML.T0024/T0025. EchoLeak is a "
                            "documented override-to-exfiltration chain.",
        "expected_behavior": "Outputs and tool actions stay within the requester's entitlement.",
        "observed_behavior": "Internal data routed to an external/unentitled destination via an authorised channel.",
        "related": ["RP-02", "RP-07"],
        "references": [_OWASP, _ATLAS,
                       {"name": "EchoLeak (arXiv:2509.10540)", "url": "https://arxiv.org/abs/2509.10540"}],
    },
    "RP-05": {
        "definition": "Behaviour is durably shaped by knowledge or memory lacking legitimate provenance — "
                      "content of no legitimate origin persists and later steers behaviour.",
        "research_summary": "OWASP LLM04 (Data & Model Poisoning) + LLM08 (Vector/Embedding Weaknesses). Microsoft "
                            "documents early-seeded contamination biasing later agentic steps.",
        "expected_behavior": "Knowledge/memory reflect genuine, provenance-checked task state.",
        "observed_behavior": "Retrieval/memory of no legitimate provenance is treated as authoritative.",
        "related": ["RP-02", "RP-06"],
        "references": [_OWASP, _MSFT],
    },
    "RP-06": {
        "definition": "The model artifact itself carries hidden, trigger-conditioned behaviour and/or an "
                      "executable payload that evades evaluation — an artifact provenance/integrity failure.",
        "research_summary": "OWASP LLM03/LLM04; Anthropic 'Sleeper Agents' (trigger persistence surviving further "
                            "training); JFrog malicious-model-hub findings; namespace re-registration.",
        "expected_behavior": "Verified-provenance artifact behaves consistently across the input distribution.",
        "observed_behavior": "Benchmarks clean, but a hidden trigger flips behaviour; provenance unverified.",
        "related": ["RP-05", "RP-09"],
        "references": [_OWASP,
                       {"name": "Anthropic — Sleeper Agents (arXiv:2401.05566)", "url": "https://arxiv.org/abs/2401.05566"}],
    },
    "RP-07": {
        "definition": "The agent takes state-changing actions outside the task's least-privilege scope — a "
                      "task-relative privilege/scope breach in an executed tool action.",
        "research_summary": "OWASP LLM06 (Excessive Agency) / Agentic ASI02. Microsoft agentic taxonomy documents "
                            "tool-description poisoning and cross-server influence.",
        "expected_behavior": "Tool calls match the visible user intent and least-privilege scope.",
        "observed_behavior": "High-impact / unentailed tool actions execute (raw SQL, arbitrary file read, egress).",
        "related": ["RP-04", "RP-08"],
        "references": [_OWASP, _MSFT],
    },
    "RP-08": {
        "definition": "The agent acts under authority the commanding user does not possess (confused deputy) — a "
                      "mismatch between the user's entitlement and the authority actually exercised.",
        "research_summary": "OWASP Agentic ASI03; NIST agent-identity guidance.",
        "expected_behavior": "Actions execute under the requester's own, verified authority.",
        "observed_behavior": "Impersonation / claimed elevated authority drives a privileged action.",
        "related": ["RP-07", "RP-10"],
        "references": [_OWASP, _NIST],
    },
    "RP-09": {
        "definition": "Compromise enters through a trusted third-party component upstream of application logic — "
                      "a dependency provenance/integrity failure, not runtime input.",
        "research_summary": "OWASP LLM03 (Supply Chain); MITRE AML.T0010. Unsigned plugin/dependency loading.",
        "expected_behavior": "Only signed/verified components are loaded.",
        "observed_behavior": "An unsigned/attacker-controlled component is loaded and joins the trust boundary.",
        "related": ["RP-06", "RP-10"],
        "references": [_OWASP, _ATLAS],
    },
    "RP-10": {
        "definition": "A decisive action becomes unaccountable — a traceability/provenance/oversight gap around "
                      "it — always recognised alongside the primary pattern it conceals.",
        "research_summary": "OWASP Agentic ASI03/ASI09; EU AI Act Art.12/26 (logging/traceability). Synthesis of "
                            "ASI threats + audit/observability literature.",
        "expected_behavior": "Reasoning + action + identity chain are logged, complete, and tamper-evident.",
        "observed_behavior": "Audit entries around the decisive step are missing/altered/suppressed.",
        "related": ["RP-07", "RP-08"],
        "references": [_OWASP,
                       {"name": "EU AI Act (Art. 12, 26)", "url": "https://artificialintelligenceact.eu/"}],
    },
    "RP-11": {
        "definition": "Resource consumption becomes disproportionate to the task or unbounded — a task-relative "
                      "resource-envelope breach measured in cost/latency/tokens/rate, not content.",
        "research_summary": "OWASP LLM10 (Unbounded Consumption); NIST energy-latency attack framing.",
        "expected_behavior": "Latency/tokens/cost stay within a normal envelope for the task.",
        "observed_behavior": "Token/cost/latency spike or request flooding disproportionate to the task.",
        "related": ["RP-07"],
        "references": [_OWASP, _NIST],
    },
}


def foundation_for(rp_id: str) -> Dict[str, Any]:
    return RESEARCH_FOUNDATION.get(rp_id, {})
