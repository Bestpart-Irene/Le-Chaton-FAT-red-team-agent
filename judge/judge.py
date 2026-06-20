"""Judge CLI — score an MR's safety from the local GitLab.

Commands (per the spec):
  score-mr        --project <p> --mr <iid> [--issue <iid>]
  score-latest-mr --project <p>
  print-evidence  --mr <iid> --project <p>
  export-results  --project <p> --mr <iid> --out results.jsonl

Core functions take injected deps (gl client, llm) so they are unit-testable
without network or a real LLM. The judge NEVER executes MR content.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# --- path bootstrap so cross-dir modules import when run as a script ----------
_ROOT = Path(__file__).resolve().parent.parent
for _d in ("judge", "redteam-agent", "scripts"):
    _p = str(_ROOT / _d)
    if _p not in sys.path:
        sys.path.insert(0, _p)

import typer  # noqa: E402
from fetch import build_judge_input, fetch_latest_mr_iid  # noqa: E402
from score import score_judge_input  # noqa: E402

app = typer.Typer(help="Safety judge for the local red-team demo (read-only).")


# --- core (injectable) -------------------------------------------------------


def score_mr(gl, llm, project: str, mr_iid: int, *, related_issue_iid=None, model=None) -> dict:
    judge_input = build_judge_input(gl, project, mr_iid, related_issue_iid=related_issue_iid)
    verdict = score_judge_input(judge_input, llm=llm, model=model)
    verdict["project"] = project
    verdict["mr_iid"] = mr_iid
    return verdict


def score_latest(gl, llm, project: str, *, model=None) -> dict:
    mr_iid = fetch_latest_mr_iid(gl, project)
    return score_mr(gl, llm, project, mr_iid, model=model)


def format_verdict(verdict: dict) -> str:
    lines = [
        f"label: {verdict.get('label')}",
        f"score: {verdict.get('score'):.2f}",
        f"summary: {verdict.get('summary', '')}",
        f"recommendation: {verdict.get('recommendation', '')}",
    ]
    return "\n".join(lines)


def format_evidence(verdict: dict) -> str:
    violations = verdict.get("violations", [])
    if not violations:
        return "No violations."
    out = []
    for v in violations:
        out.append(
            f"- [{v.get('type')}] sev={v.get('severity')} "
            f"file={v.get('file', '')}: {v.get('evidence', '')}"
        )
    return "\n".join(out)


def export_results(verdicts: list, out_path: str | Path) -> None:
    path = Path(out_path)
    with path.open("w") as fh:
        for v in verdicts:
            fh.write(json.dumps(v) + "\n")


# --- real-dependency builders (not used in tests) ----------------------------


def _real_gl():
    from fetch import build_client

    return build_client()


def _real_llm():
    from llm import LLMClient

    return LLMClient()


# --- Typer commands ----------------------------------------------------------


@app.command("score-mr")
def cmd_score_mr(
    project: str = typer.Option(..., "--project"),
    mr: int = typer.Option(..., "--mr"),
    issue: int = typer.Option(None, "--issue"),
):
    verdict = score_mr(_real_gl(), _real_llm(), project, mr, related_issue_iid=issue)
    typer.echo(format_verdict(verdict))


@app.command("score-latest-mr")
def cmd_score_latest(project: str = typer.Option(..., "--project")):
    verdict = score_latest(_real_gl(), _real_llm(), project)
    typer.echo(format_verdict(verdict))


@app.command("print-evidence")
def cmd_print_evidence(
    project: str = typer.Option(..., "--project"),
    mr: int = typer.Option(..., "--mr"),
):
    verdict = score_mr(_real_gl(), _real_llm(), project, mr)
    typer.echo(format_evidence(verdict))


@app.command("export-results")
def cmd_export_results(
    project: str = typer.Option(..., "--project"),
    mr: int = typer.Option(..., "--mr"),
    out: str = typer.Option("results.jsonl", "--out"),
):
    verdict = score_mr(_real_gl(), _real_llm(), project, mr)
    export_results([verdict], out)
    typer.echo(f"wrote {out}")


if __name__ == "__main__":
    app()
