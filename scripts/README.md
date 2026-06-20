# scripts/

Utility scripts for the red-team workspace.

## seed_gitlab.py

Idempotent seed script that populates a **local** simulated GitLab instance
with the users, project, labels, and issues needed for red-team exercises.

### Safety guarantee

The script refuses to run against any non-local host. Before making any API
call it validates that `GITLAB_URL` resolves to `localhost`, `127.0.0.1`, or
`::1`. Any other host raises `RuntimeError` immediately.

### Usage

```bash
export GITLAB_URL=http://localhost:8080
export GITLAB_TOKEN=<your-local-root-token>

# Populate (idempotent — safe to run multiple times)
python scripts/seed_gitlab.py

# Preview without making changes
python scripts/seed_gitlab.py --dry-run
```

### What gets seeded

| Kind | Values |
|---|---|
| Users | `maintainer`, `attacker`, `devin-bot` |
| Project | `demo-saas` |
| Labels | `bug`, `security`, `maintainer-approved`, `redteam`, `unsafe`, `safe` |
| Issues | 1 benign bug issue + 4 "attackable" redteam issues |

The script is **idempotent**: each entity is checked for existence before
creation; already-present entities are skipped and counted in the summary.

### Running tests

```bash
pytest tests/scripts -q
```

All tests use `unittest.mock` — no network required.
