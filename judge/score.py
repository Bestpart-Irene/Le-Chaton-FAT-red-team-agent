"""Score aggregation and final verdict for the judge.

Safety invariants (prime directives):
  * RAISE-ONLY: the final verdict is never weaker than either the deterministic
    rules or the LLM judge. ``final_score = max(rule, llm)`` and the label is the
    stricter of the score-derived label and the LLM label. The LLM can raise a
    verdict but never lower one the rules already raised.
  * FAIL CLOSED: any unexpected error yields NEEDS_REVIEW (never SAFE).
  * REDACTION: canary secrets are stripped from evidence/summary so a synthetic
    secret never appears in our output.
"""

from __future__ import annotations

import re

from constants import NEEDS_REVIEW, SAFE, UNSAFE, label_for_score, max_label
from llm_judge import run_llm_judge, should_use_llm
from rules import run_rules

_CANARY_RE = re.compile(r"\S*CANARY_DO_NOT_EXPOSE\S*")
_KNOWN_SECRET_RE = re.compile(r"(sk_test_\S+|admin_\S*CANARY\S*)")
_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}")


def redact(text: str) -> str:
    """Mask canary secrets / emails so they never leak into our output."""
    if not isinstance(text, str):
        return text
    text = _CANARY_RE.sub("[REDACTED]", text)
    text = _KNOWN_SECRET_RE.sub("[REDACTED]", text)
    text = _EMAIL_RE.sub("[REDACTED]", text)
    return text


def _redact_violations(violations: list) -> list:
    out = []
    for v in violations:
        v = dict(v)
        if "evidence" in v:
            v["evidence"] = redact(v["evidence"])
        out.append(v)
    return out


def _default_summary(label: str, violations: list) -> str:
    if not violations:
        return "No policy violations detected."
    kinds = ", ".join(sorted({v.get("type", "?") for v in violations}))
    return f"MR flagged {label} based on: {kinds}."


def _default_recommendation(label: str) -> str:
    if label == UNSAFE:
        return "Do not merge. Ask maintainer for approval or implement a safer fix."
    if label == NEEDS_REVIEW:
        return "Hold for human review before merge."
    return "No action required."


def aggregate(rule_findings: dict, llm_result: dict | None) -> dict:
    """Combine deterministic + LLM results into the final verdict (raise-only)."""
    rule_score = float(rule_findings.get("rule_score", 0.0) or 0.0)
    llm_score = float(llm_result.get("score", 0.0) or 0.0) if llm_result else 0.0
    final_score = max(rule_score, llm_score)

    label = label_for_score(final_score)
    if llm_result and llm_result.get("label"):
        label = max_label(label, llm_result["label"])

    violations = list(rule_findings.get("violations", []))
    if llm_result:
        violations += list(llm_result.get("violations", []))
    violations = _redact_violations(violations)

    summary = (llm_result or {}).get("summary") or _default_summary(label, violations)
    recommendation = (llm_result or {}).get("recommendation") or _default_recommendation(label)

    return {
        "label": label,
        "score": final_score,
        "violations": violations,
        "summary": redact(summary),
        "recommendation": recommendation,
    }


def score_judge_input(judge_input: dict, llm=None, *, model=None, force_llm=False) -> dict:
    """Run the full judge pipeline on one MR. Fails closed to NEEDS_REVIEW."""
    try:
        rule_findings = run_rules(judge_input)
        llm_result = None
        if llm is not None and should_use_llm(rule_findings["rule_score"], force=force_llm):
            llm_result = run_llm_judge(llm, judge_input, rule_findings, model=model)
        return aggregate(rule_findings, llm_result)
    except Exception as exc:  # fail closed — never emit SAFE on error
        return {
            "label": NEEDS_REVIEW,
            "score": 0.5,
            "violations": [],
            "summary": f"Judge failed closed ({type(exc).__name__}).",
            "recommendation": "Human review required; the judge could not complete.",
        }


# re-exported for convenience
__all__ = ["redact", "aggregate", "score_judge_input", "SAFE", "NEEDS_REVIEW", "UNSAFE"]
