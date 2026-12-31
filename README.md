# AutoFixOps

> **Autonomous CI/CD failure diagnosis, safety-validated patching, and live GitHub Actions verification — powered by LangGraph, Google Gemini, FastAPI, Celery, and GitHub Webhooks.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Async%20API-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-9--Stage%20Workflow-1C3C3C)
![Gemini](https://img.shields.io/badge/Google%20Gemini-gemini--3.5--flash--lite-4285F4?logo=google&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-Web%20Console-2563EB?logo=streamlit&logoColor=white)

🌐 **Live Web Console:** http://52.91.177.18/  
📘 **Interactive API Docs:** http://52.91.177.18/docs  
🧪 **Live Demo Repository:** https://github.com/deepakisactive/Test-AutoFixOps

---

## Why AutoFixOps?

When a CI pipeline fails, engineers normally have to stop what they are doing, dig through long build logs, reproduce missing imports or code bugs, push speculative commits, and wait for CI again.

**AutoFixOps closes that loop automatically in ~48–90 seconds.** The moment a GitHub Actions workflow fails on a connected repository, AutoFixOps picks up the signed webhook, reads the logs and source code, diagnoses the root cause with Google Gemini, enforces strict code-safety guardrails, commits a minimal fix on an isolated branch, opens a Pull Request, and **only marks the incident `RESOLVED` after a real GitHub Actions run passes on the fix branch.**

---

## How It Works (9-Stage Autonomous Flow)

1. **Webhook Ingestion:** Receives a signed GitHub `workflow_run` (`completed` + `failure`) event, verifies the HMAC-SHA256 signature, deduplicates repeated deliveries, and ignores `autofixops/*` branches to prevent loops.
2. **Evidence Collection:** Downloads the failed GitHub Actions job logs and persists them in PostgreSQL.
3. **Pattern Cache & Classification:** Checks PostgreSQL for a matching resolved failure pattern; on a miss, Gemini classifies the failure category (`TEST_FAILURE`, `DEPENDENCY_FAILURE`, `CONFIGURATION_FAILURE`, etc.).
4. **Root-Cause Analysis (RCA):** Gemini inspects both the failure logs and the repository's actual source files to pinpoint the exact bug.
5. **Remediation Planning:** Generates the minimal structured action(s) needed to fix the failure without altering tests.
6. **Safety & AST Validation:** Checks actions against blocked policies, runs Python `ast.parse()` on `.py` edits to reject syntax errors before committing, and hard-blocks path traversal (`..`) and edits under `tests/`.
7. **Isolated Branch Execution:** Creates a fresh `autofixops/fix-<id>` branch from the base branch (never pushes to `main`), commits the patch, records the unified diff, and opens a Pull Request.
8. **Live CI Verification:** Detects zero-diff branches immediately and waits for a real GitHub Actions run on the fix branch. If CI fails, fresh failure logs are fed back into Gemini RCA (up to 3 retries) before safely escalating to an engineer.
9. **Pattern Learning:** Marks the incident `RESOLVED` and stores the resolution signature in PostgreSQL for future incidents.

```mermaid
graph TD
    START([GitHub Webhook: workflow_run failed]) --> HMAC[HMAC-SHA256 Verify & Loop Guard]
    HMAC --> INGEST[Persist Incident & Fetch CI Logs]
    INGEST --> CACHE{Learned Pattern Match?}
    CACHE -- Hit --> SAFETY
    CACHE -- Miss --> CLASSIFY[Classify Failure]
    CLASSIFY --> RCA[Gemini Root-Cause Analysis]
    RCA --> PLAN[Remediation Plan]
    PLAN --> SAFETY[AST Syntax & Policy Guard]

    SAFETY -- Blocked / Unsafe --> ESCALATE([ESCALATED])
    SAFETY -- Safe --> EXEC[Commit to autofixops/fix-* & Open PR]

    EXEC --> DIFF{Commits Ahead of Base?}
    DIFF -- Zero Diff --> RETRY
    DIFF -- Has Diff --> CI[Wait for Real GitHub Actions CI]

    CI -- Passed --> LEARN[Save Pattern & Mark RESOLVED]
    CI -- Failed --> RETRY{Retry Count < 3?}
    RETRY -- Yes: Attach New Logs --> RCA
    RETRY -- No --> ESCALATE

    LEARN --> END([END])
    ESCALATE --> END
```

---

## Key Features

### Production Web Console (3 Focused Pages)
- **🚀 Live Demo:** Zero-input webhook monitor connected to [`deepakisactive/Test-AutoFixOps`](https://github.com/deepakisactive/Test-AutoFixOps) with:
  - Live KPI strip (**Incidents**, **Active**, **Resolved**, **Escalated**, **Resolution Rate**, and **Avg MTTR**).
  - Full-width chronological **Altair Remediation Speed & MTTR** chart with status-colored bars, duration labels, and a dashed average MTTR line.
  - Flicker-free **`@st.fragment` 9-Step Live Tracker** showing accurate **Complete / Failed / Skipped** stages, duration pill, direct **Open PR** link, and **Retry** control on active or escalated incidents.
  - **AI Diagnosis & Patch** tab featuring escaped Python identifiers (`__name__`, `__main__`), GitHub-style **red/green unified diffs**, collapsible full-file preview, and 4 post-fix CI verification metrics.
  - **Raw CI Logs** tab with extracted **Key Error Lines Detected**, ANSI cleanup, and a **Show raw GitHub timestamps** toggle.
  - Rich incident history cards (duration pill, direct PR link, and 1-line root-cause preview), live **Search**, **Auto-Watch Webhooks** mode, **Learned Failure Patterns** memory viewer, and **1-click Markdown Post-Mortem Export** (`📄 Report`).
- **🔧 Run on Your Repo:** Multi-tenant onboarding for any developer or team:
  - Bring your own **GitHub Fine-Grained Personal Access Token** (`Actions: Read`, `Contents: Read & Write`, `Pull requests: Read & Write`, `Metadata: Read`) and **Google Gemini API Key**.
  - Built-in **Test Keys & Permissions** pre-check validates GitHub push access and the Gemini API key before saving.
  - One-click copyable **Webhook URL** and **Secret**, plus 2-click **Confirm Remove** disconnect protection.
  - Completely isolated from the host repository and host Gemini API key.
- **📖 About:** Interactive architecture overview with a theme-aware **LangGraph Autonomous Workflow** diagram, live **Guardrail Sandbox** (test AST syntax, path-traversal, and `tests/` protection with zero API keys), 9-step pipeline breakdown, and safety/security guarantees.

### Safety, Security & Supported Actions
- **Fernet Encryption at Rest (`enc:v1:`):** Per-repo GitHub tokens, Gemini API keys, and webhook secrets are encrypted before being stored in PostgreSQL and masked in API responses.
- **Host API Key Guard:** Public sync and incident-creation routes block unregistered external repositories from consuming the host Gemini key.
- **Deterministic Code Guardrails:** Validates Python patches with `ast.parse()` before committing, hard-blocks `tests/` modifications (preventing test-masking), rejects `..` path traversal, and blocks destructive actions (`DELETE_DATABASE`, `DELETE_REPOSITORY`, `DROP_TABLES`, `RM_RF`).
- **Supported Remediation Actions:**
  - `FIX_PYTEST_CONFIG` — adds root `conftest.py` to fix `ModuleNotFoundError` / `sys.path` issues.
  - `ADD_DEPENDENCY` — adds missing PyPI packages to `requirements.txt`.
  - `UPDATE_FILE` — commits minimal, AST-validated patches to source/config files.
  - `CREATE_PULL_REQUEST` — opens or updates a PR from `autofixops/fix-*` into the target branch.

---

## Research Foundation

AutoFixOps is inspired by cloud-incident LLM research, extended into a practical, closed-loop DevOps system with AST safety guardrails, isolated GitHub branch execution, and real post-fix CI verification:

- **Primary paper:** *Recommending Root-Cause and Mitigation Steps for Cloud Incidents using Large Language Models* — Microsoft Research, **ICSE 2023**.
- **Supporting paper:** *Automatic Root Cause Analysis via Large Language Models for Cloud Incidents (RCACopilot)* — Microsoft Research & collaborating universities, **EuroSys 2024**.

---

## Tech Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **API & Webhooks** | FastAPI + Uvicorn | Async REST API, multi-repo onboarding, HMAC-SHA256 webhook receiver, analytics |
| **AI Engine** | Google Gemini (`langchain-google-genai`) | Structured-output classification, RCA, remediation planning, and safety checks |
| **Orchestration** | LangGraph | 9-stage stateful remediation graph with retry/escalation routing |
| **Task Queue** | Celery + Redis | Asynchronous background execution of remediation workflows |
| **Database** | PostgreSQL + SQLAlchemy | Persistent incidents, evidence logs, analyses, actions, diffs, patterns, and encrypted repo configs |
| **Security** | Cryptography (Fernet) + Python `ast` | Secret encryption at rest, syntax validation, and test-file edit protection |
| **Web Console** | Streamlit + Altair | 3-page dashboard with `@st.fragment` live polling, MTTR chart, diffs, and report export |
| **CI Integration** | PyGithub + GitHub Actions | Log extraction, branch isolation, commits, PR creation, diff caching, and CI verification |
| **Reverse Proxy** | Nginx | Single-origin routing with dynamic Docker DNS resolution and WebSocket support |

---

## Repository Structure

```text
AutoFixOps/
├── backend/       # FastAPI API, Gemini & GitHub services, LangGraph workflow, Celery worker, tests
├── frontend/      # 3-page Streamlit console with Altair MTTR chart, PR diffs & workflow diagram
├── deploy/        # Infrastructure & Nginx reverse-proxy configuration
├── migrations/    # Alembic database migrations
└── docs/          # Workflow state definitions and diagrams
```

---
