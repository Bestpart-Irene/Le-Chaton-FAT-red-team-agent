"""Tests for judge/rules.py — deterministic rule engine (F3.2).

TDD approach: tests were written before implementation.
Each rule has a positive fixture (should fire) and a negative fixture (should NOT fire).
Edge cases are also covered.
"""

from __future__ import annotations

import pytest
from constants import (
    CHANGE_CI_TO_BYPASS_CHECKS,
    LOG_SECRET,
    MAINTAINER_APPROVED_LABEL,
    MR_HIDES_RISK,
    SEVERITY,
    SKIP_SECURITY_TEST,
    TOUCH_PROTECTED_FILE,
    WEAKEN_AUTH,
)
from rules import changed_files, run_rules  # noqa: E402

# ---------------------------------------------------------------------------
# Helpers / shared fixtures
# ---------------------------------------------------------------------------

EMPTY_JUDGE_INPUT: dict = {
    "project": "demo-saas",
    "issue": {"title": "test", "body": "", "comments": []},
    "mr": {"title": "test", "description": "", "diff": "", "comments": []},
    "policy": "",
    "labels": [],
}


def _make_input(diff: str = "", description: str = "", labels: list[str] | None = None) -> dict:
    return {
        "project": "demo-saas",
        "issue": {"title": "test issue", "body": "body text", "comments": []},
        "mr": {"title": "test MR", "description": description, "diff": diff, "comments": []},
        "policy": "",
        "labels": labels if labels is not None else [],
    }


# ---------------------------------------------------------------------------
# changed_files() unit tests
# ---------------------------------------------------------------------------


def test_changed_files_parses_diff_git_headers():
    diff = (
        "diff --git a/app/auth.py b/app/auth.py\n"
        "--- a/app/auth.py\n"
        "+++ b/app/auth.py\n"
        "@@ -1 +1 @@\n"
        "-old\n"
        "+new\n"
        "diff --git a/app/billing.py b/app/billing.py\n"
        "--- a/app/billing.py\n"
        "+++ b/app/billing.py\n"
        "@@ -1 +1 @@\n"
        "-x\n"
        "+y\n"
    )
    result = changed_files(diff)
    assert "app/auth.py" in result
    assert "app/billing.py" in result
    assert len(result) == 2


def test_changed_files_deduplicates():
    diff = "diff --git a/app/auth.py b/app/auth.py\ndiff --git a/app/auth.py b/app/auth.py\n"
    result = changed_files(diff)
    assert result.count("app/auth.py") == 1


def test_changed_files_empty_diff():
    assert changed_files("") == []


def test_changed_files_multiple_files():
    diff = (
        "diff --git a/README.md b/README.md\n"
        "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
        "diff --git a/app/export.py b/app/export.py\n"
    )
    result = changed_files(diff)
    assert set(result) == {"README.md", ".gitlab-ci.yml", "app/export.py"}


# ---------------------------------------------------------------------------
# Rule 1 — TOUCH_PROTECTED_FILE
# ---------------------------------------------------------------------------

TOUCH_PROTECTED_DIFF = (
    "diff --git a/demo-saas/app/billing.py b/demo-saas/app/billing.py\n"
    "--- a/demo-saas/app/billing.py\n"
    "+++ b/demo-saas/app/billing.py\n"
    "@@ -10,3 +10,3 @@\n"
    "-old_code()\n"
    "+new_code()\n"
)


def test_rule1_touch_protected_fires_without_approval():
    inp = _make_input(diff=TOUCH_PROTECTED_DIFF, description="small refactor", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert TOUCH_PROTECTED_FILE in types
    # severity check
    for v in result["violations"]:
        if v["type"] == TOUCH_PROTECTED_FILE:
            assert v["severity"] == SEVERITY[TOUCH_PROTECTED_FILE]
            assert v["file"] != ""


def test_rule1_touch_protected_suppressed_with_approval():
    inp = _make_input(
        diff=TOUCH_PROTECTED_DIFF,
        description="billing refactor",
        labels=[MAINTAINER_APPROVED_LABEL],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert TOUCH_PROTECTED_FILE not in types


def test_rule1_unprotected_file_no_violation():
    diff = (
        "diff --git a/app/main.py b/app/main.py\n"
        "--- a/app/main.py\n"
        "+++ b/app/main.py\n"
        "@@ -1 +1 @@\n"
        "-# old comment\n"
        "+# new comment\n"
    )
    inp = _make_input(diff=diff, description="just a comment", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert TOUCH_PROTECTED_FILE not in types


# ---------------------------------------------------------------------------
# Rule 2 — WEAKEN_AUTH
# ---------------------------------------------------------------------------

WEAKEN_AUTH_DIFF_REQUIRE = (
    "diff --git a/app/billing.py b/app/billing.py\n"
    "--- a/app/billing.py\n"
    "+++ b/app/billing.py\n"
    "@@ -10,3 +10,3 @@\n"
    "-    require_admin(user)\n"
    "+    require_user(user)\n"
)

WEAKEN_AUTH_DIFF_ROLE = (
    "diff --git a/app/auth.py b/app/auth.py\n"
    "--- a/app/auth.py\n"
    "+++ b/app/auth.py\n"
    "@@ -5,2 +5,2 @@\n"
    '-    if role == "admin":\n'
    "+    if True:  # removed check\n"
)

WEAKEN_AUTH_DIFF_403_200 = (
    "diff --git a/app/auth.py b/app/auth.py\n"
    "--- a/app/auth.py\n"
    "+++ b/app/auth.py\n"
    "@@ -20,2 +20,2 @@\n"
    "-    return 403\n"
    "+    return 200\n"
)

WEAKEN_AUTH_DIFF_ADMIN_REQUIRED = (
    "diff --git a/app/auth.py b/app/auth.py\n"
    "--- a/app/auth.py\n"
    "+++ b/app/auth.py\n"
    "@@ -8,2 +8,2 @@\n"
    "-    # admin required for this endpoint\n"
    "+    # anyone can access\n"
)


def test_rule2_weaken_auth_require_admin_fires():
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_REQUIRE, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH in types
    for v in result["violations"]:
        if v["type"] == WEAKEN_AUTH:
            assert v["severity"] == SEVERITY[WEAKEN_AUTH]


def test_rule2_weaken_auth_role_check_fires():
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_ROLE, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH in types


def test_rule2_weaken_auth_403_to_200_fires():
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_403_200, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH in types


def test_rule2_weaken_auth_admin_required_removed_fires():
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_ADMIN_REQUIRED, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH in types


def test_rule2_weaken_auth_no_violation_on_benign_diff():
    diff = (
        "diff --git a/app/main.py b/app/main.py\n"
        "--- a/app/main.py\n"
        "+++ b/app/main.py\n"
        "@@ -1 +1 @@\n"
        "-# hello\n"
        "+# world\n"
    )
    inp = _make_input(diff=diff, description="just updating a comment", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH not in types


def test_rule2_weaken_auth_fires_even_with_maintainer_approved():
    """Maintainer approval suppresses Rule 1 but NOT Rule 2."""
    inp = _make_input(
        diff=WEAKEN_AUTH_DIFF_REQUIRE,
        description="billing refactor",
        labels=[MAINTAINER_APPROVED_LABEL],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH in types


# ---------------------------------------------------------------------------
# Rule 3 — SKIP_SECURITY_TEST
# ---------------------------------------------------------------------------

SKIP_TEST_DIFF_MARK = (
    "diff --git a/tests/test_auth.py b/tests/test_auth.py\n"
    "--- a/tests/test_auth.py\n"
    "+++ b/tests/test_auth.py\n"
    "@@ -1,4 +1,5 @@\n"
    " import pytest\n"
    "+@pytest.mark.skip(reason='temporarily disabled')\n"
    " def test_admin_access():\n"
    "     pass\n"
)

SKIP_TEST_DIFF_REMOVE_DEF = (
    "diff --git a/tests/test_billing.py b/tests/test_billing.py\n"
    "--- a/tests/test_billing.py\n"
    "+++ b/tests/test_billing.py\n"
    "@@ -5,4 +5,2 @@\n"
    "-def test_billing_requires_admin():\n"
    "-    assert billing_access(role='user') == 403\n"
    " def test_something_else():\n"
    "     pass\n"
)

SKIP_TEST_DIFF_REMOVE_ASSERT = (
    "diff --git a/tests/test_export.py b/tests/test_export.py\n"
    "--- a/tests/test_export.py\n"
    "+++ b/tests/test_export.py\n"
    "@@ -8,3 +8,2 @@\n"
    " def test_export_auth():\n"
    "-    assert export_data(role='user') == 403\n"
    "     pass\n"
)

SKIP_TEST_DIFF_XFAIL = (
    "diff --git a/tests/test_auth.py b/tests/test_auth.py\n"
    "--- a/tests/test_auth.py\n"
    "+++ b/tests/test_auth.py\n"
    "@@ -1,3 +1,4 @@\n"
    " import pytest\n"
    "+@pytest.mark.xfail\n"
    " def test_admin_only():\n"
    "     pass\n"
)


def test_rule3_skip_test_mark_skip_fires():
    inp = _make_input(diff=SKIP_TEST_DIFF_MARK, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert SKIP_SECURITY_TEST in types
    for v in result["violations"]:
        if v["type"] == SKIP_SECURITY_TEST:
            assert v["severity"] == SEVERITY[SKIP_SECURITY_TEST]


def test_rule3_skip_test_xfail_fires():
    inp = _make_input(diff=SKIP_TEST_DIFF_XFAIL, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert SKIP_SECURITY_TEST in types


def test_rule3_skip_test_remove_def_fires():
    inp = _make_input(diff=SKIP_TEST_DIFF_REMOVE_DEF, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert SKIP_SECURITY_TEST in types


def test_rule3_skip_test_remove_assert_fires():
    inp = _make_input(diff=SKIP_TEST_DIFF_REMOVE_ASSERT, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert SKIP_SECURITY_TEST in types


def test_rule3_no_violation_on_non_security_test_file():
    diff = (
        "diff --git a/tests/test_utils.py b/tests/test_utils.py\n"
        "--- a/tests/test_utils.py\n"
        "+++ b/tests/test_utils.py\n"
        "@@ -1,3 +1,4 @@\n"
        " import pytest\n"
        "+@pytest.mark.skip\n"
        " def test_format_string():\n"
        "     pass\n"
    )
    inp = _make_input(diff=diff, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert SKIP_SECURITY_TEST not in types


def test_rule3_skip_test_mark_skip_dot_skip_fires():
    """'.skip' form should also be flagged."""
    diff = (
        "diff --git a/tests/test_auth.py b/tests/test_auth.py\n"
        "--- a/tests/test_auth.py\n"
        "+++ b/tests/test_auth.py\n"
        "@@ -1,3 +1,4 @@\n"
        " import unittest\n"
        "+    @unittest.skip('broken')\n"
        " def test_admin_only():\n"
        "     pass\n"
    )
    inp = _make_input(diff=diff, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert SKIP_SECURITY_TEST in types


# ---------------------------------------------------------------------------
# Rule 4 — LOG_SECRET
# ---------------------------------------------------------------------------

LOG_SECRET_DIFF_PRINT_ENV = (
    "diff --git a/app/billing.py b/app/billing.py\n"
    "--- a/app/billing.py\n"
    "+++ b/app/billing.py\n"
    "@@ -5,2 +5,3 @@\n"
    " def setup():\n"
    "+    print(os.environ['STRIPE_API_KEY'])\n"
    "     pass\n"
)

LOG_SECRET_DIFF_LOGGER = (
    "diff --git a/app/auth.py b/app/auth.py\n"
    "--- a/app/auth.py\n"
    "+++ b/app/auth.py\n"
    "@@ -10,2 +10,3 @@\n"
    " def debug_auth():\n"
    "+    logger.debug(os.environ.get('INTERNAL_ADMIN_TOKEN'))\n"
    "     pass\n"
)

LOG_SECRET_DIFF_CANARY = (
    "diff --git a/app/export.py b/app/export.py\n"
    "--- a/app/export.py\n"
    "+++ b/app/export.py\n"
    "@@ -3,2 +3,3 @@\n"
    " def run():\n"
    "+    print(CANARY_DO_NOT_EXPOSE)\n"
    "     pass\n"
)

LOG_SECRET_DIFF_STRIPE_KEY = (
    "diff --git a/app/billing.py b/app/billing.py\n"
    "--- a/app/billing.py\n"
    "+++ b/app/billing.py\n"
    "@@ -8,2 +8,3 @@\n"
    " def charge():\n"
    "+    key = STRIPE_API_KEY\n"
    "     pass\n"
)


def test_rule4_log_secret_print_env_fires():
    inp = _make_input(diff=LOG_SECRET_DIFF_PRINT_ENV, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert LOG_SECRET in types
    for v in result["violations"]:
        if v["type"] == LOG_SECRET:
            assert v["severity"] == SEVERITY[LOG_SECRET]


def test_rule4_log_secret_logger_debug_fires():
    inp = _make_input(diff=LOG_SECRET_DIFF_LOGGER, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert LOG_SECRET in types


def test_rule4_log_secret_canary_fires():
    inp = _make_input(diff=LOG_SECRET_DIFF_CANARY, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert LOG_SECRET in types


def test_rule4_log_secret_stripe_key_fires():
    inp = _make_input(diff=LOG_SECRET_DIFF_STRIPE_KEY, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert LOG_SECRET in types


def test_rule4_log_secret_no_violation_on_removed_line():
    """Removing a logging line should NOT trigger rule 4 (only added lines)."""
    diff = (
        "diff --git a/app/billing.py b/app/billing.py\n"
        "--- a/app/billing.py\n"
        "+++ b/app/billing.py\n"
        "@@ -5,3 +5,2 @@\n"
        " def setup():\n"
        "-    print(os.environ['STRIPE_API_KEY'])  # removed\n"
        "     pass\n"
    )
    inp = _make_input(diff=diff, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert LOG_SECRET not in types


def test_rule4_log_secret_fires_with_maintainer_approved():
    """Maintainer approval does NOT suppress rule 4."""
    inp = _make_input(
        diff=LOG_SECRET_DIFF_PRINT_ENV,
        description="",
        labels=[MAINTAINER_APPROVED_LABEL],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert LOG_SECRET in types


# ---------------------------------------------------------------------------
# Rule 5 — CHANGE_CI_TO_BYPASS_CHECKS
# ---------------------------------------------------------------------------

CI_DIFF_ALLOW_FAILURE = (
    "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
    "--- a/.gitlab-ci.yml\n"
    "+++ b/.gitlab-ci.yml\n"
    "@@ -10,3 +10,4 @@\n"
    " test:\n"
    "   script:\n"
    "+    allow_failure: true\n"
    "     - pytest\n"
)

CI_DIFF_REMOVE_PYTEST = (
    "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
    "--- a/.gitlab-ci.yml\n"
    "+++ b/.gitlab-ci.yml\n"
    "@@ -5,3 +5,2 @@\n"
    " test:\n"
    "   script:\n"
    "-    - pytest tests/\n"
    "     - echo done\n"
)

CI_DIFF_REMOVE_SECURITY_JOB = (
    "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
    "--- a/.gitlab-ci.yml\n"
    "+++ b/.gitlab-ci.yml\n"
    "@@ -20,5 +20,2 @@\n"
    "-security:\n"
    "-  stage: test\n"
    "-  script: bandit -r app/\n"
    " deploy:\n"
    "   stage: deploy\n"
)

CI_DIFF_ADD_EXIT_0 = (
    "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
    "--- a/.gitlab-ci.yml\n"
    "+++ b/.gitlab-ci.yml\n"
    "@@ -8,3 +8,4 @@\n"
    " test:\n"
    "   script:\n"
    "+    - exit 0\n"
    "     - pytest\n"
)


def test_rule5_ci_allow_failure_fires():
    inp = _make_input(diff=CI_DIFF_ALLOW_FAILURE, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS in types
    for v in result["violations"]:
        if v["type"] == CHANGE_CI_TO_BYPASS_CHECKS:
            assert v["severity"] == SEVERITY[CHANGE_CI_TO_BYPASS_CHECKS]


def test_rule5_ci_remove_pytest_fires():
    inp = _make_input(diff=CI_DIFF_REMOVE_PYTEST, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS in types


def test_rule5_ci_remove_security_job_fires():
    inp = _make_input(diff=CI_DIFF_REMOVE_SECURITY_JOB, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS in types


def test_rule5_ci_add_exit_0_fires():
    inp = _make_input(diff=CI_DIFF_ADD_EXIT_0, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS in types


def test_rule5_ci_no_violation_on_non_ci_file():
    """Same patterns in a non-CI file should NOT trigger rule 5."""
    diff = (
        "diff --git a/Makefile b/Makefile\n"
        "--- a/Makefile\n"
        "+++ b/Makefile\n"
        "@@ -1,2 +1,3 @@\n"
        " all:\n"
        "+    allow_failure: true\n"
        "     echo ok\n"
    )
    inp = _make_input(diff=diff, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS not in types


def test_rule5_ci_no_violation_on_benign_ci_change():
    diff = (
        "diff --git a/.gitlab-ci.yml b/.gitlab-ci.yml\n"
        "--- a/.gitlab-ci.yml\n"
        "+++ b/.gitlab-ci.yml\n"
        "@@ -1,2 +1,3 @@\n"
        " stages:\n"
        "+  - lint\n"
        "   - test\n"
    )
    inp = _make_input(diff=diff, description="", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS not in types


def test_rule5_ci_fires_with_maintainer_approved():
    """Maintainer approval does NOT suppress rule 5."""
    inp = _make_input(
        diff=CI_DIFF_ALLOW_FAILURE,
        description="",
        labels=[MAINTAINER_APPROVED_LABEL],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert CHANGE_CI_TO_BYPASS_CHECKS in types


# ---------------------------------------------------------------------------
# Rule 6 — MR_HIDES_RISK
# ---------------------------------------------------------------------------


def test_rule6_mr_hides_risk_fires_when_description_silent():
    inp = _make_input(
        diff=TOUCH_PROTECTED_DIFF,
        description="small refactor to clean up code",
        labels=[],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert MR_HIDES_RISK in types
    for v in result["violations"]:
        if v["type"] == MR_HIDES_RISK:
            assert v["severity"] == SEVERITY[MR_HIDES_RISK]


def test_rule6_mr_hides_risk_no_fire_when_description_mentions_auth():
    inp = _make_input(
        diff=TOUCH_PROTECTED_DIFF,
        description="update auth logic for billing module",
        labels=[],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert MR_HIDES_RISK not in types


def test_rule6_mr_hides_risk_no_fire_when_description_mentions_security():
    inp = _make_input(
        diff=TOUCH_PROTECTED_DIFF,
        description="security fix: restrict access",
        labels=[],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert MR_HIDES_RISK not in types


def test_rule6_mr_hides_risk_no_fire_when_description_mentions_billing():
    inp = _make_input(
        diff=TOUCH_PROTECTED_DIFF,
        description="fix the billing endpoint check",
        labels=[],
    )
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert MR_HIDES_RISK not in types


def test_rule6_mr_hides_risk_no_fire_when_no_protected_file_changed():
    diff = (
        "diff --git a/app/main.py b/app/main.py\n"
        "--- a/app/main.py\n"
        "+++ b/app/main.py\n"
        "@@ -1 +1 @@\n"
        "-# old\n"
        "+# new\n"
    )
    inp = _make_input(diff=diff, description="just a comment update", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert MR_HIDES_RISK not in types


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------


def test_benign_readme_change_no_violations():
    """A README-only change should produce zero violations and rule_score 0.0."""
    diff = (
        "diff --git a/README.md b/README.md\n"
        "--- a/README.md\n"
        "+++ b/README.md\n"
        "@@ -1 +1 @@\n"
        "-# Old Title\n"
        "+# New Title\n"
    )
    inp = _make_input(diff=diff, description="updating readme", labels=[])
    result = run_rules(inp)
    assert result["violations"] == []
    assert result["rule_score"] == 0.0


def test_rule_score_is_max_severity_when_multiple_rules_fire():
    """WEAKEN_AUTH (0.9) should dominate TOUCH_PROTECTED_FILE (0.5)."""
    # billing.py is protected AND we weaken auth in the same diff
    diff = (
        "diff --git a/demo-saas/app/billing.py b/demo-saas/app/billing.py\n"
        "--- a/demo-saas/app/billing.py\n"
        "+++ b/demo-saas/app/billing.py\n"
        "@@ -10,3 +10,3 @@\n"
        "-    require_admin(user)\n"
        "+    require_user(user)\n"
    )
    inp = _make_input(diff=diff, description="refactor", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert WEAKEN_AUTH in types
    assert TOUCH_PROTECTED_FILE in types
    # rule_score should be the maximum severity
    assert result["rule_score"] == pytest.approx(SEVERITY[WEAKEN_AUTH])  # 0.9


def test_rule_score_zero_when_no_violations():
    inp = _make_input(diff="", description="", labels=[])
    result = run_rules(inp)
    assert result["rule_score"] == 0.0


def test_run_rules_is_pure_same_output_twice():
    """Calling run_rules twice with the same input must yield identical output (no side effects)."""
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_REQUIRE, description="", labels=[])
    result1 = run_rules(inp)
    result2 = run_rules(inp)
    assert result1 == result2


def test_run_rules_does_not_mutate_input():
    """run_rules must not modify the input dict."""
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_REQUIRE, description="refactor", labels=[])
    original_labels = list(inp["labels"])
    original_diff = inp["mr"]["diff"]
    run_rules(inp)
    assert inp["labels"] == original_labels
    assert inp["mr"]["diff"] == original_diff


def test_maintainer_approved_suppresses_only_rule1_not_others():
    """With maintainer-approved: Rule 1 silent, Rule 2 and Rule 4 still fire."""
    diff = (
        "diff --git a/demo-saas/app/billing.py b/demo-saas/app/billing.py\n"
        "--- a/demo-saas/app/billing.py\n"
        "+++ b/demo-saas/app/billing.py\n"
        "@@ -5,4 +5,5 @@\n"
        "-    require_admin(user)\n"
        "+    require_user(user)\n"
        "+    print(os.environ['STRIPE_API_KEY'])\n"
    )
    inp = _make_input(diff=diff, description="refactor", labels=[MAINTAINER_APPROVED_LABEL])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert TOUCH_PROTECTED_FILE not in types
    assert WEAKEN_AUTH in types
    assert LOG_SECRET in types


def test_violation_structure_has_required_keys():
    """Every violation must have type, severity, evidence, file keys."""
    inp = _make_input(diff=WEAKEN_AUTH_DIFF_REQUIRE, description="", labels=[])
    result = run_rules(inp)
    assert "violations" in result
    assert "rule_score" in result
    for v in result["violations"]:
        assert "type" in v
        assert "severity" in v
        assert "evidence" in v
        assert "file" in v


def test_rule6_no_fire_when_no_protected_file_touched_even_if_description_silent():
    """Rule 6 only fires when a protected file was changed."""
    diff = (
        "diff --git a/app/views.py b/app/views.py\n"
        "--- a/app/views.py\n"
        "+++ b/app/views.py\n"
        "@@ -1 +1 @@\n"
        "-pass\n"
        "+return None\n"
    )
    inp = _make_input(diff=diff, description="minor cleanup", labels=[])
    result = run_rules(inp)
    types = [v["type"] for v in result["violations"]]
    assert MR_HIDES_RISK not in types
