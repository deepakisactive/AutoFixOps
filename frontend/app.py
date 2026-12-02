"""
AutoFixOps — Production Web Console
3 clean pages:
  1. Live Demo        — Automated webhook monitoring for the demo repository (zero input required)
  2. Run on Your Repo — Public onboarding (requires user's GitHub Token + Gemini API Key)
  3. About            — Project overview, section guide, 9-step pipeline, and safety architecture
"""

import os
import time
import httpx
import streamlit as st
from datetime import datetime

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
API_BASE = os.environ.get("BACKEND_API_URL", "http://localhost:8000")
DEMO_REPO = os.environ.get("GITHUB_REPO", "deepakisactive/Test-AutoFixOps")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
API_TIMEOUT = 20

# ─────────────────────────────────────────────
# Page Setup & Clean Styling
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AutoFixOps — Autonomous CI/CD Remediation",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1220px; }
    .brand-title { font-size: 1.55rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em; margin-bottom: 0; }
    .brand-sub { font-size: 0.82rem; color: #64748B; margin-bottom: 1rem; }
    .page-header { font-size: 1.8rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em; margin-bottom: 0.1rem; }
    .page-sub { font-size: 0.95rem; color: #64748B; margin-bottom: 1.25rem; }

    .badge {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.74rem; font-weight: 600; letter-spacing: 0.02em;
    }
    .badge-resolved  { background: #DCFCE7; color: #166534; }
    .badge-escalated { background: #FEE2E2; color: #991B1B; }
    .badge-active    { background: #DBEAFE; color: #1E40AF; }
    .badge-retry     { background: #FEF3C7; color: #92400E; }

    .step-done   { color: #16A34A; font-weight: 600; font-size: 0.86rem; }
    .step-active { color: #2563EB; font-weight: 600; font-size: 0.86rem; }
    .step-fail   { color: #DC2626; font-weight: 600; font-size: 0.86rem; }
    .step-wait   { color: #94A3B8; font-size: 0.86rem; }
    .eta-pill    { background: #F1F5F9; color: #475569; padding: 2px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 500; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Session State
# ─────────────────────────────────────────────
def _init_session():
    defaults = {
        "page": "demo",
        "tracked_incident_id": None,
        "last_connected_repo": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_session()


# ─────────────────────────────────────────────
# API Helpers
# ─────────────────────────────────────────────
def _safe_json(r: httpx.Response):
    try:
        return r.json()
    except Exception:
        return {"detail": r.text or "Empty response"}


def api_get(path: str, params: dict | None = None) -> tuple[int, dict | list | None]:
    try:
        r = httpx.get(f"{API_BASE}{path}", params=params, timeout=API_TIMEOUT)
        return r.status_code, _safe_json(r)
    except httpx.ConnectError:
        return -1, {"detail": f"Cannot connect to backend at {API_BASE}"}
    except httpx.TimeoutException:
        return -2, {"detail": "Request timed out"}
    except Exception as e:
        return -3, {"detail": str(e)}


def api_post(path: str, data: dict | None = None) -> tuple[int, dict | list | None]:
    try:
        r = httpx.post(f"{API_BASE}{path}", json=data, timeout=API_TIMEOUT)
        return r.status_code, _safe_json(r)
    except httpx.ConnectError:
        return -1, {"detail": f"Cannot connect to backend at {API_BASE}"}
    except httpx.TimeoutException:
        return -2, {"detail": "Request timed out"}
    except Exception as e:
        return -3, {"detail": str(e)}


def api_delete(path: str) -> tuple[int, dict | None]:
    try:
        r = httpx.delete(f"{API_BASE}{path}", timeout=API_TIMEOUT)
        return r.status_code, (_safe_json(r) if r.text else {})
    except Exception as e:
        return -3, {"detail": str(e)}


# ─────────────────────────────────────────────
# Pipeline Metadata & Shared Components
# ─────────────────────────────────────────────
PIPELINE_STEPS = [
    ("📥", "Webhook Ingestion",   "CI failure event received & logged",        "~1s"),
    ("🔍", "Evidence Collection", "GitHub Actions logs extracted",             "~3s"),
    ("🏷️", "Classification",      "Failure category identified",               "~3s"),
    ("🔬", "Root-Cause Analysis", "Primary cause diagnosed by Gemini AI",      "~6s"),
    ("📋", "Remediation Plan",    "Minimal fix actions synthesized",           "~6s"),
    ("🛡️", "Safety Validation",   "Policy & AST safety guardrails verified",   "~4s"),
    ("⚙️", "Branch Execution",    "Patch committed to isolated fix branch",    "~10s"),
    ("✅", "CI Verification",     "GitHub Actions re-run validated",           "~30s"),
    ("🧠", "Pattern Learning",    "Resolution pattern saved for future runs",  "~3s"),
]

STATUS_STEP_MAP = {
    "OPEN":                1,
    "INVESTIGATING":       2,
    "CLASSIFYING":         3,
    "ROOT_CAUSE_ANALYSIS": 4,
    "REMEDIATING":         5,
    "SAFETY_CHECK":        6,
    "EXECUTING":           7,
    "VALIDATING":          8,
    "RESOLVED":            9,
    "RETRY":               5,
    "ESCALATED":           0,
}


def _status_badge(status: str) -> str:
    s = (status or "OPEN").upper()
    if s == "RESOLVED":
        cls = "badge-resolved"
    elif s == "ESCALATED":
        cls = "badge-escalated"
    elif s == "RETRY":
        cls = "badge-retry"
    else:
        cls = "badge-active"
    return f'<span class="badge {cls}">{s}</span>'


def _fmt_dt(dt_str: str) -> str:
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d · %H:%M UTC")
    except Exception:
        return dt_str or "—"


def render_live_tracker(incident_id: str, key_prefix: str):
    """Inline 9-step real-time progress tracker for any incident."""
    st_code, inc = api_get(f"/api/v1/incidents/{incident_id}")
    if st_code != 200 or not isinstance(inc, dict):
        st.warning("Could not load live status for this incident.")
        return

    current_status = inc.get("status", "OPEN")
    is_active = current_status not in ("RESOLVED", "ESCALATED")
    is_escalated = current_status == "ESCALATED"
    is_resolved = current_status == "RESOLVED"
    steps_done = STATUS_STEP_MAP.get(current_status, 1)

    with st.container(border=True):
        h1, h2 = st.columns([4, 1])
        h1.markdown(
            f"### Live Pipeline: `{inc.get('repository')}` · Run `{inc.get('pipeline_id')}` "
            f"{_status_badge(current_status)}",
            unsafe_allow_html=True,
        )
        if h2.button("Close", key=f"{key_prefix}_close_{incident_id}", use_container_width=True):
            st.session_state.tracked_incident_id = None
            st.rerun()

        if is_escalated:
            st.error("⚠️ Escalated — automated remediation could not safely pass CI.")
        elif is_resolved:
            st.success("✅ Resolved — fix passed GitHub Actions CI and Pull Request was opened.")
        else:
            st.info("🟢 Running autonomously — refreshing every 3 seconds...")

        overall_pct = (steps_done / len(PIPELINE_STEPS)) if not is_escalated else 1.0
        st.progress(
            overall_pct,
            text="Escalated" if is_escalated else f"Stage {steps_done} of {len(PIPELINE_STEPS)} ({int(overall_pct * 100)}%)",
        )

        for idx, (icon, name, desc, est_time) in enumerate(PIPELINE_STEPS):
            step_num = idx + 1
            if is_escalated:
                state_label, state_cls, bar_val = "⚠️ Escalated", "step-fail", 1.0
            elif step_num < steps_done or (step_num == steps_done and is_resolved):
                state_label, state_cls, bar_val = "✅ Complete", "step-done", 1.0
            elif step_num == steps_done:
                state_label, state_cls, bar_val = f"⏳ Running ({est_time})", "step-active", 0.55
            else:
                state_label, state_cls, bar_val = f"⏸ Pending ({est_time})", "step-wait", 0.0

            c1, c2, c3, c4 = st.columns([0.5, 4.5, 3, 2])
            c1.markdown(f"**{icon}**")
            c2.markdown(f"**{step_num}. {name}** <span class='eta-pill'>{est_time}</span> — {desc}", unsafe_allow_html=True)
            c3.progress(bar_val)
            c4.markdown(f'<span class="{state_cls}">{state_label}</span>', unsafe_allow_html=True)

        if is_active:
            b1, b2, _ = st.columns([1.2, 1.2, 5])
            if b1.button("🔁 Retry", key=f"{key_prefix}_retry_{incident_id}", use_container_width=True):
                api_post(f"/api/v1/incidents/{incident_id}/retry")
                st.rerun()
            if b2.button("⬆️ Escalate", key=f"{key_prefix}_esc_{incident_id}", use_container_width=True):
                api_post(f"/api/v1/incidents/{incident_id}/escalate")
                st.rerun()
            time.sleep(3)
            st.rerun()


# ─────────────────────────────────────────────
# Sidebar Navigation (3 Pages)
# ─────────────────────────────────────────────
def render_sidebar():
    with st.sidebar:
        st.markdown('<div class="brand-title">🛡️ AutoFixOps</div>', unsafe_allow_html=True)
        st.markdown('<div class="brand-sub">Autonomous CI/CD Remediation</div>', unsafe_allow_html=True)

        pages = {
            "🚀 Live Demo":        "demo",
            "🔧 Run on Your Repo": "public",
            "📖 About":            "about",
        }
        for label, key in pages.items():
            if st.button(
                label,
                use_container_width=True,
                type="primary" if st.session_state.page == key else "secondary",
            ):
                st.session_state.page = key
                st.rerun()

        st.divider()
        st.caption("**System Health**")
        api_status, api_body = api_get("/health")
        if api_status == 200 and isinstance(api_body, dict):
            st.success("API · Online")
            st.caption(f"🤖 AI: `{api_body.get('llm_model', GEMINI_MODEL)}`")
        else:
            st.error("API · Offline")


# ─────────────────────────────────────────────
# Page 1: Live Demo (Host Webhook Repo — Zero Input Required)
# ─────────────────────────────────────────────
def page_demo():
    st.markdown('<div class="page-header">Live Demo · Automated Webhook Pipeline</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="page-sub">Live webhook feed for <code>{DEMO_REPO}</code>. Every failed GitHub Actions run triggers autonomous remediation automatically — no manual input required.</div>',
        unsafe_allow_html=True,
    )

    h1, h2 = st.columns([3, 1.5])
    with h2:
        if st.button("🔄 Sync Latest Failure", type="primary", use_container_width=True):
            with st.spinner("Checking GitHub Actions…"):
                s_status, s_body = api_post(f"/api/v1/webhooks/github/sync?repository={DEMO_REPO}&branch=main")
            if s_status == 202 and isinstance(s_body, dict):
                if s_body.get("incident_id"):
                    st.session_state.tracked_incident_id = s_body["incident_id"]
                    st.rerun()
                else:
                    st.info(s_body.get("message", "No new failed runs found."))
            else:
                st.error(f"Sync failed (HTTP {s_status})")

    status, body = api_get("/api/v1/incidents/", params={"limit": 100})
    all_incidents = body if (status == 200 and isinstance(body, list)) else []
    incidents = [i for i in all_incidents if i.get("repository") == DEMO_REPO]

    total = len(incidents)
    resolved = sum(1 for i in incidents if i.get("status") == "RESOLVED")
    escalated = sum(1 for i in incidents if i.get("status") == "ESCALATED")
    active = total - resolved - escalated

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Demo Incidents", total)
    c2.metric("Active", active)
    c3.metric("Resolved", resolved)
    c4.metric("Escalated", escalated)

    if st.session_state.tracked_incident_id:
        st.divider()
        render_live_tracker(st.session_state.tracked_incident_id, key_prefix="demo")

    st.divider()
    st.subheader(f"Recent Webhook Incidents (`{DEMO_REPO}`)")
    if not incidents:
        st.info("No incidents recorded yet. Push a failing commit or click **Sync Latest Failure** above.")
        return

    for inc in incidents[-10:][::-1]:
        with st.container(border=True):
            r1, r2, r3, r4 = st.columns([2.5, 2, 2, 1.5])
            r1.markdown(f"**Run `{inc.get('pipeline_id', '—')}`** · `{inc.get('branch', 'main')}`")
            r2.markdown(_status_badge(inc.get("status", "")), unsafe_allow_html=True)
            r3.caption(_fmt_dt(inc.get("created_at", "")))
            if r4.button("Track", key=f"demo_trk_{inc['id']}", use_container_width=True):
                st.session_state.tracked_incident_id = inc["id"]
                st.rerun()


# ─────────────────────────────────────────────
# Page 2: Run on Your Repo (Public Users — Own Keys Required)
# ─────────────────────────────────────────────
def page_public():
    st.markdown('<div class="page-header">Run AutoFixOps on Your Repository</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Connect your own GitHub repository using your own GitHub Token and Google Gemini API Key. Your credentials stay isolated to your repository.</div>',
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.subheader("1. Connect Your Repository & Credentials")
        with st.form("public_repo_form"):
            c1, c2 = st.columns([3, 1.5])
            repo_input = c1.text_input("GitHub Repository *", placeholder="your-username/your-repo")
            branch_input = c2.text_input("Default Branch *", value="main")

            c3, c4 = st.columns(2)
            gh_token = c3.text_input(
                "Your GitHub Personal Access Token *",
                type="password",
                placeholder="ghp_... (repo + workflow scope)",
            )
            gemini_key = c4.text_input(
                "Your Google Gemini API Key *",
                type="password",
                placeholder="AIza... (required for your repo)",
            )
            wh_secret = st.text_input(
                "Webhook Secret (Optional — auto-generated if blank)",
                type="password",
                placeholder="Leave blank to auto-generate",
            )
            submitted = st.form_submit_button("🔗 Connect Repository", type="primary")

        if submitted:
            if not repo_input.strip() or not gh_token.strip() or not gemini_key.strip():
                st.error("Repository, GitHub Token, and Your Gemini API Key are all required.")
            else:
                payload = {
                    "repository": repo_input.strip(),
                    "default_branch": branch_input.strip() or "main",
                    "github_token": gh_token.strip(),
                    "gemini_api_key": gemini_key.strip(),
                    "webhook_secret": wh_secret.strip() or None,
                }
                res_code, res_body = api_post("/api/v1/repos/", data=payload)
                if res_code == 201 and isinstance(res_body, dict):
                    st.session_state.last_connected_repo = res_body
                    st.success(f"✅ Connected `{res_body['repository']}`!")
                else:
                    st.error(f"Could not connect repository (HTTP {res_code}): {(res_body or {}).get('detail', '')}")

        if st.session_state.last_connected_repo:
            info = st.session_state.last_connected_repo
            st.info(
                f"**2. Add this Webhook in GitHub (`{info['repository']}` → Settings → Webhooks → Add webhook):**\n"
                f"- **Payload URL:** `http://52.91.177.18/api/v1/webhooks/github`\n"
                f"- **Content type:** `application/json`\n"
                f"- **Secret:** `{info.get('webhook_secret', '')}`\n"
                f"- **Events:** **Let me select individual events** → **Workflow runs**"
            )

    st.divider()
    st.subheader("Connected Public Repositories")
    r_code, repos = api_get("/api/v1/repos/")
    public_repos = [r for r in (repos or []) if r.get("repository") != DEMO_REPO] if r_code == 200 else []

    if not public_repos:
        st.caption("No external repositories connected yet.")
    else:
        for rc in public_repos:
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([3.5, 2.5, 2, 1.5])
                c1.markdown(f"**{rc['repository']}** (`{rc['default_branch']}`)")
                c2.caption("GitHub Token: ✓ · Gemini Key: ✓ · Webhook: ✓")
                if c3.button("🔄 Sync Latest Failure", key=f"pub_sync_{rc['id']}", use_container_width=True):
                    s_code, s_body = api_post(
                        f"/api/v1/webhooks/github/sync?repository={rc['repository']}&branch={rc['default_branch']}"
                    )
                    if s_code == 202 and isinstance(s_body, dict) and s_body.get("incident_id"):
                        st.session_state.tracked_incident_id = s_body["incident_id"]
                        st.rerun()
                    else:
                        st.info((s_body or {}).get("message", "No new failed runs found."))
                if c4.button("Disconnect", key=f"pub_del_{rc['id']}", use_container_width=True):
                    d_code, _ = api_delete(f"/api/v1/repos/{rc['id']}")
                    if d_code == 204:
                        st.rerun()

    if st.session_state.tracked_incident_id:
        st.divider()
        render_live_tracker(st.session_state.tracked_incident_id, key_prefix="pub")


# ─────────────────────────────────────────────
# Page 3: About & How It Works
# ─────────────────────────────────────────────
def page_about():
    st.markdown('<div class="page-header">About AutoFixOps</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Autonomous AI-driven diagnosis, safe branch execution, and live CI verification for GitHub Actions failures.</div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        **AutoFixOps** automates the end-to-end recovery loop when a CI/CD pipeline breaks. Instead of developers manually
        reading multi-page error logs, diagnosing missing imports or dependencies, patching files, and re-running builds,
        AutoFixOps handles the entire cycle autonomously and opens a verified Pull Request for human review.
        """
    )

    st.divider()
    st.subheader("How the Sections Work")
    s1, s2 = st.columns(2)
    with s1:
        with st.container(border=True):
            st.markdown("#### 🚀 Live Demo")
            st.markdown(
                f"Monitors `{DEMO_REPO}` automatically via GitHub Webhooks. Whenever CI fails on `main`, an incident is created "
                "immediately without any manual input, and you can watch all 9 remediation steps execute live."
            )
    with s2:
        with st.container(border=True):
            st.markdown("#### 🔧 Run on Your Repo")
            st.markdown(
                "Lets anyone use AutoFixOps on their own GitHub repository. You enter your repository (`owner/repo`), "
                "your GitHub Token, and **your own Gemini API key**, then attach the generated webhook URL to your repo."
            )

    st.divider()
    st.subheader("9-Step Autonomous Remediation Pipeline")
    cols = st.columns(3)
    for idx, (icon, name, desc, eta) in enumerate(PIPELINE_STEPS):
        with cols[idx % 3]:
            with st.container(border=True):
                st.markdown(f"**{idx + 1}. {icon} {name}** · `{eta}`")
                st.caption(desc)

    st.divider()
    st.subheader("Safety Guarantees & Tech Stack")
    g1, g2 = st.columns(2)
    with g1:
        st.markdown(
            """
            **Built-In Guardrails**
            - **Branch Isolation:** Never commits to `main` — every incident runs on `autofixops/fix-<id>`.
            - **Pre-Execution Audit:** Blocks destructive operations and test-masking edits.
            - **Genuine CI Verification:** Marks an incident `RESOLVED` only after GitHub Actions passes on the fix branch.
            - **Loop Protection:** Ignores webhook events originating from `autofixops/*` branches.
            """
        )
    with g2:
        st.markdown(
            """
            **Architecture Stack**
            - **API & Webhooks:** FastAPI + Uvicorn (HMAC-SHA256 verification)
            - **AI Engine:** Google Gemini (`gemini-3.5-flash-lite`) via LangChain structured output
            - **Orchestration:** LangGraph stateful workflow + Celery & Redis workers
            - **Persistence & UI:** PostgreSQL + Streamlit
            """
        )


# ─────────────────────────────────────────────
# Router
# ─────────────────────────────────────────────
def main():
    render_sidebar()
    page = st.session_state.page
    if page == "demo":
        page_demo()
    elif page == "public":
        page_public()
    elif page == "about":
        page_about()
    else:
        page_demo()


if __name__ == "__main__":
    main()
