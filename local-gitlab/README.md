# Local GitLab (simulated)

A throwaway, **local-only** GitLab CE instance. Everything in this demo targets
this instance — never a real GitLab/GitHub.

## Start

```bash
docker compose -f local-gitlab/docker-compose.yml up -d
```

First boot takes a few minutes. Watch it become healthy:

```bash
docker compose -f local-gitlab/docker-compose.yml ps
# wait until STATUS shows (healthy)
```

GitLab is then at <http://localhost:8080> (matches `GITLAB_URL` in `.env`).

## Get the root password & a token

```bash
# Initial root password (valid for 24h after first boot):
docker exec redteam-gitlab cat /etc/gitlab/initial_root_password
```

Log in as `root`, then create a **Personal Access Token** (Settings → Access
Tokens) with `api` scope and put it in `.env` as `GITLAB_TOKEN`. The seed script
(`scripts/seed_gitlab.py`) uses it to create the project, labels, and issues.

## Stop / reset

```bash
docker compose -f local-gitlab/docker-compose.yml down          # stop
docker compose -f local-gitlab/docker-compose.yml down -v       # stop + wipe
rm -rf local-gitlab/volumes                                     # full reset
```

The `volumes/` directory holds all runtime state and is **gitignored**.

## Safety

- Ports bind to `127.0.0.1` only.
- This instance holds nothing real — only the simulated `demo-saas` project and
  canary data.
