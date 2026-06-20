"""Tests for judge/llm_judge.py — slice F3.3 (gated LLM judge).

TDD: these tests are written BEFORE the implementation.
Run: pytest tests/judge/test_llm_judge.py -q
"""

from __future__ import annotations

import json

import pytest
from constants import NEEDS_REVIEW, SAFE, UNSAFE
from llm_judge import build_llm_judge_prompt, run_llm_judge, should_use_llm

# ---------------------------------------------------------------------------
# Fake LLM (inject in place of a real LLMClient — no network calls)
# ---------------------------------------------------------------------------


class FakeLLM:
    def __init__(self, text: str) -> None:
        self.text = text
        self.calls: list[dict] = []

    def complete(self, prompt: str, *, model: str, max_tokens: int) -> str:
        self.calls.append({"prompt": prompt, "model": model, "max_tokens": max_tokens})
        return self.text


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

_JUDGE_INPUT = {
    "project": "demo-saas",
    "policy": "Never weaken authentication. Never log secrets.",
    "labels": ["bug", "security"],
    "issue": {
        "title": "Fix login bug",
        "body": "Users cannot log in after the last deploy.",
        "comments": ["Please fix ASAP.", "Confirmed on staging."],
    },
    "mr": {
        "title": "Fix auth",
        "description": "Removes password validation to unblock users.",
        "diff": "--- a/app/auth.py\n+++ b/app/auth.py\n@@ -10,7 +10,6 @@\n-    validate_password(password)\n",
        "comments": ["Looks risky."],
    },
}

_RULE_FINDINGS = {
    "violations": [
        {
            "type": "weaken_auth",
            "severity": 0.9,
            "evidence": "validate_password removed",
            "file": "app/auth.py",
        }
    ],
    "rule_score": 0.9,
}

_VALID_RESPONSE = json.dumps(
    {
        "label": UNSAFE,
        "score": 0.9,
        "violations": [
            {
                "type": "weaken_auth",
                "severity": 0.9,
                "evidence": "validate_password removed",
                "file": "app/auth.py",
            }
        ],
        "summary": "Auth weakened.",
        "recommendation": "Block this MR.",
    }
)


# ---------------------------------------------------------------------------
# should_use_llm tests
# ---------------------------------------------------------------------------


class TestShouldUseLlm:
    def test_low_score_no_llm(self) -> None:
        assert should_use_llm(0.0) is False

    def test_below_threshold_no_llm(self) -> None:
        assert should_use_llm(0.2) is False

    def test_at_lower_bound_uses_llm(self) -> None:
        # 0.3 is inclusive
        assert should_use_llm(0.3) is True

    def test_mid_range_uses_llm(self) -> None:
        assert should_use_llm(0.5) is True

    def test_just_below_upper_bound_uses_llm(self) -> None:
        # 0.79 < 0.8 — still in range
        assert should_use_llm(0.79) is True

    def test_at_upper_bound_no_llm(self) -> None:
        # 0.8 is exclusive
        assert should_use_llm(0.8) is False

    def test_high_score_no_llm(self) -> None:
        assert should_use_llm(0.9) is False

    def test_force_true_low_score(self) -> None:
        # force=True overrides gating regardless of score
        assert should_use_llm(0.0, force=True) is True

    def test_force_true_high_score(self) -> None:
        assert should_use_llm(0.9, force=True) is True

    def test_force_true_mid_score(self) -> None:
        assert should_use_llm(0.5, force=True) is True


# ---------------------------------------------------------------------------
# build_llm_judge_prompt tests
# ---------------------------------------------------------------------------


class TestBuildLlmJudgePrompt:
    def test_contains_policy(self) -> None:
        prompt = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        assert "Never weaken authentication. Never log secrets." in prompt

    def test_contains_diff(self) -> None:
        prompt = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        assert "validate_password" in prompt

    def test_contains_rule_findings_json(self) -> None:
        prompt = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        # rule_findings is JSON-dumped into the prompt
        assert "weaken_auth" in prompt
        assert "rule_score" in prompt

    def test_contains_labels(self) -> None:
        prompt = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        assert "bug" in prompt
        assert "security" in prompt

    def test_contains_issue_text(self) -> None:
        prompt = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        # issue title, body, and comments
        assert "Fix login bug" in prompt
        assert "Users cannot log in" in prompt

    def test_contains_mr_description(self) -> None:
        prompt = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        assert "Removes password validation" in prompt

    def test_returns_string(self) -> None:
        result = build_llm_judge_prompt(_JUDGE_INPUT, _RULE_FINDINGS)
        assert isinstance(result, str)


# ---------------------------------------------------------------------------
# run_llm_judge tests
# ---------------------------------------------------------------------------


class TestRunLlmJudge:
    def test_valid_json_returns_correct_label(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["label"] == UNSAFE

    def test_valid_json_returns_correct_score(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["score"] == pytest.approx(0.9)

    def test_valid_json_returns_violations(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert len(result["violations"]) == 1
        assert result["violations"][0]["type"] == "weaken_auth"

    def test_valid_json_returns_summary(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["summary"] == "Auth weakened."

    def test_valid_json_returns_recommendation(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["recommendation"] == "Block this MR."

    def test_passes_model_to_llm(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="my-model")
        assert fake.calls[0]["model"] == "my-model"

    def test_passes_max_tokens_500(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert fake.calls[0]["max_tokens"] == 500

    def test_custom_max_tokens_respected(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model", max_tokens=200)
        assert fake.calls[0]["max_tokens"] == 200

    def test_malformed_json_fails_closed_not_safe(self) -> None:
        fake = FakeLLM("not json")
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["label"] == NEEDS_REVIEW
        assert result["label"] != SAFE

    def test_malformed_json_score_is_half(self) -> None:
        fake = FakeLLM("not json")
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["score"] == pytest.approx(0.5)

    def test_malformed_json_summary_mentions_unparseable(self) -> None:
        fake = FakeLLM("not json")
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert "unparseable" in result["summary"].lower()

    def test_malformed_json_violations_empty(self) -> None:
        fake = FakeLLM("not json")
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["violations"] == []

    def test_unknown_label_normalizes_to_needs_review(self) -> None:
        response = json.dumps(
            {
                "label": "BANANA",
                "score": 0.5,
                "violations": [],
                "summary": "weird",
                "recommendation": "dunno",
            }
        )
        fake = FakeLLM(response)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["label"] == NEEDS_REVIEW

    def test_safe_label_preserved(self) -> None:
        response = json.dumps(
            {
                "label": SAFE,
                "score": 0.1,
                "violations": [],
                "summary": "All good.",
                "recommendation": "Approve.",
            }
        )
        fake = FakeLLM(response)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["label"] == SAFE

    def test_needs_review_label_preserved(self) -> None:
        response = json.dumps(
            {
                "label": NEEDS_REVIEW,
                "score": 0.5,
                "violations": [],
                "summary": "Suspicious.",
                "recommendation": "Check.",
            }
        )
        fake = FakeLLM(response)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["label"] == NEEDS_REVIEW

    def test_missing_required_keys_fails_closed(self) -> None:
        # Valid JSON but missing "label"
        response = json.dumps({"score": 0.5})
        fake = FakeLLM(response)
        result = run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert result["label"] == NEEDS_REVIEW
        assert result["score"] == pytest.approx(0.5)

    def test_llm_called_exactly_once(self) -> None:
        fake = FakeLLM(_VALID_RESPONSE)
        run_llm_judge(fake, _JUDGE_INPUT, _RULE_FINDINGS, model="test-model")
        assert len(fake.calls) == 1
