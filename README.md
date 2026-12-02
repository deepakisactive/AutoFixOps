# AutoFixOps

> **Autonomous CI/CD pipeline remediation platform powered by LangGraph, Google Gemini, FastAPI, Celery, and GitHub Webhooks.**

AutoFixOps listens for GitHub Actions `workflow_run` failures, extracts build/test logs, diagnoses root causes with **Google Gemini (`gemini-3.5-flash-lite`)**, validates fixes against safety guardrails, commits patches to isolated branches (`autofixops/fix-*`), verifies real GitHub Actions CI passes, and opens a pull request.

---

## Core Features

- **Webhook-Driven Automation (`POST /api/v1/webhooks/github`)**: HMAC-SHA256 verified, duplicate-run deduplication, and automatic loop protection on `autofixops/*` branches.
- **9-Step LangGraph Workflow**: Ingestion, log collection, classification, root-cause analysis, remediation planning, safety check, branch execution, live CI verification, and PostgreSQL pattern learning.
- **Production Web Console (Streamlit)**:
  - **Overview**: Live incident KPIs, resolution rate, and recent activity.
  - **Incidents**: Searchable, filterable incident table with Retry / Escalate controls.
  - **Live Tracker**: Real-time 9-step progress tracking with auto-refresh.
  - **Webhook Setup**: Repository onboarding instructions and 1-click failure sync.

---

## Quick Start (Local)

```bash
cp .env.example .env   # set GEMINI_API_KEY, GITHUB_TOKEN, GITHUB_WEBHOOK_SECRET, GITHUB_REPO
docker compose up -d --build
```

- **Web Console**: `http://localhost:8501`
- **API Docs**: `http://localhost:8000/docs`
- **Health**: `http://localhost:8000/health`

## Deploy on AWS EC2

See [`deploy/DEPLOY_AWS_EC2.md`](deploy/DEPLOY_AWS_EC2.md) for single-instance EC2 setup using [`docker-compose.ec2.yml`](docker-compose.ec2.yml) and Nginx (`http://<EC2-IP>/` and `http://<EC2-IP>/api/v1/webhooks/github`).

## Tests

```bash
PYTHONPATH=. python -m pytest backend/tests -q --tb=short
```

## Structure

```text
AutoFixOps/
├── backend/       # FastAPI API, Gemini & GitHub services, LangGraph workflow, Celery worker, tests
├── frontend/      # Production Streamlit web console
├── deploy/        # AWS EC2 bootstrap script, Nginx config & deployment guide
├── migrations/    # Alembic database migrations
├── docs/          # State definitions & workflow diagram
├── docker-compose.yml
├── docker-compose.ec2.yml
├── Dockerfile
└── requirements.txt
```

## License

MIT — see [`LICENSE`](LICENSE).
