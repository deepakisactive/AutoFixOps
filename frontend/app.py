"""
AutoFixOps — Autonomous DevOps Pipeline Remediation Platform
Streamlit frontend that talks to the FastAPI backend via REST.
"""

import os
import time
import json
import httpx
import streamlit as st
from datetime import datetime

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
API_BASE = os.environ.get("BACKEND_API_URL", "http://localhost:8000")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
API_TIMEOUT = 30  # seconds

# Default Demo / Repository Settings
DEFAULT_REPO = os.environ.get("GITHUB_REPO", "deepakisactive/Test-AutoFixOps")
DEFAULT_BRANCH = os.environ.get("GITHUB_BRANCH", "main")

# ─────────────────────────────────────────────
# Page Setup
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AutoFixOps",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; }
    .main-title { font-size: 2rem; font-weight: 700; color: #1E3A8A; margin-bottom: 0.1rem; }
    .sub-title  { font-size: 1rem; color: #6B7280; margin-bottom: 1.5rem; }
    .step-done  { color: #16A34A; font-weight: 600; }
    .step-active{ color: #2563EB; font-weight: 600; }
    .step-fail  { color: #DC2626; font-weight: 600; }
    .step-wait  { color: #9CA3AF; }
    .time-badge { background: #F3F4F6; color: #4B5563; padding: 2px 8px; border-radius: 12px; font-size: 0.78rem; font-weight: 500; }
    .tag        { display:inline-block; padding:2px 8px; border-radius:4px;
                  font-size:0.78rem; font-weight:600; margin-right:4px; }
    .tag-open       { background:#DBEAFE; color:#1D4ED8; }
    .tag-resolved   { background:#DCFCE7; color:#15803D; }
    .tag-escalated  { background:#FEF2F2; color:#B91C1C; }
    .tag-other      { background:#F3F4F6; color:#374151; }
    .tag-critical   { background:#FEE2E2; color:#991B1B; }
    .tag-high       { background:#FFEDD5; color:#9A3412; }
    .tag-medium     { background:#FEF9C3; color:#854D0E; }
    .tag-low        { background:#DCFCE7; color:#166534; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Session State Initialisation
# ─────────────────────────────────────────────
def _init_session():
    defaults = {
        "current_incident_id": None,
        "last_created_incident": None,
        "workflow_log": [],
        "page": "dashboard",
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_session()


# ─────────────────────────────────────────────
# API helpers (No Authentication Required)
# ─────────────────────────────────────────────
def _headers():
    return {"Content-Type": "application/json"}


def api_get(path: str, params: dict | None = None) -> tuple[int, dict | list | None]:
    try:
        r = httpx.get(f"{API_BASE}{path}", headers=_headers(), params=params, timeout=API_TIMEOUT)
        return r.status_code, _safe_json(r)
    except httpx.ConnectError:
        return -1, {"detail": f"Cannot connect to API at {API_BASE}"}
    except httpx.TimeoutException:
        return -2, {"detail": "Request timed out"}
    except Exception as e:
        return -3, {"detail": str(e)}


def api_post(path: str, data: dict | None = None, form: dict | None = None) -> tuple[int, dict | list | None]:
    try:
        if form:
            r = httpx.post(f"{API_BASE}{path}", data=form, timeout=API_TIMEOUT)
        else:
            r = httpx.post(f"{API_BASE}{path}", headers=_headers(), json=data, timeout=API_TIMEOUT)
        return r.status_code, _safe_json(r)
    except httpx.ConnectError:
        return -1, {"detail": f"Cannot connect to API at {API_BASE}"}
    except httpx.TimeoutException:
        return -2, {"detail": "Request timed out"}
    except Exception as e:
        return -3, {"detail": str(e)}


def _safe_json(r: httpx.Response):
    try:
        return r.json()
    except Exception:
        return {"detail": r.text or "Empty response"}


# ─────────────────────────────────────────────
# Status helpers
# ─────────────────────────────────────────────
STATUS_COLORS = {
    "OPEN": "tag-open",
    "RESOLVED": "tag-resolved",
    "ESCALATED": "tag-escalated",
}
SEV_COLORS = {
    "critical": "tag-critical",
    "high": "tag-high",
    "medium": "tag-medium",
    "low": "tag-low",
}

# Workflow pipeline steps in order: (icon, name, description, estimated_time)
PIPELINE_STEPS = [
    ("📥", "Submission",          "Incident created in system",           "~1s"),
    ("🔍", "Evidence Collection", "Raw logs / CI artifacts gathered",      "~3s"),
    ("🏷️", "Classification",     "Failure type categorised by Gemini API", "~3s"),
    ("🔬", "Root-Cause Analysis", "Primary cause identified by Gemini API", "~6s"),
    ("📋", "Remediation Plan",    "Fix actions produced by Gemini API",    "~6s"),
    ("🛡️", "Safety Validation",  "Plan safety-checked by Gemini API",     "~4s"),
    ("⚙️", "Execution",          "Remediation actions executed",         "~10s"),
    ("✅", "Post-Fix Validation", "CI pipeline outcome verified",         "~30s"),
    ("🧠", "Learning",            "Pattern stored to prevent recurrence",  "~3s"),
]

# Map incident status → how many steps are complete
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


def _status_tag(status: str) -> str:
    cls = STATUS_COLORS.get(status, "tag-other")
    return f'<span class="tag {cls}">{status}</span>'


def _sev_tag(sev: str) -> str:
    cls = SEV_COLORS.get(sev.lower(), "tag-other")
    return f'<span class="tag {cls}">{sev.upper()}</span>'


def _fmt_dt(dt_str: str) -> str:
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d %H:%M UTC")
    except Exception:
        return dt_str


# ─────────────────────────────────────────────
# Sidebar — Navigation (Authentication Removed)
# ─────────────────────────────────────────────
def render_sidebar():
    with st.sidebar:
        st.markdown('<div class="main-title">🛡️ AutoFixOps</div>', unsafe_allow_html=True)
        st.caption("Autonomous DevOps Remediation")
        st.divider()

        # Navigation
        st.subheader("Navigation")
        pages = {
            "🏠 Dashboard":        "dashboard",
            "➕ Submit Incident":  "submit",
            "📋 All Incidents":    "list",
            "🔎 Track Workflow":   "track",
        }
        for label, key in pages.items():
            if st.button(label, use_container_width=True,
                         type="primary" if st.session_state.page == key else "secondary"):
                st.session_state.page = key
                st.rerun()

        st.divider()

        # System Status (live)
        st.subheader("System Status")
        with st.spinner("Checking..."):
            api_status, api_body = api_get("/health")
        active_model = GEMINI_MODEL
        if api_status == 200:
            env = api_body.get("environment", "?") if api_body else "?"
            active_model = (api_body or {}).get("llm_model", GEMINI_MODEL)
            llm_ready = (api_body or {}).get("llm_configured", False)
            st.success(f"API ✓ ({env})")
            if llm_ready:
                st.success(f"Gemini API ✓ ({active_model})")
            else:
                st.warning("Gemini API Key missing — set GEMINI_API_KEY")
        else:
            st.error(f"API ✗ ({api_status})")

        st.caption(f"API: `{API_BASE}`")
        st.caption(f"LLM: `{active_model}`")


# ─────────────────────────────────────────────
# Page: Dashboard
# ─────────────────────────────────────────────
def page_dashboard():
    st.markdown('<div class="main-title">AutoFixOps Dashboard</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-title">Autonomous DevOps Pipeline Remediation Platform</div>',
                unsafe_allow_html=True)

    status, body = api_get("/api/v1/incidents/", params={"limit": 100})
    incidents = body if (status == 200 and isinstance(body, list)) else []

    total     = len(incidents)
    resolved  = sum(1 for i in incidents if i.get("status") == "RESOLVED")
    escalated = sum(1 for i in incidents if i.get("status") == "ESCALATED")
    open_inc  = sum(1 for i in incidents if i.get("status") == "OPEN")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Incidents",  total)
    c2.metric("Open",             open_inc)
    c3.metric("Resolved",         resolved)
    c4.metric("Escalated",        escalated)

    st.divider()

    # Workflow pipeline diagram
    st.subheader("AutoFixOps Workflow")
    st.caption("The 9-step autonomous remediation pipeline")

    cols = st.columns(len(PIPELINE_STEPS))
    for idx, (icon, name, desc, est_time) in enumerate(PIPELINE_STEPS):
        with cols[idx]:
            st.markdown(f"**{icon}**")
            st.caption(f"**{name}**")
            st.caption(f"{desc} ({est_time})")

    st.divider()

    # LLM inference info
    st.subheader("AI Inference Engine")
    st.info(
        f"**Google Gemini API (`{GEMINI_MODEL}`)** — Unified cloud model handling "
        "Failure Classification, Root-Cause Analysis, Remediation Planning, "
        "Safety Validation, and Learning Extraction."
    )

    # Recent incidents
    if incidents:
        st.divider()
        st.subheader("Recent Incidents")
        for inc in incidents[-5:][::-1]:
            with st.expander(
                f"{inc.get('repository','')} / {inc.get('branch','')}  "
                f"— {inc.get('status','')}  ({inc.get('severity','').upper()})",
                expanded=False
            ):
                c1, c2, c3 = st.columns(3)
                c1.markdown(f"**ID:** `{inc['id']}`")
                c2.markdown(f"**Pipeline:** `{inc.get('pipeline_id','')}`")
                c3.markdown(f"**Created:** {_fmt_dt(inc.get('created_at',''))}")
                col_btn1, col_btn2 = st.columns(2)
                if col_btn1.button("Track Workflow", key=f"dash_track_{inc['id']}"):
                    st.session_state.current_incident_id = inc["id"]
                    st.session_state.page = "track"
                    st.rerun()


# ─────────────────────────────────────────────
# Page: Submit Incident
# ─────────────────────────────────────────────
def page_submit():
    st.markdown('<div class="main-title">➕ Trigger / Submit Incident</div>', unsafe_allow_html=True)
    st.caption("Automatically sync failed GitHub Actions runs via webhook/API — no manual Run ID needed.")

    # Show prompt/shortcut if an incident was just submitted
    if st.session_state.get("last_created_incident"):
        last_inc = st.session_state.last_created_incident
        inc_id_banner = last_inc.get("id") or last_inc.get("incident_id")
        st.success(f"✅ Recent Incident Created: `{inc_id_banner}`")
        col_btn1, col_btn2 = st.columns([1, 3])
        if inc_id_banner and col_btn1.button("🔎 Track This Incident Now →", type="primary", key="btn_track_recent_outside"):
            st.session_state.current_incident_id = inc_id_banner
            st.session_state.page = "track"
            st.rerun()
        if col_btn2.button("Dismiss", key="btn_dismiss_recent"):
            st.session_state.last_created_incident = None
            st.rerun()
        st.divider()

    # ── 1-Click Auto-Sync Latest Failed GitHub Run (Zero Run ID Input) ──
    st.subheader("⚡ Quick Auto-Remediate (No Run ID Required)")
    qcol1, qcol2, qcol3 = st.columns([3, 2, 2])
    with qcol1:
        sync_repo = st.text_input("Repository", value=DEFAULT_REPO, placeholder="org/repo-name", key="sync_repo")
    with qcol2:
        sync_branch = st.text_input("Branch", value=DEFAULT_BRANCH, placeholder="main", key="sync_branch")
    with qcol3:
        st.write("")
        st.write("")
        auto_sync_clicked = st.button("🚀 Auto-Detect & Fix Latest Failure", type="primary", use_container_width=True)

    if auto_sync_clicked:
        if not sync_repo.strip():
            st.error("Repository is required.")
        else:
            with st.spinner("Checking GitHub Actions for latest failed run…"):
                s_status, s_body = api_post(
                    f"/api/v1/webhooks/github/sync?repository={sync_repo.strip()}&branch={sync_branch.strip()}"
                )
            if s_status == 202 and s_body:
                outcome = s_body.get("status")
                if outcome in ("accepted", "already_tracked") and s_body.get("incident_id"):
                    st.session_state.current_incident_id = s_body["incident_id"]
                    st.session_state.last_created_incident = s_body
                    if outcome == "accepted":
                        st.session_state.page = "track"
                        st.rerun()
                    else:
                        st.info(f"{s_body.get('message')} Click Track above to view it.")
                else:
                    st.info(s_body.get("message", "No new failed runs found."))
            else:
                detail = s_body.get("detail", "Unknown error") if s_body else "No response"
                st.error(f"Auto-sync failed (HTTP {s_status}): {detail}")

    st.divider()

    # ── Custom Submission with Optional Run Picker ───────────────────
    with st.expander("🛠️ Custom Incident Submission (Optional Run Picker)", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            repo = st.text_input("Repository *", value=DEFAULT_REPO, placeholder="org/repo-name", key="custom_repo")
            branch = st.text_input("Branch *", value=DEFAULT_BRANCH, placeholder="main", key="custom_branch")
        with col2:
            severity = st.selectbox("Severity", ["high", "critical", "medium", "low"], index=0, key="custom_sev")
            # Fetch recent failed runs cleanly so user can pick one or use Auto-detect
            run_options = ["Auto-detect latest failed run"]
            if st.button("🔄 Load Recent Failed Runs", key="load_runs_btn"):
                r_status, r_body = api_get("/api/v1/incidents/github/runs", params={"repository": repo.strip(), "branch": branch.strip()})
                if r_status == 200 and isinstance(r_body, dict):
                    st.session_state["fetched_failed_runs"] = r_body.get("runs", [])
                else:
                    st.warning(f"Could not fetch GitHub runs: {(r_body or {}).get('detail', r_status)}")
            for run in st.session_state.get("fetched_failed_runs", []):
                run_options.append(f"{run['id']} — {run.get('name', 'CI')} ({run.get('head_branch', '')})")
            selected_run = st.selectbox("Failed CI Run (optional)", run_options, key="custom_run_select")

        if st.button("🚀 Submit Incident", type="primary", key="custom_submit_btn"):
            if not repo.strip() or not branch.strip():
                st.error("Repository and Branch are required.")
            else:
                chosen_pipeline = None
                if selected_run != "Auto-detect latest failed run":
                    chosen_pipeline = selected_run.split(" — ")[0].strip()

                payload = {
                    "repository": repo.strip(),
                    "branch": branch.strip(),
                    "pipeline_id": chosen_pipeline,
                    "severity": severity,
                    "status": "OPEN",
                    "retry_count": 0,
                }
                with st.spinner("Submitting incident to API…"):
                    status, body = api_post("/api/v1/incidents/", data=payload)

                if status == 201 and body:
                    inc_id = body.get("id")
                    st.session_state.current_incident_id = inc_id
                    st.session_state.last_created_incident = body
                    st.session_state.page = "track"
                    st.rerun()
                else:
                    detail = body.get("detail", "Unknown error") if body else "No response"
                    st.error(f"Failed to create incident (HTTP {status}): {detail}")

    # ── GitHub Webhook Setup & AWS Guidance ──────────────────────────
    with st.expander("🔗 GitHub Webhook Setup (Fully Automatic on AWS)", expanded=True):
        st.markdown(
            """
            Configure this webhook once in your GitHub repository (**Settings → Webhooks → Add webhook**)
            so every failed CI run automatically triggers AutoFixOps without opening the UI:
            - **Payload URL:** `https://<your-aws-domain-or-alb>/api/v1/webhooks/github`
            - **Content type:** `application/json`
            - **Secret:** matches `GITHUB_WEBHOOK_SECRET` in `.env`
            - **Events:** select **Let me select individual events** → check **Workflow runs**
            """
        )
        if st.button("🧪 Test Webhook Pipeline (Simulate Latest Failure)", key="test_webhook_btn"):
            r_status, r_body = api_get("/api/v1/incidents/github/runs", params={"repository": sync_repo.strip(), "branch": sync_branch.strip(), "limit": 1})
            runs = (r_body or {}).get("runs", []) if r_status == 200 else []
            run_id = runs[0]["id"] if runs else int(time.time())
            fake_payload = {
                "action": "completed",
                "repository": {"full_name": sync_repo.strip()},
                "workflow_run": {
                    "id": run_id,
                    "conclusion": "failure",
                    "name": "CI",
                    "repository": {"full_name": sync_repo.strip()},
                    "head_branch": sync_branch.strip() or "main",
                },
            }
            with st.spinner("Sending simulated GitHub workflow_run webhook…"):
                wh_status, wh_body = api_post("/api/v1/webhooks/github", data=fake_payload)
            if wh_status == 202 and wh_body:
                st.success(f"Webhook result: {wh_body.get('status')} — {wh_body.get('message')}")
                if wh_body.get("incident_id"):
                    st.session_state.current_incident_id = wh_body["incident_id"]
                    st.session_state.last_created_incident = wh_body
            else:
                st.error(f"Webhook failed (HTTP {wh_status}): {wh_body}")


# ─────────────────────────────────────────────
# Page: Incident List
# ─────────────────────────────────────────────
def page_list():
    st.markdown('<div class="main-title">📋 All Incidents</div>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns([2, 1, 1])
    with col1:
        search = st.text_input("Filter by repository", placeholder="org/repo")
    with col2:
        sev_filter = st.selectbox("Severity", ["All", "critical", "high", "medium", "low"])
    with col3:
        status_filter = st.selectbox("Status", ["All", "OPEN", "RESOLVED", "ESCALATED", "RETRY"])

    if st.button("🔄 Refresh", type="secondary"):
        st.rerun()

    with st.spinner("Loading incidents…"):
        status, body = api_get("/api/v1/incidents/", params={"limit": 100, "skip": 0})

    if status != 200:
        detail = body.get("detail", "Error") if body else "Error"
        st.error(f"Failed to load incidents (HTTP {status}): {detail}")
        return

    incidents = body if isinstance(body, list) else []

    if search:
        incidents = [i for i in incidents if search.lower() in i.get("repository", "").lower()]
    if sev_filter != "All":
        incidents = [i for i in incidents if i.get("severity", "").lower() == sev_filter]
    if status_filter != "All":
        incidents = [i for i in incidents if i.get("status", "") == status_filter]

    st.caption(f"Showing {len(incidents)} incident(s)")

    if not incidents:
        st.info("No incidents found. Submit one to get started.")
        return

    for inc in incidents[::-1]:
        with st.container():
            c1, c2, c3, c4, c5 = st.columns([3, 2, 1, 1, 2])
            c1.markdown(f"**{inc.get('repository','?')}** / `{inc.get('branch','?')}`")
            c2.markdown(f"Pipeline: `{inc.get('pipeline_id','?')}`")
            c3.markdown(_status_tag(inc.get("status", "")), unsafe_allow_html=True)
            c4.markdown(_sev_tag(inc.get("severity", "")),  unsafe_allow_html=True)
            with c5:
                btn_col1, btn_col2, btn_col3 = st.columns(3)
                if btn_col1.button("Track", key=f"list_track_{inc['id']}"):
                    st.session_state.current_incident_id = inc["id"]
                    st.session_state.page = "track"
                    st.rerun()
                if inc.get("status") not in ("RESOLVED", "ESCALATED"):
                    if btn_col2.button("Retry", key=f"list_retry_{inc['id']}"):
                        rs, rb = api_post(f"/api/v1/incidents/{inc['id']}/retry")
                        if rs == 200:
                            st.success(f"Retry queued for `{inc['id']}`")
                            time.sleep(0.5)
                            st.rerun()
                        else:
                            st.error(f"Retry failed: {rb}")
                if btn_col3.button("⬆ Esc.", key=f"list_esc_{inc['id']}"):
                    es, eb = api_post(f"/api/v1/incidents/{inc['id']}/escalate")
                    if es == 200:
                        st.success("Escalated.")
                        time.sleep(0.5)
                        st.rerun()
                    else:
                        st.error(f"Escalation failed: {eb}")
            st.caption(f"ID: `{inc['id']}`  ·  Created: {_fmt_dt(inc.get('created_at',''))}")
            st.divider()


# ─────────────────────────────────────────────
# Page: Track Workflow (Real-time Bars + Timers)
# ─────────────────────────────────────────────
def page_track():
    st.markdown('<div class="main-title">🔎 Track Workflow</div>', unsafe_allow_html=True)
    st.caption("Monitor the AutoFixOps 9-step remediation pipeline in real-time.")

    # Incident ID input
    col1, col2 = st.columns([4, 1])
    with col1:
        incident_id = st.text_input(
            "Incident ID (UUID)",
            value=st.session_state.current_incident_id or "",
            placeholder="e.g. 550e8400-e29b-41d4-a716-446655440000",
            key="track_incident_id_input",
        )
    with col2:
        st.write("")
        st.write("")
        refresh = st.button("🔄 Refresh", type="secondary")

    if not incident_id:
        st.info("Enter an Incident ID above, or submit an incident first.")
        return

    # ── Fetch incident ───────────────────────────────────────────────
    with st.spinner("Fetching incident…"):
        inc_status, inc_body = api_get(f"/api/v1/incidents/{incident_id.strip()}")

    if inc_status == 404:
        st.error("Incident not found. Check the ID.")
        return
    if inc_status != 200:
        detail = inc_body.get("detail", "Error") if inc_body else "Error"
        st.error(f"API error (HTTP {inc_status}): {detail}")
        return

    inc = inc_body
    current_status = inc.get("status", "OPEN")
    is_active = current_status not in ("RESOLVED", "ESCALATED")

    # ── Live Status Banner & Auto-Refresh ────────────────────────────
    if is_active:
        col_banner, col_toggle = st.columns([3, 1])
        with col_banner:
            st.info("🟢 **Live Tracking Active**: Auto-refreshing every 3s as the pipeline executes...")
        with col_toggle:
            auto_refresh_enabled = st.checkbox("Auto-refresh", value=True, key="cb_auto_refresh")
    else:
        auto_refresh_enabled = False

    # ── Incident summary card ────────────────────────────────────────
    st.subheader("Incident Summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Repository",  inc.get("repository", "?"))
    c2.metric("Branch",      inc.get("branch", "?"))
    c3.metric("Pipeline ID", inc.get("pipeline_id", "?"))
    c4.metric("Retry Count", inc.get("retry_count", 0))

    col_s, col_v, col_dt = st.columns(3)
    col_s.markdown(f"**Status:** {_status_tag(current_status)}", unsafe_allow_html=True)
    col_v.markdown(f"**Severity:** {_sev_tag(inc.get('severity',''))}", unsafe_allow_html=True)
    col_dt.markdown(f"**Updated:** {_fmt_dt(inc.get('updated_at',''))}")

    st.divider()

    # ── Overall Pipeline Progress ────────────────────────────────────
    steps_done = STATUS_STEP_MAP.get(current_status, 1)
    is_escalated = current_status == "ESCALATED"
    is_resolved = current_status == "RESOLVED"

    st.subheader("Remediation Pipeline Progress")

    if is_escalated:
        st.error("⚠️ This incident has been ESCALATED — requires manual human intervention.")
    elif is_resolved:
        st.success("🎉 Incident successfully RESOLVED! All pipeline stages passed.")

    overall_pct = (steps_done / len(PIPELINE_STEPS)) if not is_escalated else 1.0
    st.progress(
        overall_pct,
        text=f"{'ESCALATED' if is_escalated else f'Stage {steps_done} of {len(PIPELINE_STEPS)} complete ({int(overall_pct * 100)}%)'}"
    )

    st.write("")
    st.markdown("#### Stage Details & Real-Time Progress")

    # Step-by-step grid with real-time bars and estimated durations
    for idx, (icon, name, desc, est_time) in enumerate(PIPELINE_STEPS):
        step_num = idx + 1

        if is_escalated:
            state_label = "⚠️ Escalated"
            state_cls   = "step-fail"
            bar_val     = 1.0
        elif step_num < steps_done:
            state_label = "✅ Complete"
            state_cls   = "step-done"
            bar_val     = 1.0
        elif step_num == steps_done:
            if is_resolved:
                state_label = "✅ Complete"
                state_cls   = "step-done"
                bar_val     = 1.0
            else:
                state_label = f"⏳ In Progress ({est_time})"
                state_cls   = "step-active"
                bar_val     = 0.55
        else:
            state_label = f"⏸ Pending ({est_time})"
            state_cls   = "step-wait"
            bar_val     = 0.0

        with st.container():
            col_icon, col_info, col_bar, col_status = st.columns([1, 4, 3, 2])
            col_icon.markdown(f"### {icon}")
            with col_info:
                st.markdown(f"**Step {step_num}: {name}** <span class='time-badge'>Est: {est_time}</span>", unsafe_allow_html=True)
                st.caption(desc)
            with col_bar:
                st.write("")
                st.progress(bar_val)
            with col_status:
                st.write("")
                st.markdown(f'<span class="{state_cls}">{state_label}</span>', unsafe_allow_html=True)
            st.divider()

    # ── Actions panel ────────────────────────────────────────────────
    st.subheader("Actions")
    btn1, btn2, btn3 = st.columns(3)

    if current_status not in ("RESOLVED", "ESCALATED"):
        if btn1.button("🔁 Retry Workflow", type="primary"):
            rs, rb = api_post(f"/api/v1/incidents/{incident_id}/retry")
            if rs == 200:
                st.success(f"Retry queued. New retry count: {rb.get('retry_count','?')}")
                time.sleep(0.5)
                st.rerun()
            else:
                st.error(f"Retry failed (HTTP {rs}): {rb.get('detail','')}")
    else:
        btn1.button("🔁 Retry Workflow", disabled=True,
                    help=f"Cannot retry — incident is {current_status}")

    if btn2.button("⬆️ Escalate"):
        es, eb = api_post(f"/api/v1/incidents/{incident_id}/escalate")
        if es == 200:
            st.success("Incident escalated to human review.")
            time.sleep(0.5)
            st.rerun()
        else:
            st.error(f"Escalation failed (HTTP {es}): {eb.get('detail','')}")

    btn3.button("🔔 PagerDuty Alert",
                disabled=True,
                help="Unavailable — PagerDuty integration not configured")

    st.divider()

    # ── Associated analyses ──────────────────────────────────────────
    st.subheader("📊 Analyses (Root-Cause)")
    _show_analyses(incident_id)

    # ── Associated actions ───────────────────────────────────────────
    st.subheader("⚙️ Remediation Actions")
    _show_actions()

    # ── Associated validations ───────────────────────────────────────
    st.subheader("✅ Post-Fix Validations")
    _show_validations()

    # ── Raw incident JSON ────────────────────────────────────────────
    with st.expander("🔧 Raw Incident JSON", expanded=False):
        st.json(inc)

    # Trigger live auto-refresh if active
    if auto_refresh_enabled:
        time.sleep(3)
        st.rerun()


def _show_analyses(incident_id: str):
    st.caption(
        "Analyses are created by the Celery worker (LangGraph workflow). "
        "Enter a known Analysis ID to retrieve it, or see the raw incident JSON above."
    )
    analysis_id = st.text_input("Analysis ID (UUID)", key="analysis_id_input",
                                placeholder="Leave blank if unknown")
    if analysis_id.strip():
        with st.spinner("Fetching analysis…"):
            as_status, as_body = api_get(f"/api/v1/analyses/{analysis_id.strip()}")
        if as_status == 200 and as_body:
            _render_analysis(as_body)
        elif as_status == 404:
            st.warning("Analysis not found.")
        else:
            st.error(f"Error (HTTP {as_status})")


def _render_analysis(a: dict):
    cols = st.columns(3)
    cols[0].metric("Failure Type",  a.get("failure_type", "?"))
    cols[1].metric("Confidence",    f"{a.get('confidence', 0):.0f}%")
    cols[2].markdown(f"**Root Cause:** {a.get('root_cause','?')}")
    st.info(f"**Recommendation:** {a.get('recommendation','?')}")


def _show_actions():
    st.caption(
        "Remediation actions are created by the remediation workflow. "
        "Enter a known Action ID to execute it via the backend."
    )
    col_id, col_btn = st.columns([3, 1])
    action_id = col_id.text_input("Action ID (UUID)", key="action_id_input",
                                  placeholder="Leave blank if unknown")
    if action_id.strip():
        st.info(
            "ℹ️ Backend endpoint `POST /api/v1/actions/{action_id}/execute` executes this action."
        )

        if col_btn.button("Execute Action", key="exec_action_btn"):
            with st.spinner("Executing via POST /api/v1/actions/{id}/execute…"):
                ex_status, ex_body = api_post(f"/api/v1/actions/{action_id.strip()}/execute")
            if ex_status == 200:
                st.success("Action executed successfully.")
                st.json(ex_body)
            else:
                detail = ex_body.get("detail", "Error") if ex_body else "Error"
                st.error(f"Execution failed (HTTP {ex_status}): {detail}")


def _show_validations():
    st.caption(
        "Post-fix validations record whether the CI pipeline recovered. "
        "These are written by the worker after execution."
    )

    with st.expander("Create Validation Record (manual override)", expanded=False):
        inc_id_v = st.text_input("Incident ID (for validation)", key="val_inc_id")
        col_a, col_b = st.columns(2)
        build_ok  = col_a.checkbox("Build passed")
        tests_ok  = col_b.checkbox("Tests passed")
        col_c, col_d = st.columns(2)
        sec_ok    = col_c.checkbox("Security scan passed")
        deploy_ok = col_d.checkbox("Deployment passed")
        if st.button("Submit Validation", key="val_submit_btn"):
            if not inc_id_v.strip():
                st.warning("Enter an incident ID.")
            else:
                vp = {
                    "incident_id":        inc_id_v.strip(),
                    "build_passed":       build_ok,
                    "tests_passed":       tests_ok,
                    "security_passed":    sec_ok,
                    "deployment_passed":  deploy_ok,
                }
                vs, vb = api_post("/api/v1/validations/", data=vp)
                if vs == 201:
                    st.success("Validation recorded ✓")
                    st.json(vb)
                else:
                    st.error(f"Failed (HTTP {vs}): {vb}")


# ─────────────────────────────────────────────
# Router
# ─────────────────────────────────────────────
def main():
    render_sidebar()

    page = st.session_state.page
    if page == "dashboard":
        page_dashboard()
    elif page == "submit":
        page_submit()
    elif page == "list":
        page_list()
    elif page == "track":
        page_track()
    else:
        page_dashboard()


if __name__ == "__main__":
    main()
