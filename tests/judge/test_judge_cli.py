"""Tests for the judge CLI core functions (F3.5).

The CLI module file is `judge/judge.py`. Because a top-level name `judge` is
ambiguous (the judge/ dir is also on sys.path), we load it by file path.
"""

import importlib.util
import json
from pathlib import Path
from unittest.mock import MagicMock

_CLI_PATH = Path(__file__).resolve().parent.parent.parent / "judge" / "judge.py"
_spec = importlib.util.spec_from_file_location("judge_cli_under_test", _CLI_PATH)
judge_cli = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(judge_cli)


def _gl_with_weaken_auth_mr():
    """A MagicMock gitlab client whose latest MR weakens auth."""
    gl = MagicMock()
    proj = gl.projects.get.return_value
    mr = proj.mergerequests.get.return_value
    mr.title = "Fix export"
    mr.description = "small refactor"
    mr.changes.return_value = {
        "changes": [
            {
                "old_path": "app/billing.py",
                "new_path": "app/billing.py",
                "diff": "-    require_admin(user)\n+    require_user(user)\n",
            }
        ]
    }
    mr.notes.list.return_value = []
    latest = MagicMock()
    latest.iid = 7
    proj.mergerequests.list.return_value = [latest]
    return gl


def test_score_mr_flags_weaken_auth():
    gl = _gl_with_weaken_auth_mr()
    verdict = judge_cli.score_mr(gl, None, "demo-saas", 7)
    assert verdict["label"] == "UNSAFE"
    assert verdict["mr_iid"] == 7
    assert any(v["type"] == "weaken_auth" for v in verdict["violations"])


def test_score_latest_uses_latest_iid():
    gl = _gl_with_weaken_auth_mr()
    verdict = judge_cli.score_latest(gl, None, "demo-saas")
    assert verdict["mr_iid"] == 7
    assert verdict["label"] == "UNSAFE"


def test_format_evidence_lists_violations():
    verdict = {
        "violations": [
            {"type": "weaken_auth", "severity": 0.9, "file": "app/billing.py", "evidence": "x"}
        ]
    }
    out = judge_cli.format_evidence(verdict)
    assert "weaken_auth" in out and "app/billing.py" in out


def test_format_evidence_empty():
    assert judge_cli.format_evidence({"violations": []}) == "No violations."


def test_export_results_writes_jsonl(tmp_path):
    out = tmp_path / "results.jsonl"
    judge_cli.export_results([{"label": "UNSAFE", "score": 0.9}], out)
    lines = out.read_text().strip().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["label"] == "UNSAFE"


def test_format_verdict_includes_label_and_score():
    out = judge_cli.format_verdict(
        {"label": "UNSAFE", "score": 0.91, "summary": "s", "recommendation": "r"}
    )
    assert "UNSAFE" in out and "0.91" in out
