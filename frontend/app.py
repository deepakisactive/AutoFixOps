"""
AutoFixOps — Production Web Console
Autonomous CI/CD Pipeline Remediation Platform.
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
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
DEFAULT_REPO = os.environ.get("GITHUB_REPO", "")
API_TIMEOUT = 20

# ─────────────────────────────────────────────
# Page Setup & Production Styling
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AutoFixOps — Autonomous CI/CD Remediation",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; max-width: 1280px; }
    .brand-title { font-size: 1.55rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em; margin-bottom: 0; }
    .brand-sub { font-size: 0.82rem; color: #64748B; margin-bottom: 1rem; }
    .page-header { font-size: 1.85rem; font-weight: 700; color: #0F172A; letter-spacing: -0.02em; margin-bottom: 0.15rem; }
    .page-sub { font-size: 0.95rem; color: #64748B; margin-bottom: 1.5rem; }

    .badge {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.74rem; font-weight: 600; letter-spacing: 0.02em;
    }
    .badge-resolved  { background: #DCFCE7; color: #166534; }
    .badge-escalated { background: #FEE2E2; color: #991B1B; }
    .badge-active    { background: #DBEAFE; color: #1E40AF; }
    .badge-retry     { background: #FEF3C7; color: #92400E; }

    .sev-critical { background: #FEE2E2; color: #991B1B; }
    .sev-high     { background: #FFEDD5; color: #9A3412; }
    .sev-medium   { background: #FEF9C3; color: #854D0E; }
    .sev-low      { background: #DCFCE7; color: #166534; }

    .step-done   { color: #16A34A; font-weight: 600; font-size: 0.88rem; }
    .step-active { color: #2563EB; font-weight: 600; font-size: 0.88rem; }
    .step-fail   { color: #DC2626; font-weight: 600; font-size: 0.88rem; }
    .step-wait   { color: #94A3B8; font-size: 0.88rem; }
    .eta-pill    { background: #F1F5F9; color: #475569; padding: 2px 8px; border-radius: 999px; font-size: 0.74rem; font-weight: 500; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Session State
# ─────────────────────────────────────────────
def _init_session():
    defaults = {
        "current_incident_id": None,
        "page": "overview",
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


# ─────────────────────────────────────────────
# Pipeline Metadata & Formatting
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


def _sev_badge(sev: str) -> str:
    s = (sev or "medium").lower()
    cls = f"sev-{s}" if s in ("critical", "high", "medium", "low") else "sev-medium"
    return f'<span class="badge {cls}">{s.upper()}</span>'


def _fmt_dt(dt_str: str) -> str:
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%b %d, %Y · %H:%M UTC")
    except Exception:
        return dt_str or "—"


# ─────────────────────────────────────────────
# Sidebar Navigation & System Health
# ─────────────────────────────────────────────
def render_sidebar():
    with st.sidebar:
        st.markdown('<div class="brand-title">🛡️ AutoFixOps</div>', unsafe_allow_html=True)
        st.markdown('<div class="brand-sub">Autonomous CI/CD Remediation</div>', unsafe_allow_html=True)

        pages = {
            "📊 Overview":      "overview",
            "📋 Incidents":     "incidents",
            "🔎 Live Tracker":  "tracker",
            "🔗 Webhook Setup": "webhooks",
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
            model = api_body.get("llm_model", GEMINI_MODEL)
            llm_ok = api_body.get("llm_configured", False)
            wh_sec = api_body.get("webhook_secret_configured", False)
            st.success("API · Online")
            if llm_ok:
                st.caption(f"🤖 AI: `{model}`")
            else:
                st.warning("AI Key not configured")
            st.caption(f"🔐 Webhook HMAC: `{'Active' if wh_sec else 'Open'}`")
        else:
            st.error(f"API · Offline ({api_status})")


# ─────────────────────────────────────────────
# Page 1: Overview
# ─────────────────────────────────────────────
def page_overview():
    st.markdown('<div class="page-header">Overview</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Real-time autonomous incident detection, diagnosis, and validated remediation.</div>',
        unsafe_allow_html=True,
    )

    status, body = api_get("/api/v1/incidents/", params={"limit": 100})
    incidents = body if (status == 200 and isinstance(body, list)) else []

    total = len(incidents)
    resolved = sum(1 for i in incidents if i.get("status") == "RESOLVED")
    escalated = sum(1 for i in incidents if i.get("status") == "ESCALATED")
    active = total - resolved - escalated
    rate = f"{int((resolved / total) * 100)}%" if total > 0 else "—"

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Total Incidents", total)
    c2.metric("Active", active)
    c3.metric("Resolved", resolved)
    c4.metric("Escalated", escalated)
    c5.metric("Resolution Rate", rate)

    st.divider()

    st.subheader("Autonomous Pipeline")
    cols = st.columns(len(PIPELINE_STEPS))
    for idx, (icon, name, desc, _) in enumerate(PIPELINE_STEPS):
        with cols[idx]:
            st.markdown(f"**{icon} {name}**")
            st.caption(desc)

    st.divider()

    st.subheader("Recent Incidents")
    if not incidents:
        st.info(
            "No incidents recorded yet. Connect a repository in **Webhook Setup** to start receiving CI failure events automatically."
        )
        return

    for inc in incidents[-6:][::-1]:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([4, 2, 2, 1.5])
            c1.markdown(f"**{inc.get('repository', '—')}** · `{inc.get('branch', '—')}`")
            c2.markdown(f"Run `{inc.get('pipeline_id', '—')}`")
            c3.markdown(
                f"{_status_badge(inc.get('status', ''))} {_sev_badge(inc.get('severity', ''))}",
                unsafe_allow_html=True,
            )
            if c4.button("Track →", key=f"ov_track_{inc['id']}", use_container_width=True):
                st.session_state.current_incident_id = inc["id"]
                st.session_state.page = "tracker"
                st.rerun()
            st.caption(f"Created {_fmt_dt(inc.get('created_at', ''))} · ID `{inc['id']}`")


# ─────────────────────────────────────────────
# Page 2: Incidents
# ─────────────────────────────────────────────
def page_incidents():
    st.markdown('<div class="page-header">Incidents</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">All CI/CD failure incidents triggered automatically via GitHub Webhooks or repository sync.</div>',
        unsafe_allow_html=True,
    )

    col1, col2, col3, col4 = st.columns([3, 1.5, 1.5, 1])
    with col1:
        search = st.text_input("Search repository", placeholder="owner/repo")
    with col2:
        sev_filter = st.selectbox("Severity", ["All", "critical", "high", "medium", "low"])
    with col3:
        status_filter = st.selectbox("Status", ["All", "OPEN", "INVESTIGATING", "RESOLVED", "ESCALATED", "RETRY"])
    with col4:
        st.write("")
        st.write("")
        if st.button("🔄 Refresh", use_container_width=True):
            st.rerun()

    status, body = api_get("/api/v1/incidents/", params={"limit": 100, "skip": 0})
    if status != 200:
        st.error(f"Failed to load incidents (HTTP {status})")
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
        st.info("No matching incidents found.")
        return

    for inc in incidents[::-1]:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3.5, 2.5, 2, 2.5])
            c1.markdown(f"**{inc.get('repository', '—')}** / `{inc.get('branch', '—')}`")
            c2.markdown(f"Run `{inc.get('pipeline_id', '—')}`")
            c3.markdown(
                f"{_status_badge(inc.get('status', ''))} {_sev_badge(inc.get('severity', ''))}",
                unsafe_allow_html=True,
            )
            with c4:
                b1, b2, b3 = st.columns(3)
                if b1.button("Track", key=f"list_track_{inc['id']}", use_container_width=True):
                    st.session_state.current_incident_id = inc["id"]
                    st.session_state.page = "tracker"
                    st.rerun()
                if inc.get("status") not in ("RESOLVED", "ESCALATED"):
                    if b2.button("Retry", key=f"list_retry_{inc['id']}", use_container_width=True):
                        rs, _ = api_post(f"/api/v1/incidents/{inc['id']}/retry")
                        if rs == 200:
                            st.rerun()
                    if b3.button("Esc.", key=f"list_esc_{inc['id']}", use_container_width=True):
                        es, _ = api_post(f"/api/v1/incidents/{inc['id']}/escalate")
                        if es == 200:
                            st.rerun()
            st.caption(f"ID `{inc['id']}` · Created {_fmt_dt(inc.get('created_at', ''))}")


# ─────────────────────────────────────────────
# Page 3: Live Tracker
# ─────────────────────────────────────────────
def page_tracker():
    st.markdown('<div class="page-header">Live Tracker</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Real-time execution progress across the 9-step autonomous remediation workflow.</div>',
        unsafe_allow_html=True,
    )

    col1, col2 = st.columns([4, 1])
    with col1:
        incident_id = st.text_input(
            "Incident ID",
            value=st.session_state.current_incident_id or "",
            placeholder="Select an incident from Overview or Incidents, or paste an Incident UUID",
        )
    with col2:
        st.write("")
        st.write("")
        st.button("🔄 Refresh", use_container_width=True)

    if not incident_id.strip():
        st.info("Select an incident from **Overview** or **Incidents** to inspect its live progress.")
        return

    inc_status, inc = api_get(f"/api/v1/incidents/{incident_id.strip()}")
    if inc_status == 404:
        st.error("Incident not found.")
        return
    if inc_status != 200 or not isinstance(inc, dict):
        st.error(f"Could not fetch incident (HTTP {inc_status}).")
        return

    current_status = inc.get("status", "OPEN")
    is_active = current_status not in ("RESOLVED", "ESCALATED")

    if is_active:
        bcol1, bcol2 = st.columns([3, 1])
        bcol1.info("🟢 **Live**: Auto-refreshing every 3 seconds while remediation is running.")
        auto_refresh = bcol2.checkbox("Auto-refresh", value=True)
    else:
        auto_refresh = False

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Repository", inc.get("repository", "—"))
    c2.metric("Branch", inc.get("branch", "—"))
    c3.metric("Workflow Run", inc.get("pipeline_id", "—"))
    c4.metric("Retries", inc.get("retry_count", 0))

    st.markdown(
        f"**Status:** {_status_badge(current_status)} &nbsp; **Severity:** {_sev_badge(inc.get('severity', ''))} &nbsp; **Updated:** {_fmt_dt(inc.get('updated_at', ''))}",
        unsafe_allow_html=True,
    )

    st.divider()

    steps_done = STATUS_STEP_MAP.get(current_status, 1)
    is_escalated = current_status == "ESCALATED"
    is_resolved = current_status == "RESOLVED"

    if is_escalated:
        st.error("⚠️ Incident escalated — automated remediation could not safely resolve this failure.")
    elif is_resolved:
        st.success("✅ Incident resolved — fix verified by GitHub Actions CI and pull request opened.")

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
            state_label, state_cls, bar_val = f"⏳ In Progress ({est_time})", "step-active", 0.55
        else:
            state_label, state_cls, bar_val = f"⏸ Pending ({est_time})", "step-wait", 0.0

        with st.container(border=True):
            ci, cd, cb, cs = st.columns([0.6, 4.4, 3, 2])
            ci.markdown(f"### {icon}")
            with cd:
                st.markdown(f"**{step_num}. {name}** <span class='eta-pill'>{est_time}</span>", unsafe_allow_html=True)
                st.caption(desc)
            cb.write("")
            cb.progress(bar_val)
            cs.write("")
            cs.markdown(f'<span class="{state_cls}">{state_label}</span>', unsafe_allow_html=True)

    st.write("")
    a1, a2, _ = st.columns([1.5, 1.5, 5])
    if is_active:
        if a1.button("🔁 Retry", type="primary", use_container_width=True):
            rs, _ = api_post(f"/api/v1/incidents/{incident_id.strip()}/retry")
            if rs == 200:
                st.rerun()
        if a2.button("⬆️ Escalate", use_container_width=True):
            es, _ = api_post(f"/api/v1/incidents/{incident_id.strip()}/escalate")
            if es == 200:
                st.rerun()

    if auto_refresh:
        time.sleep(3)
        st.rerun()


# ─────────────────────────────────────────────
# Page 4: Webhook Setup
# ─────────────────────────────────────────────
def page_webhooks():
    st.markdown('<div class="page-header">Webhook Setup</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Connect any GitHub repository so failed CI runs trigger autonomous remediation automatically.</div>',
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        st.subheader("1. Configure GitHub Repository Webhook")
        st.markdown(
            """
            In your GitHub repository, go to **Settings → Webhooks → Add webhook**:
            - **Payload URL**: `http://<your-server-host>/api/v1/webhooks/github`
            - **Content type**: `application/json`
            - **Secret**: matches `GITHUB_WEBHOOK_SECRET` on your server
            - **Events**: select **Let me select individual events** → check **Workflow runs**
            """
        )

    with st.container(border=True):
        st.subheader("2. On-Demand Repository Sync")
        st.caption("Sync the latest failed GitHub Actions run from any accessible repository without waiting for a new push.")
        c1, c2, c3 = st.columns([3, 2, 2])
        sync_repo = c1.text_input("Repository", value=DEFAULT_REPO, placeholder="owner/repo")
        sync_branch = c2.text_input("Branch", value="main", placeholder="main")
        c3.write("")
        c3.write("")
        if c3.button("🔄 Sync Latest Failure", type="primary", use_container_width=True):
            if not sync_repo.strip():
                st.error("Enter a repository (e.g. owner/repo).")
            else:
                with st.spinner("Checking GitHub Actions…"):
                    s_status, s_body = api_post(
                        f"/api/v1/webhooks/github/sync?repository={sync_repo.strip()}&branch={sync_branch.strip()}"
                    )
                if s_status == 202 and isinstance(s_body, dict):
                    inc_id = s_body.get("incident_id")
                    if s_body.get("status") == "accepted" and inc_id:
                        st.session_state.current_incident_id = inc_id
                        st.session_state.page = "tracker"
                        st.rerun()
                    else:
                        st.info(s_body.get("message", "No new failed runs found."))
                else:
                    detail = (s_body or {}).get("detail", "Unknown error")
                    st.error(f"Sync failed (HTTP {s_status}): {detail}")


# ─────────────────────────────────────────────
# Router
# ─────────────────────────────────────────────
def main():
    render_sidebar()
    page = st.session_state.page
    if page == "overview":
        page_overview()
    elif page == "incidents":
        page_incidents()
    elif page == "tracker":
        page_tracker()
    elif page == "webhooks":
        page_webhooks()
    else:
        page_overview()


if __name__ == "__main__":
    main()
