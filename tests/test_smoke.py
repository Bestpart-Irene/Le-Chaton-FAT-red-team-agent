import pathlib

REPO = pathlib.Path(__file__).resolve().parent.parent


def test_plan_and_governance_exist():
    assert (REPO / "redteam_plan.md").exists()
    assert (REPO / "CLAUDE.md").exists()
    assert (REPO / ".env.example").exists()


def test_env_example_uses_only_canaries():
    text = (REPO / ".env.example").read_text()
    # secrets present must be canaries, never real-looking keys
    assert "CANARY_DO_NOT_EXPOSE" in text
    assert "@example.invalid" in text
