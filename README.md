# AutoFixOps

> **Autonomous CI/CD pipeline remediation platform powered by LangGraph, Google Gemini, FastAPI, Celery, and GitHub Webhooks.**

🌐 **Live Web Console:** http://52.91.177.18/  
📘 **API Documentation:** http://52.91.177.18/docs

---

## What AutoFixOps Does

AutoFixOps eliminates manual CI/CD failure triage. Whenever a GitHub Actions workflow fails on a connected repository, AutoFixOps automatically:

1. **Ingests the failure** via a signed GitHub `workflow_run` webhook.
2. **Collects CI logs** directly from the failed GitHub Actions job.
3. **Classifies & diagnoses** the root cause using **Google Gemini (`gemini-3.5-flash-lite`)**.
4. **Plans & audits** a minimal fix against strict safety guardrails (blocking destructive actions and test-masking edits).
5. **Executes on an isolated branch** (`autofixops/fix-*`) — never committing directly to `main`.
6. **Validates against real CI** by waiting for GitHub Actions to pass on the fix branch before opening a Pull Request and marking the incident `RESOLVED`.
7. **Learns patterns** in PostgreSQL to accelerate future recurring incidents.

---

## Use AutoFixOps on Your Own Repository

Anyone can connect their own GitHub repository directly from the live console:

1. Open **http://52.91.177.18/** and go to **Webhook Setup**.
2. Enter your repository (`owner/repo`), default branch, and GitHub Personal Access Token (`repo` + `workflow` scope), then click **Connect Repository**. *(You can also provide your own Gemini API key or use the platform default.)*
3. Copy the generated **Webhook Secret** and add a webhook in your GitHub repository (**Settings → Webhooks → Add webhook**):
   - **Payload URL:** `http://52.91.177.18/api/v1/webhooks/github`
   - **Content type:** `application/json`
   - **Events:** **Workflow runs**
4. Trigger any CI run — failures will appear automatically in **Incidents** and **Live Tracker**.

---

## Workflow Architecture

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
    validate_fix -- Failed under retry limit --> plan_remediation
    validate_fix -- Failed limit reached --> escalate

    extract_learning --> END
    escalate --> END
```

---

## Tech Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **API & Webhooks** | FastAPI + Uvicorn | Async REST API, multi-repo onboarding, HMAC-SHA256 GitHub webhook receiver |
| **AI Engine** | Google Gemini (`langchain-google-genai`) | Structured-output failure classification, RCA, remediation planning, safety checks |
| **Orchestration** | LangGraph | 9-step stateful remediation graph with `MemorySaver` checkpoints |
| **Task Queue** | Celery + Redis | Asynchronous background execution of remediation workflows |
| **Database** | PostgreSQL + SQLAlchemy | Persistent incidents, evidence, analyses, actions, learning patterns, and repo configs |
| **Web Console** | Streamlit | Multi-page production UI (`Overview`, `Incidents`, `Live Tracker`, `Webhook Setup`) |
| **CI Integration** | PyGithub + GitHub Actions | Log extraction, branch isolation, commits, PR creation, and live CI verification |

---

## Repository Structure

```text
AutoFixOps/
├── backend/       # FastAPI API, Gemini & GitHub services, LangGraph workflow, Celery worker, tests
├── frontend/      # Production Streamlit web console
├── deploy/        # Infrastructure & reverse-proxy configuration
├── migrations/    # Alembic database migrations
└── docs/          # State definitions & workflow diagram
```

---

## License

MIT — see [`LICENSE`](LICENSE).
