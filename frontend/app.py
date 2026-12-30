"""
AutoFixOps — Production Web Console
3 focused pages:
  1. Live Demo        — Automated webhook monitoring, analytics & live 9-step tracker
  2. Run on Your Repo — Multi-tenant self-service with key verification & copyable webhook setup
  3. About            — Project overview, comparison, 9-step pipeline & security guarantees
"""

import os
import httpx
import streamlit as st
from datetime import datetime

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
API_BASE = os.environ.get("BACKEND_API_URL", "http://localhost:8000")
DEMO_REPO = os.environ.get("GITHUB_REPO", "deepakisactive/Test-AutoFixOps")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")
API_TIMEOUT = 20

# ─────────────────────────────────────────────
# Page Setup & Styling
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="AutoFixOps — Autonomous CI/CD Remediation",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
    .block-container { padding-top: 4.2rem; padding-bottom: 2.5rem; max-width: 1240px; }
    .brand-title { font-size: 1.55rem; font-weight: 700; color: inherit; letter-spacing: -0.02em; margin-bottom: 0; }
    .brand-sub { font-size: 0.82rem; color: #94A3B8; margin-bottom: 1rem; }
    .page-header { font-size: 1.85rem; font-weight: 700; color: inherit; letter-spacing: -0.02em; margin-bottom: 0.1rem; }
    .page-sub { font-size: 0.95rem; color: #94A3B8; margin-bottom: 1.25rem; }
    .tracker-title {
        font-size: 1.15rem; font-weight: 700; color: inherit;
        line-height: 1.4; display: flex; flex-wrap: wrap; align-items: center; gap: 0.45rem;
    }
    .tracker-title code {
        font-size: 0.88rem; padding: 2px 6px; border-radius: 5px;
        background: rgba(148, 163, 184, 0.16);
    }

    .badge {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.72rem; font-weight: 600; letter-spacing: 0.02em;
    }
    .badge-resolved  { background: #DCFCE7; color: #166534; }
    .badge-escalated { background: #FEE2E2; color: #991B1B; }
    .badge-active    { background: #DBEAFE; color: #1E40AF; }
    .badge-retry     { background: #FEF3C7; color: #92400E; }

    .dur-pill {
        display: inline-block; padding: 2px 9px; border-radius: 999px;
        font-size: 0.74rem; font-weight: 600;
        background: rgba(148, 163, 184, 0.18); color: inherit;
    }
    .step-done   { color: #16A34A; font-weight: 600; font-size: 0.85rem; }
    .step-active { color: #2563EB; font-weight: 600; font-size: 0.85rem; }
    .step-fail   { color: #DC2626; font-weight: 600; font-size: 0.85rem; }
    .step-wait   { color: #94A3B8; font-size: 0.85rem; }
    .eta-pill    { background: rgba(148, 163, 184, 0.18); color: inherit; padding: 2px 8px; border-radius: 999px; font-size: 0.73rem; font-weight: 500; }
    .kpi-card    { padding: 0.25rem 0; }
</style>
""", unsafe_allow_html=True)


# ─────────────────────────────────────────────
# Session State
# ─────────────────────────────────────────────
def _init_session():
    defaults = {
        "page": "demo",
        "demo_tracked_id": None,
        "public_tracked_id": None,
        "last_connected_repo": None,
        "sync_notice": None,
        "confirm_disconnect_id": None,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


_init_session()


# ─────────────────────────────────────────────
# Helpers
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


def _get_webhook_url() -> str:
    """Resolve live webhook URL dynamically from request Host header or env."""
    if PUBLIC_BASE_URL:
        return f"{PUBLIC_BASE_URL.rstrip('/')}/api/v1/webhooks/github"
    try:
        host = st.context.headers.get("host", "")
        if host:
            if host.endswith(":8501"):
                host = host.replace(":8501", ":8000")
            proto = st.context.headers.get("x-forwarded-proto", "http")
            return f"{proto}://{host}/api/v1/webhooks/github"
    except Exception:
        pass
    return "http://52.91.177.18/api/v1/webhooks/github"


# ─────────────────────────────────────────────
# Pipeline Metadata & Rich Live Tracker
# ─────────────────────────────────────────────
PIPELINE_STEPS = [
    ("📥", "Webhook Ingestion",   "CI failure event received & logged",        "~1s"),
    ("🔍", "Evidence Collection", "GitHub Actions logs extracted",             "~3s"),
    ("🏷️", "Classification",      "Failure category identified",               "~3s"),
    ("🔬", "Root-Cause Analysis", "Primary cause diagnosed by Gemini AI",      "~6s"),
    ("📋", "Remediation Plan",    "Minimal fix actions synthesized",           "~6s"),
    ("🛡️", "Safety Validation",   "AST syntax & policy guardrails verified",   "~4s"),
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


def _format_duration(seconds: int | None) -> str:
    if seconds is None or seconds <= 0:
        return "—"
    if seconds < 60:
        return f"{seconds}s"
    mins, rem = divmod(seconds, 60)
    if mins < 60:
        return f"{mins}m {rem}s"
    hrs, mins = divmod(mins, 60)
    return f"{hrs}h {mins}m"


def _infer_escalated_stage(analyses: list, actions: list, validations: list) -> int:
    """Infer the exact pipeline step where an escalated incident stopped."""
    if validations:
        return 8
    if actions:
        return 7
    if analyses:
        return 6
    return 2


def _guess_code_lang(file_path: str) -> str:
    low = (file_path or "").lower()
    if low.endswith(".py"):
        return "python"
    if low.endswith((".yml", ".yaml")):
        return "yaml"
    if low.endswith(".json"):
        return "json"
    if low.endswith(".toml"):
        return "toml"
    if low.endswith((".sh", ".bash")):
        return "bash"
    return "text"


def _render_tracker_body(incident_id: str, session_key: str) -> bool:
    """Render full incident tracker card. Returns True if incident is still active."""
    code, details = api_get(f"/api/v1/incidents/{incident_id}/details")
    if code != 200 or not isinstance(details, dict):
        st.warning("Could not load details for this incident.")
        return False

    inc = details["incident"]
    analyses = details.get("analyses", [])
    actions = details.get("actions", [])
    validations = details.get("validations", [])
    fix_branch = details.get("fix_branch", "")
    pr_url = details.get("pr_url")
    duration_sec = details.get("duration_seconds")
    evidence_logs = details.get("evidence_logs", "")

    repo_name = inc.get("repository", "")
    run_id = inc.get("pipeline_id", "")
    current_status = inc.get("status", "OPEN")
    retry_count = inc.get("retry_count", 0)
    is_active = current_status not in ("RESOLVED", "ESCALATED")
    is_escalated = current_status == "ESCALATED"
    is_resolved = current_status == "RESOLVED"

    failed_stage = _infer_escalated_stage(analyses, actions, validations) if is_escalated else 0
    steps_done = STATUS_STEP_MAP.get(current_status, 1)

    dur_label = ""
    if duration_sec is not None:
        prefix = "Elapsed: " if is_active else ""
        dur_label = f'<span class="dur-pill">⏱️ {prefix}{_format_duration(duration_sec)}</span>'

    with st.container(border=True):
        h1, h2 = st.columns([5.5, 1], vertical_alignment="center")
        h1.markdown(
            f'<div class="tracker-title"><span>Live Tracker ·</span>'
            f'<code>{repo_name}</code><span>· Run</span>'
            f'<code>{run_id}</code>{_status_badge(current_status)}{dur_label}</div>',
            unsafe_allow_html=True,
        )
        if h2.button("Close", key=f"{session_key}_close_{incident_id}", use_container_width=True):
            st.session_state[session_key] = None
            st.rerun()

        # Quick GitHub links
        links = []
        if repo_name and run_id and str(run_id).isdigit():
            links.append(f"[Failed Run #{run_id}](https://github.com/{repo_name}/actions/runs/{run_id})")
        if repo_name and fix_branch:
            links.append(f"[Fix Branch `{fix_branch}`](https://github.com/{repo_name}/tree/{fix_branch})")
        if pr_url:
            links.append(f"**[🔗 Open Pull Request]({pr_url})**")
        elif repo_name:
            links.append(f"[Pull Requests](https://github.com/{repo_name}/pulls)")
        if retry_count:
            links.append(f"Retries: `{retry_count}`")
        if links:
            st.caption(" · ".join(links))

        if is_escalated:
            st.error(
                f"⚠️ Escalated at Stage {failed_stage} ({PIPELINE_STEPS[failed_stage - 1][1]}) — "
                "automated remediation could not safely resolve or pass CI."
            )
        elif is_resolved:
            dur_note = f" in {_format_duration(duration_sec)}" if duration_sec else ""
            st.success(f"✅ Resolved{dur_note} — patch verified by GitHub Actions CI and Pull Request opened.")
        else:
            st.info("🟢 Running autonomously — live-updating this panel every 3 seconds...")

        if is_escalated:
            overall_pct = failed_stage / len(PIPELINE_STEPS)
            overall_text = f"Escalated at Stage {failed_stage} of {len(PIPELINE_STEPS)}"
        else:
            overall_pct = steps_done / len(PIPELINE_STEPS)
            overall_text = f"Stage {steps_done} of {len(PIPELINE_STEPS)} ({int(overall_pct * 100)}%)"
        st.progress(overall_pct, text=overall_text)

        tab_steps, tab_diag, tab_logs = st.tabs(
            ["⏱️ 9-Step Pipeline", "🔬 AI Diagnosis & Patch", "📄 Raw CI Logs"]
        )

        with tab_steps:
            for idx, (icon, name, desc, est_time) in enumerate(PIPELINE_STEPS):
                step_num = idx + 1
                if is_escalated:
                    if step_num < failed_stage:
                        state_label, state_cls, bar_val = "✅ Complete", "step-done", 1.0
                    elif step_num == failed_stage:
                        state_label, state_cls, bar_val = "❌ Failed", "step-fail", 1.0
                    else:
                        state_label, state_cls, bar_val = "⏸ Skipped", "step-wait", 0.0
                elif step_num < steps_done or (step_num == steps_done and is_resolved):
                    state_label, state_cls, bar_val = "✅ Complete", "step-done", 1.0
                elif step_num == steps_done:
                    state_label, state_cls, bar_val = f"⏳ Running ({est_time})", "step-active", 0.55
                else:
                    state_label, state_cls, bar_val = f"⏸ Pending ({est_time})", "step-wait", 0.0

                c1, c2, c3, c4 = st.columns([0.4, 5.4, 2.5, 1.7], vertical_alignment="center")
                c1.markdown(f"**{icon}**")
                c2.markdown(
                    f"**{step_num}. {name}** <span class='eta-pill'>{est_time}</span> — {desc}",
                    unsafe_allow_html=True,
                )
                c3.progress(bar_val)
                c4.markdown(f'<span class="{state_cls}">{state_label}</span>', unsafe_allow_html=True)

        with tab_diag:
            if analyses:
                latest_a = analyses[-1]
                st.markdown("**Root-Cause Diagnosis (Gemini AI)**")
                a1, a2 = st.columns([1.5, 1])
                a1.markdown(f"- **Category:** `{latest_a['failure_type']}`")
                a2.markdown(f"- **Confidence:** `{latest_a['confidence']:.0f}%`")
                st.markdown(f"- **Root Cause:** {latest_a['root_cause']}")
                st.markdown(f"- **Recommended Fix:** {latest_a['recommendation']}")
            else:
                st.caption("AI root-cause diagnosis will appear here once completed.")

            st.divider()
            st.markdown("**Remediation Actions Executed**")
            if actions:
                for act in actions:
                    payload = {k: v for k, v in (act.get("payload") or {}).items() if k != "github_token"}
                    header_parts = [
                        f"`{act['action_type']}`",
                        f"Status: `{act['status']}`",
                        f"Branch: `{fix_branch}`",
                    ]
                    if payload.get("pr_url"):
                        header_parts.append(f"[Open PR]({payload['pr_url']})")
                    st.markdown(" · ".join(header_parts))

                    if act["action_type"] == "UPDATE_FILE" and payload.get("content"):
                        fp = payload.get("file_path") or payload.get("path") or "updated_file"
                        msg = payload.get("commit_message") or payload.get("message") or ""
                        caption_txt = f"File: `{fp}`" + (f" — *{msg}*" if msg else "")
                        st.caption(caption_txt)
                        st.code(str(payload["content"]), language=_guess_code_lang(fp))
                    elif payload:
                        display_payload = {k: v for k, v in payload.items() if k != "pr_url"}
                        if display_payload:
                            st.json(display_payload)
            else:
                st.caption("No repository actions executed yet.")

            st.divider()
            st.markdown("**Post-Fix CI Verification**")
            if validations:
                v = validations[-1]
                vc1, vc2, vc3, vc4 = st.columns(4)
                vc1.metric("Build", "✅ Passed" if v["build_passed"] else "❌ Failed")
                vc2.metric("Tests", "✅ Passed" if v["tests_passed"] else "❌ Failed")
                vc3.metric("Security", "✅ Passed" if v["security_passed"] else "❌ Failed")
                vc4.metric("CI Ready", "✅ Passed" if v["deployment_passed"] else "❌ Failed")
            else:
                st.caption("CI verification results will appear after branch execution.")

        with tab_logs:
            if evidence_logs:
                st.caption("Captured failure evidence & GitHub Actions log tail used by Gemini AI:")
                st.code(evidence_logs, language="log")
            else:
                st.caption("No raw CI logs persisted for this incident yet.")

        # Actions bar: Retry allowed on active & escalated; Escalate on active
        if is_active or is_escalated:
            b1, b2, _ = st.columns([1.3, 1.3, 4.8])
            if b1.button("🔁 Retry", key=f"{session_key}_retry_{incident_id}", use_container_width=True):
                api_post(f"/api/v1/incidents/{incident_id}/retry")
                st.session_state.sync_notice = "Retry queued — autonomous remediation restarted."
                st.rerun()
            if is_active and b2.button("⬆️ Escalate", key=f"{session_key}_esc_{incident_id}", use_container_width=True):
                api_post(f"/api/v1/incidents/{incident_id}/escalate")
                st.rerun()

    return is_active


if hasattr(st, "fragment"):
    @st.fragment(run_every=3)
    def _live_tracker_fragment(incident_id: str, session_key: str):
        still_active = _render_tracker_body(incident_id, session_key)
        if not still_active:
            st.rerun()


def render_live_tracker(incident_id: str, session_key: str):
    """Use flicker-free @st.fragment polling when an incident is active."""
    code, quick = api_get(f"/api/v1/incidents/{incident_id}")
    status = quick.get("status", "OPEN") if (code == 200 and isinstance(quick, dict)) else "OPEN"
    is_active = status not in ("RESOLVED", "ESCALATED")
    if is_active and hasattr(st, "fragment"):
        _live_tracker_fragment(incident_id, session_key)
    else:
        _render_tracker_body(incident_id, session_key)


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
            st.caption(f"🤖 Model: `{api_body.get('llm_model', GEMINI_MODEL)}`")
            st.caption("🔗 Webhooks: `Ready`")
        else:
            st.error("API · Offline")


# ─────────────────────────────────────────────
# Page 1: Live Demo (Host Webhook Repo — Zero Input Required)
# ─────────────────────────────────────────────
def page_demo():
    if st.session_state.sync_notice:
        st.toast(st.session_state.sync_notice, icon="ℹ️")
        st.session_state.sync_notice = None

    st.markdown('<div class="page-header">Live Demo · Automated Webhook Pipeline</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="page-sub">Automatic GitHub webhook monitoring for '
        f'<a href="https://github.com/{DEMO_REPO}" target="_blank"><code>{DEMO_REPO}</code></a> '
        f'— zero manual input required.</div>',
        unsafe_allow_html=True,
    )

    status, body = api_get("/api/v1/incidents/", params={"limit": 100})
    all_incidents = body if (status == 200 and isinstance(body, list)) else []
    incidents = [i for i in all_incidents if i.get("repository") == DEMO_REPO]
    incidents.sort(key=lambda x: x.get("created_at") or "", reverse=True)

    # Fetch analytics summary (gracefully degrades if talking to older backend)
    an_code, an_body = api_get("/api/v1/incidents/analytics/summary", params={"repository": DEMO_REPO})
    analytics = an_body if (an_code == 200 and isinstance(an_body, dict)) else None

    total = len(incidents)
    resolved = sum(1 for i in incidents if i.get("status") == "RESOLVED")
    escalated = sum(1 for i in incidents if i.get("status") == "ESCALATED")
    active = total - resolved - escalated
    rate = f"{int((resolved / total) * 100)}%" if total > 0 else "—"
    avg_mttr = _format_duration(analytics.get("avg_resolution_seconds")) if analytics else "—"

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Incidents", total)
    c2.metric("Active", active)
    c3.metric("Resolved", resolved)
    c4.metric("Escalated", escalated)
    c5.metric("Resolution Rate", rate)
    c6.metric("Avg MTTR", avg_mttr)

    # Controls bar
    fcol, scol, lcol = st.columns([2, 2, 2], vertical_alignment="bottom")
    status_filter = fcol.selectbox("Filter Status", ["All", "Active", "RESOLVED", "ESCALATED"], key="demo_filter")
    if scol.button("🔄 Sync Latest Failure", type="primary", use_container_width=True):
        with st.spinner("Checking GitHub Actions…"):
            s_code, s_body = api_post(f"/api/v1/webhooks/github/sync?repository={DEMO_REPO}&branch=main")
        if s_code == 202 and isinstance(s_body, dict) and s_body.get("incident_id"):
            st.session_state.demo_tracked_id = s_body["incident_id"]
            st.session_state.sync_notice = s_body.get("message")
            st.rerun()
        else:
            st.info((s_body or {}).get("message", f"Sync response: {s_code}"))
    lcol.link_button("📂 View Repo & PRs on GitHub", f"https://github.com/{DEMO_REPO}/pulls", use_container_width=True)

    # Analytics expander
    if analytics and (analytics.get("failure_categories") or analytics.get("recent_runs")):
        with st.expander("📊 Pipeline Analytics", expanded=True):
            ac1, ac2 = st.columns(2)
            with ac1:
                st.caption("**Failure Categories**")
                cats = analytics.get("failure_categories") or {}
                if cats:
                    short_cats = {k.replace("_FAILURE", "").title(): v for k, v in cats.items()}
                    st.bar_chart(short_cats, height=190)
                else:
                    st.caption("Category data will appear after AI diagnoses run.")
            with ac2:
                st.caption("**Run Duration (seconds, recent runs)**")
                runs = analytics.get("recent_runs") or []
                if runs:
                    chart_data = {
                        f"#{str(r.get('pipeline_id', '?'))[-5:]}": r.get("duration_seconds", 0)
                        for r in runs[:8]
                    }
                    st.bar_chart(chart_data, height=190)
                else:
                    st.caption("Duration chart will appear after incidents complete.")

    # Auto-open an active incident if none explicitly selected
    if not st.session_state.demo_tracked_id:
        active_list = [i for i in incidents if i.get("status") not in ("RESOLVED", "ESCALATED")]
        if active_list:
            st.session_state.demo_tracked_id = active_list[0]["id"]

    if st.session_state.demo_tracked_id:
        st.divider()
        render_live_tracker(st.session_state.demo_tracked_id, session_key="demo_tracked_id")

    st.divider()
    st.subheader("Webhook Incident History")
    filtered = incidents
    if status_filter == "Active":
        filtered = [i for i in filtered if i.get("status") not in ("RESOLVED", "ESCALATED")]
    elif status_filter != "All":
        filtered = [i for i in filtered if i.get("status") == status_filter]

    if not filtered:
        st.info("No matching incidents yet. Trigger a CI failure on the demo repo or click **Sync Latest Failure**.")
        return

    for inc in filtered[:12]:
        with st.container(border=True):
            r1, r2, r3, r4 = st.columns([3, 2, 2.5, 1.5], vertical_alignment="center")
            r1.markdown(f"**Run `{inc.get('pipeline_id', '—')}`** · `{inc.get('branch', 'main')}`")
            r2.markdown(_status_badge(inc.get("status", "")), unsafe_allow_html=True)
            r3.caption(_fmt_dt(inc.get("created_at", "")))
            if r4.button("Inspect →", key=f"demo_trk_{inc['id']}", use_container_width=True):
                st.session_state.demo_tracked_id = inc["id"]
                st.rerun()


# ─────────────────────────────────────────────
# Page 2: Run on Your Repo (Public Users — Own Keys Required)
# ─────────────────────────────────────────────
def page_public():
    if st.session_state.sync_notice:
        st.toast(st.session_state.sync_notice, icon="ℹ️")
        st.session_state.sync_notice = None

    webhook_url = _get_webhook_url()
    st.markdown('<div class="page-header">Run AutoFixOps on Your Repository</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Bring your own GitHub Token and Google Gemini API Key — credentials are verified live and encrypted at rest.</div>',
        unsafe_allow_html=True,
    )

    with st.expander("🔑 Required GitHub Token Permissions (Fine-Grained PAT)", expanded=False):
        st.markdown(
            """
            Create a **Fine-Grained Personal Access Token** on GitHub scoped **only to your target repository** with:
            - **Actions:** `Read-only` *(fetch failed workflow runs & CI logs)*
            - **Contents:** `Read and write` *(create `autofixops/fix-*` branches & commit validated patches)*
            - **Pull requests:** `Read and write` *(open remediation PRs after CI passes)*
            - **Metadata:** `Read-only` *(required by GitHub)*

            Your token and Gemini API key are **encrypted with Fernet at rest** and never shared across repositories.
            """
        )

    with st.container(border=True):
        st.subheader("1. Connect Your Repository & API Keys")
        with st.form("public_repo_form"):
            c1, c2 = st.columns([3, 1.5])
            repo_input = c1.text_input("GitHub Repository *", placeholder="username/my-python-app")
            branch_input = c2.text_input("Default Branch *", value="main")

            c3, c4 = st.columns(2)
            gh_token = c3.text_input(
                "Your GitHub Personal Access Token *",
                type="password",
                placeholder="github_pat_... or ghp_...",
            )
            gemini_key = c4.text_input(
                "Your Google Gemini API Key *",
                type="password",
                placeholder="AIza... (required for your repository)",
            )
            wh_secret = st.text_input(
                "Webhook Secret (Optional — auto-generated if left blank)",
                type="password",
                placeholder="Auto-generated secure secret",
            )
            fb1, fb2, _ = st.columns([1.8, 1.8, 3])
            verify_clicked = fb1.form_submit_button("🔍 Test Keys & Permissions", use_container_width=True)
            submitted = fb2.form_submit_button("🔗 Connect Repository", type="primary", use_container_width=True)

        if verify_clicked or submitted:
            if not repo_input.strip() or not gh_token.strip() or not gemini_key.strip():
                st.error("Repository (`owner/repo`), GitHub Token, and Your Gemini API Key are all required.")
            else:
                payload = {
                    "repository": repo_input.strip(),
                    "default_branch": branch_input.strip() or "main",
                    "github_token": gh_token.strip(),
                    "gemini_api_key": gemini_key.strip(),
                    "webhook_secret": wh_secret.strip() or None,
                    "verify_credentials": True,
                }
                if verify_clicked:
                    with st.spinner("Testing GitHub permissions & Gemini API key…"):
                        v_code, v_body = api_post("/api/v1/repos/verify", data=payload)
                    if v_code == 200 and isinstance(v_body, dict):
                        st.success(
                            f"✅ Credentials verified! Push access confirmed on `{v_body.get('repository')}` "
                            f"(`{v_body.get('branch')}`) and Gemini API key is valid."
                        )
                    else:
                        st.error(f"Verification failed (HTTP {v_code}): {(v_body or {}).get('detail', '')}")
                else:
                    with st.spinner("Verifying credentials & connecting repository…"):
                        res_code, res_body = api_post("/api/v1/repos/", data=payload)
                    if res_code == 201 and isinstance(res_body, dict):
                        st.session_state.last_connected_repo = res_body
                        st.success(f"✅ Connected `{res_body['repository']}` with encrypted credentials!")
                    else:
                        st.error(f"Could not connect repository (HTTP {res_code}): {(res_body or {}).get('detail', '')}")

        if st.session_state.last_connected_repo:
            info = st.session_state.last_connected_repo
            st.markdown(
                f"**2. Add this Webhook in `{info['repository']}` → Settings → Webhooks → Add webhook:**"
            )
            wc1, wc2 = st.columns(2)
            with wc1:
                st.caption("Payload URL (click to copy):")
                st.code(webhook_url, language=None)
            with wc2:
                st.caption("Webhook Secret (click to copy):")
                st.code(info.get("webhook_secret", ""), language=None)
            st.caption("Content type: `application/json` · Events: **Let me select individual events** → **Workflow runs**")

    st.divider()
    st.subheader("2. Connected Repositories & Live Incidents")
    r_code, repos = api_get("/api/v1/repos/")
    public_repos = [r for r in (repos or []) if r.get("repository") != DEMO_REPO] if r_code == 200 else []

    if not public_repos:
        st.caption("No external repositories connected yet. Register one above to get your webhook secret.")
        return

    for rc in public_repos:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3.3, 2.5, 2, 1.8], vertical_alignment="center")
            c1.markdown(f"**[{rc['repository']}](https://github.com/{rc['repository']})** (`{rc['default_branch']}`)")
            c2.caption("GitHub: ✓ · Gemini: ✓ · Encrypted: ✓")
            if c3.button("🔄 Sync Latest Failure", key=f"pub_sync_{rc['id']}", use_container_width=True):
                with st.spinner(f"Syncing {rc['repository']}…"):
                    s_code, s_body = api_post(
                        f"/api/v1/webhooks/github/sync?repository={rc['repository']}&branch={rc['default_branch']}"
                    )
                if s_code == 202 and isinstance(s_body, dict) and s_body.get("incident_id"):
                    st.session_state.public_tracked_id = s_body["incident_id"]
                    st.session_state.sync_notice = s_body.get("message")
                    st.rerun()
                else:
                    st.info((s_body or {}).get("message", f"Sync returned HTTP {s_code}"))

            if st.session_state.confirm_disconnect_id == rc["id"]:
                if c4.button("⚠️ Confirm Remove", key=f"pub_conf_{rc['id']}", type="primary", use_container_width=True):
                    d_code, _ = api_delete(f"/api/v1/repos/{rc['id']}")
                    st.session_state.confirm_disconnect_id = None
                    if d_code == 204:
                        st.rerun()
            else:
                if c4.button("Disconnect", key=f"pub_del_{rc['id']}", use_container_width=True):
                    st.session_state.confirm_disconnect_id = rc["id"]
                    st.rerun()

    repo_names = [r["repository"] for r in public_repos]
    selected_repo = st.selectbox("Filter Incidents by Repository", repo_names, key="pub_repo_filter")

    inc_code, all_incs = api_get("/api/v1/incidents/", params={"limit": 100})
    scoped_incs = [i for i in (all_incs or []) if i.get("repository") == selected_repo] if inc_code == 200 else []
    scoped_incs.sort(key=lambda x: x.get("created_at") or "", reverse=True)

    if st.session_state.public_tracked_id:
        st.write("")
        render_live_tracker(st.session_state.public_tracked_id, session_key="public_tracked_id")

    if scoped_incs:
        st.markdown(f"**Recent Incidents for `{selected_repo}`**")
        for inc in scoped_incs[:8]:
            with st.container(border=True):
                r1, r2, r3, r4 = st.columns([3, 2, 2.5, 1.5], vertical_alignment="center")
                r1.markdown(f"**Run `{inc.get('pipeline_id', '—')}`** · `{inc.get('branch', 'main')}`")
                r2.markdown(_status_badge(inc.get("status", "")), unsafe_allow_html=True)
                r3.caption(_fmt_dt(inc.get("created_at", "")))
                if r4.button("Inspect →", key=f"pub_trk_{inc['id']}", use_container_width=True):
                    st.session_state.public_tracked_id = inc["id"]
                    st.rerun()
    else:
        st.caption(f"No incidents recorded yet for `{selected_repo}`. Trigger a CI failure or click **Sync Latest Failure**.")


# ─────────────────────────────────────────────
# Page 3: About & Architecture
# ─────────────────────────────────────────────
def page_about():
    st.markdown('<div class="page-header">About AutoFixOps</div>', unsafe_allow_html=True)
    st.markdown(
        '<div class="page-sub">Autonomous AI-driven diagnosis, branch-isolated remediation, and live GitHub Actions verification.</div>',
        unsafe_allow_html=True,
    )

    p1, p2 = st.columns(2)
    with p1:
        with st.container(border=True, height=275):
            st.markdown("#### ⏱️ Traditional Manual Triage")
            st.markdown(
                """
                - Engineer stops active work to read long CI logs
                - Manually reproduces missing imports or dependencies
                - Pushes speculative fixes and waits 15–45 minutes per failure
                - High alert fatigue on recurring environment breakages
                """
            )
    with p2:
        with st.container(border=True, height=275):
            st.markdown("#### 🛡️ AutoFixOps Autonomous Loop")
            st.markdown(
                """
                - Signed GitHub Webhook triggers remediation in <1 second
                - Gemini AI classifies, diagnoses root cause, and plans minimal patch
                - AST syntax checks & test-file guards block broken or unsafe edits
                - Opens a Pull Request **only after real GitHub Actions CI passes**
                """
            )

    st.divider()
    st.subheader("How the Sections Work")
    s1, s2 = st.columns(2)
    with s1:
        with st.container(border=True, height=195):
            st.markdown("#### 🚀 Live Demo")
            st.markdown(
                f"Continuously monitors `{DEMO_REPO}` via GitHub Webhooks with zero manual setup. "
                "Displays live MTTR analytics, AI diagnosis, syntax-highlighted patches, raw CI logs, and CI verification."
            )
    with s2:
        with st.container(border=True, height=195):
            st.markdown("#### 🔧 Run on Your Repo")
            st.markdown(
                "Multi-tenant onboarding for any developer or team. Live-verifies your **GitHub Token** and "
                "**Gemini API Key**, encrypts them at rest with Fernet, and keeps your repository completely isolated."
            )

    st.divider()
    st.subheader("9-Step Autonomous Remediation Pipeline (~60–90s)")
    cols = st.columns(3)
    for idx, (icon, name, desc, eta) in enumerate(PIPELINE_STEPS):
        with cols[idx % 3]:
            with st.container(border=True, height=118):
                st.markdown(f"**{idx + 1}. {icon} {name}** · `{eta}`")
                st.caption(desc)

    st.divider()
    g1, g2 = st.columns(2)
    with g1:
        with st.container(border=True, height=255):
            st.markdown("#### 🔐 Safety & Security Guarantees")
            st.markdown(
                """
                - **Branch Isolation:** Runs strictly on `autofixops/fix-<id>` — never pushes to `main`.
                - **AST & Policy Guards:** Parses Python via `ast.parse` and hard-blocks edits under `tests/` or `..` traversal.
                - **Encrypted Secrets:** Per-repo tokens & API keys stored encrypted at rest with Fernet.
                - **Loop Prevention:** Ignores webhook events originating from `autofixops/*` branches.
                """
            )
    with g2:
        with st.container(border=True, height=255):
            st.markdown("#### ⚙️ Architecture Stack")
            st.markdown(
                """
                - **API & Webhooks:** FastAPI + Uvicorn (HMAC-SHA256 verification)
                - **AI Inference:** Google Gemini (`gemini-3.5-flash-lite`) via LangChain
                - **Orchestration:** LangGraph stateful workflow + Celery & Redis
                - **Persistence & UI:** PostgreSQL + Streamlit (`@st.fragment` live updates)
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
