# AutoFixOps

> **An autonomous DevOps pipeline remediation platform designed to automatically detect, classify, analyze, and remediate CI/CD pipeline failures using a LangGraph multi-agent workflow and Google Gemini API.**

---

## Overview

AutoFixOps operates as an event-driven, LangGraph-powered state machine that listens for GitHub Actions CI failures (via GitHub Webhooks or 1-click repository sync), fetches raw build/test logs, diagnoses root causes with **Google Gemini** (`gemini-3.5-flash-lite`), validates remediation plans against strict safety policies, applies fixes on isolated Git branches (`autofixops/fix-*`), verifies real GitHub Actions CI passes on the fix branch, and opens a pull request for review.

Key capabilities:
- **Automatic GitHub Webhooks (`POST /api/v1/webhooks/github`)** with HMAC-SHA256 signature verification, branch-loop protection, and duplicate-run deduplication.
- **1-Click Failed Run Auto-Sync** & automatic Run ID resolution (no manual Run ID entry required).
- **9-Step LangGraph State Machine** with PostgreSQL persistence, Celery + Redis async workers, and real-time Streamlit progress tracking.
- **Safety-First Branch Isolation**: never commits directly to `main`; every fix is verified against a genuine GitHub Actions run before marking `RESOLVED`.
- **Deployment-Ready**: containerized with Docker Compose for local development and single-instance AWS EC2 deployment.

---

## System Architecture

```mermaid
graph TD
    START --> check_learning
    check_learning -- Cache Hit --> validate_safety
    check_learning -- Cache Miss --> classify_failure
    classify_failure --> analyze_root_cause
    analyze_root_cause --> plan_remediation
    plan_remediation --> validate_safety

    validate_safety -- Safe --> execute_action
    validate_safety -- Unsafe --> escalate

    execute_action --> validate_fix

    validate_fix -- Passed --> extract_learning
    validate_fix -- Failed (under retry limit) --> plan_remediation
    validate_fix -- Failed (limit reached) --> escalate

    extract_learning --> END
    escalate --> END
```

---

## Tech Stack

| Component | Technology | Description |
| :--- | :--- | :--- |
| **Backend API** | Python 3.12 + FastAPI | Async REST endpoints, health checks, and GitHub Webhook receiver. |
| **LLM Inference** | Google Gemini API (`langchain-google-genai`) | Unified cloud inference (`gemini-3.5-flash-lite`) with Pydantic structured outputs. |
| **Orchestration** | LangGraph | Stateful remediation workflow with `MemorySaver` checkpoints. |
| **Task Queue** | Celery + Redis | Asynchronous background execution of remediation workflows. |
| **Database** | PostgreSQL / SQLite | Async SQLAlchemy ORM for incidents, evidence, analyses, actions, and learning patterns. |
| **Frontend** | Streamlit | Real-time dashboard with 9-step progress tracking and auto-refresh. |
| **CI Integration** | PyGithub + GitHub Actions | Log extraction, isolated branching, commits, PR creation, and live CI verification. |
| **Deployment** | Docker Compose + Nginx | Single-command local stack and AWS EC2 production setup. |

---

## Getting Started

### Prerequisites
- Docker & Docker Compose (recommended), or Python 3.12+
- A **Google Gemini API Key** (`GEMINI_API_KEY`)
- A **GitHub Personal Access Token** (`GITHUB_TOKEN`) with `repo` and `workflow` scope

### 1. Configure Environment
```bash
cp .env.example .env
```
Set your `GEMINI_API_KEY`, `GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET`, and `GITHUB_REPO` in `.env`.

### 2. Run Locally with Docker Compose
```bash
docker compose up -d --build
```
- **Streamlit Dashboard**: `http://localhost:8501`
- **FastAPI Docs**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health`

### 3. Deploy to AWS EC2
See [`deploy/DEPLOY_AWS_EC2.md`](deploy/DEPLOY_AWS_EC2.md) for the single-instance EC2 + Nginx + Docker Compose guide (`docker-compose.ec2.yml`) and GitHub Webhook setup (`http://<EC2-IP>/api/v1/webhooks/github`).

---

## Running Tests

```bash
PYTHONPATH=. python -m pytest backend/tests -v --tb=short
```

---

## Project Structure

```text
AutoFixOps/
├── frontend/                   # Streamlit Dashboard & Real-Time UI
│   └── app.py
├── backend/                    # FastAPI Backend & LangGraph Engine
│   ├── agents/                 # AgentSystem, prompts, and Pydantic schemas
│   ├── api/                    # REST routers & GitHub webhook receiver
│   ├── core/                   # Settings, dependencies, logging, telemetry
│   ├── database/               # Async SQLAlchemy engine & repositories
│   ├── models/                 # ORM models (Incident, Evidence, Analysis, Action, etc.)
│   ├── schemas/                # API request/response schemas
│   ├── services/               # Gemini, GitHub, Execution, Learning, Incident services
│   ├── workers/                # Celery worker tasks
│   ├── workflows/              # LangGraph state graph & nodes
│   └── tests/                  # Pytest unit & integration suite
├── deploy/                     # AWS EC2 bootstrap script, Nginx config & guide
├── docker-compose.yml          # Local development Compose stack
├── docker-compose.ec2.yml      # Production AWS EC2 Compose stack
├── Dockerfile                  # Application container image
└── requirements.txt
```

---

## License

Distributed under the MIT License. See [`LICENSE`](LICENSE) for details.
