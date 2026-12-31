"""
AutoFixOps — Production Web Console
3 focused pages:
  1. Live Demo        — Automated webhook monitoring, Altair MTTR chart, auto-watch & live tracker
  2. Run on Your Repo — Multi-tenant self-service with key verification & copyable webhook setup
  3. About            — Architecture diagram, interactive Guardrail Sandbox & security guarantees
"""

import os
import re
import httpx
import altair as alt
import pandas as pd
import streamlit as st
from datetime import datetime

# ─────────────────────────────────────────────
# Config
# ─────────────────────────────────────────────
API_BASE = os.environ.get("BACKEND_API_URL", "http://localhost:8000")
DEMO_REPO = os.environ.get("GITHUB_REPO", "deepakisactive/Test-AutoFixOps")
GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
PUBLIC_BASE_URL = os.environ.get("PUBLIC_BASE_URL", "")
SOURCE_REPO_URL = "https://github.com/deepakisactive/AutoFixOps"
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
    .brand-title {
        font-size: 1.58rem; font-weight: 800; letter-spacing: -0.025em; margin-bottom: 0;
        background: linear-gradient(90deg, #F8FAFC 0%, #818CF8 55%, #38BDF8 100%);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }
    .brand-sub { font-size: 0.80rem; color: #94A3B8; margin-bottom: 1.05rem; }
    .page-header {
        font-size: 1.9rem; font-weight: 800; letter-spacing: -0.025em; margin-bottom: 0.15rem;
        color: #F8FAFC;
        background: linear-gradient(90deg, #F8FAFC 0%, #A5B4FC 55%, #38BDF8 100%);
        -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    }
    .page-sub { font-size: 0.94rem; color: #94A3B8; margin-bottom: 1.05rem; }
    .live-pill {
        display: inline-flex; align-items: center; gap: 6px;
        padding: 3px 10px; border-radius: 999px; font-size: 0.70rem; font-weight: 700;
        letter-spacing: 0.06em; text-transform: uppercase;
        background: rgba(16, 185, 129, 0.14); color: #34D399;
        border: 1px solid rgba(16, 185, 129, 0.35); margin-bottom: 0.45rem;
    }

    /* Responsive dark glassmorphic KPI cards with colourful accents */
    .kpi-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
        gap: 0.75rem;
        margin: 0.45rem 0 1.15rem 0;
    }
    .kpi-box {
        border: 1px solid rgba(148, 163, 184, 0.20);
        border-radius: 12px;
        padding: 0.8rem 0.95rem;
        background: linear-gradient(180deg, rgba(30, 41, 59, 0.88) 0%, rgba(15, 23, 42, 0.92) 100%);
        border-top: 3px solid #6366F1;
        box-shadow: 0 4px 14px rgba(0, 0, 0, 0.25);
    }
    .kpi-box.cyan    { border-top-color: #06B6D4; }
    .kpi-box.green   { border-top-color: #22C55E; }
    .kpi-box.red     { border-top-color: #F43F5E; }
    .kpi-box.emerald { border-top-color: #10B981; }
    .kpi-box.amber   { border-top-color: #F59E0B; }
    .kpi-lbl {
        font-size: 0.70rem; font-weight: 700; text-transform: uppercase;
        letter-spacing: 0.05em; color: #94A3B8; margin-bottom: 0.28rem;
        white-space: nowrap;
    }
    .kpi-val {
        font-size: 1.65rem; font-weight: 800; color: #F8FAFC;
        line-height: 1.15; white-space: nowrap;
    }
    .kpi-box.cyan .kpi-val    { color: #67E8F9; }
    .kpi-box.green .kpi-val   { color: #4ADE80; }
    .kpi-box.red .kpi-val     { color: #FB7185; }
    .kpi-box.emerald .kpi-val { color: #34D399; }
    .kpi-box.amber .kpi-val   { color: #FCD34D; }

    .tracker-title {
        font-size: 1.06rem; font-weight: 700; color: #F8FAFC;
        line-height: 1.4; display: flex; flex-wrap: wrap; align-items: center; gap: 0.38rem;
    }
    .tracker-title code {
        font-size: 0.87rem; padding: 2px 7px; border-radius: 6px;
        background: rgba(99, 102, 241, 0.18); color: #C7D2FE;
        border: 1px solid rgba(99, 102, 241, 0.30);
    }

    .badge {
        display: inline-block; padding: 3px 10px; border-radius: 999px;
        font-size: 0.72rem; font-weight: 700; letter-spacing: 0.03em;
        white-space: nowrap;
    }
    .badge-resolved  { background: rgba(16, 185, 129, 0.18); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.42); }
    .badge-escalated { background: rgba(244, 63, 94, 0.18);  color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.42); }
    .badge-active    { background: rgba(56, 189, 248, 0.18); color: #7DD3FC; border: 1px solid rgba(56, 189, 248, 0.42); }
    .badge-retry     { background: rgba(245, 158, 11, 0.18); color: #FCD34D; border: 1px solid rgba(245, 158, 11, 0.42); }

    .dur-pill {
        display: inline-block; padding: 2px 9px; border-radius: 999px;
        font-size: 0.74rem; font-weight: 600;
        background: rgba(56, 189, 248, 0.14); color: #7DD3FC;
        border: 1px solid rgba(56, 189, 248, 0.28);
        white-space: nowrap;
    }
    .pr-link {
        display: inline-block; padding: 2px 9px; border-radius: 999px;
        font-size: 0.74rem; font-weight: 600; text-decoration: none;
        background: rgba(99, 102, 241, 0.22); color: #A5B4FC;
        border: 1px solid rgba(99, 102, 241, 0.40);
        white-space: nowrap;
    }
    .check-pill {
        display: inline-block; padding: 4px 10px; border-radius: 999px;
        font-size: 0.75rem; font-weight: 600; margin: 0.15rem 0.3rem 0.15rem 0;
    }
    .check-pass { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.38); }
    .check-fail { background: rgba(244, 63, 94, 0.16); color: #FB7185; border: 1px solid rgba(244, 63, 94, 0.38); }

    .step-done   { color: #34D399; font-weight: 600; font-size: 0.85rem; }
    .step-active { color: #38BDF8; font-weight: 600; font-size: 0.85rem; }
    .step-fail   { color: #FB7185; font-weight: 600; font-size: 0.85rem; }
    .step-wait   { color: #64748B; font-size: 0.85rem; }
    .eta-pill    { background: rgba(148, 163, 184, 0.16); color: #CBD5E1; padding: 2px 8px; border-radius: 999px; font-size: 0.73rem; font-weight: 500; }

    .sb-stat {
        display: flex; justify-content: space-between; align-items: center;
        font-size: 0.81rem; padding: 0.28rem 0; color: #E2E8F0;
    }
    .sb-stat span:first-child { color: #94A3B8; }
    .sb-stat code {
        font-size: 0.75rem; background: rgba(99, 102, 241, 0.18); color: #C7D2FE;
        padding: 1px 6px; border-radius: 5px;
    }
    .sb-live-dot {
        display: inline-block; width: 8px; height: 8px; border-radius: 50%;
        background: #10B981; box-shadow: 0 0 8px #10B981;
        margin-right: 6px; vertical-align: middle;
    }

    /* Sleek dark LangGraph architecture flowchart */
    .flow-wrap {
        border: 1px solid rgba(99, 102, 241, 0.28);
        border-radius: 14px;
        padding: 1.2rem 1.3rem;
        background: linear-gradient(180deg, rgba(17, 24, 39, 0.92) 0%, rgba(15, 23, 42, 0.96) 100%);
        margin-bottom: 1rem;
        box-shadow: 0 6px 20px rgba(0, 0, 0, 0.28);
    }
    .flow-row {
        display: flex; flex-wrap: nowrap; align-items: stretch;
        justify-content: space-between; gap: 0.45rem;
    }
    .flow-node {
        flex: 1 1 0;
        border: 1px solid rgba(148, 163, 184, 0.28);
        border-radius: 10px;
        padding: 0.68rem 0.7rem;
        background: rgba(30, 41, 59, 0.78);
        text-align: center;
        color: #F1F5F9;
    }
    .flow-node.blue  { border-color: rgba(99, 102, 241, 0.58); background: rgba(99, 102, 241, 0.14); }
    .flow-node.amber { border-color: rgba(245, 158, 11, 0.58); background: rgba(245, 158, 11, 0.12); }
    .flow-node.green { border-color: rgba(16, 185, 129, 0.62); background: rgba(16, 185, 129, 0.14); }
    .flow-title { font-size: 0.84rem; font-weight: 700; margin-bottom: 0.18rem; color: #F8FAFC; }
    .flow-sub   { font-size: 0.71rem; color: #94A3B8; line-height: 1.25; }
    .flow-arrow {
        display: flex; align-items: center; justify-content: center;
        font-size: 1.05rem; color: #64748B; font-weight: 700; min-width: 18px;
    }
    .flow-connector {
        text-align: center; font-size: 0.78rem; color: #818CF8;
        margin: 0.5rem 0; font-weight: 600;
    }
    .flow-branches {
        display: flex; gap: 0.75rem; margin-top: 0.8rem; flex-wrap: wrap;
    }
    .flow-branch {
        flex: 1 1 240px; border-radius: 8px; padding: 0.48rem 0.78rem;
        font-size: 0.76rem; font-weight: 600; color: #E2E8F0;
    }
    .flow-branch.retry {
        border: 1px dashed rgba(245, 158, 11, 0.65);
        background: rgba(245, 158, 11, 0.10);
    }
    .flow-branch.escalate {
        border: 1px dashed rgba(244, 63, 94, 0.65);
        background: rgba(244, 63, 94, 0.10);
    }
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
        "auto_watch": False,
        "auto_watch_known_ids": None,
        "sandbox_action": "UPDATE_FILE",
        "sandbox_path": "app/main.py",
        "sandbox_code": "def calculate_total(price, quantity):\n    return price * quantity\n",
        "sb_action_input": "UPDATE_FILE",
        "sb_path_input": "app/main.py",
        "sb_code_input": "def calculate_total(price, quantity):\n    return price * quantity\n",
        "sandbox_result": None,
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


def _get_public_origin() -> str:
    if PUBLIC_BASE_URL:
        return PUBLIC_BASE_URL.rstrip("/")
    try:
        host = st.context.headers.get("host", "")
        if host:
            if host.endswith(":8501"):
                host = host.replace(":8501", ":8000")
            proto = st.context.headers.get("x-forwarded-proto", "http")
            return f"{proto}://{host}"
    except Exception:
        pass
    return "http://52.91.177.18"


def _get_webhook_url() -> str:
    return f"{_get_public_origin()}/api/v1/webhooks/github"


def _escape_md_dunders(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"(?<!`)(__[A-Za-z0-9_]+__)(?!`)", r"`\1`", text)


_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_ISO_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z\s?")


def _clean_ci_logs(raw: str, strip_timestamps: bool = True) -> str:
    if not raw:
        return ""
    cleaned_lines = []
    for line in raw.splitlines():
        line = _ANSI_RE.sub("", line)
        if strip_timestamps:
            line = _ISO_TS_RE.sub("", line)
        stripped = line.strip()
        if stripped.startswith("##[group]") or stripped.startswith("##[endgroup]"):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines).strip()


_ERR_LINE_RE = re.compile(
    r"(SyntaxError|AssertionError|ModuleNotFoundError|ImportError|NameError|TypeError|"
    r"ValueError|FAILED\s+|ERROR\s+|##\[error\]|^\s*E\s{3,})"
)


def _extract_error_highlights(cleaned_logs: str, max_lines: int = 8) -> str:
    if not cleaned_logs:
        return ""
    seen: set[str] = set()
    hits: list[str] = []
    for line in cleaned_logs.splitlines():
        s = line.strip()
        if not s or s in seen:
            continue
        if _ERR_LINE_RE.search(s):
            seen.add(s)
            hits.append(s)
            if len(hits) >= max_lines:
                break
    return "\n".join(hits)


def _extract_pr_number(pr_url: str | None) -> str | None:
    if not pr_url:
        return None
    m = re.search(r"/pull/(\d+)", pr_url)
    return f"PR #{m.group(1)}" if m else "View PR"


def _build_postmortem_md(details: dict) -> str:
    inc = details.get("incident", {})
    analyses = details.get("analyses", [])
    validations = details.get("validations", [])
    diffs = details.get("diffs", [])
    pr_url = details.get("pr_url") or "—"
    dur = _format_duration(details.get("duration_seconds"))
    logs_clean = _clean_ci_logs(details.get("evidence_logs", ""), strip_timestamps=True)
    highlights = _extract_error_highlights(logs_clean, max_lines=10)

    lines = [
        f"# AutoFixOps Incident Post-Mortem — Run #{inc.get('pipeline_id', '—')}",
        "",
        f"- **Incident ID:** `{inc.get('id', '—')}`",
        f"- **Repository:** `{inc.get('repository', '—')}` (`{inc.get('branch', 'main')}`)",
        f"- **Status:** `{inc.get('status', '—')}`",
        f"- **Resolution Time:** `{dur}`",
        f"- **Fix Branch:** `{details.get('fix_branch', '—')}`",
        f"- **Pull Request:** {pr_url}",
        f"- **Retries:** `{inc.get('retry_count', 0)}`",
        f"- **Created At:** `{inc.get('created_at', '—')}`",
        "",
    ]

    if analyses:
        a = analyses[-1]
        lines += [
            "## Root-Cause Diagnosis",
            f"- **Category:** `{a.get('failure_type', 'UNKNOWN')}`",
            f"- **Confidence:** `{a.get('confidence', 0):.0f}%`",
            f"- **Root Cause:** {a.get('root_cause', '')}",
            f"- **Recommended Fix:** {a.get('recommendation', '')}",
            "",
        ]

    if diffs:
        lines.append("## Applied Code Patch")
        for d in diffs:
            lines += [
                f"### `{d.get('filename', 'patch')}`",
                "```diff",
                d.get("patch", ""),
                "```",
                "",
            ]

    if validations:
        v = validations[-1]
        lines += [
            "## Post-Fix CI Verification",
            "| Check | Result |",
            "| :--- | :--- |",
            f"| Build | {'Passed' if v.get('build_passed') else 'Failed'} |",
            f"| Tests | {'Passed' if v.get('tests_passed') else 'Failed'} |",
            f"| Security | {'Passed' if v.get('security_passed') else 'Failed'} |",
            f"| CI Ready | {'Passed' if v.get('deployment_passed') else 'Failed'} |",
            "",
        ]

    if highlights:
        lines += ["## Key Error Lines", "```text", highlights, "```", ""]

    lines.append("*Generated automatically by AutoFixOps.*")
    return "\n".join(lines)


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


def _render_duration_chart(recent_runs: list[dict], avg_seconds: int | None):
    """Single full-width chronological Altair chart with MTTR rule rendered BEHIND bars & labels."""
    ordered = list(reversed(recent_runs[:10]))
    seen_labels: dict[str, int] = {}
    rows = []
    for r in ordered:
        raw_lbl = f"#{str(r.get('pipeline_id', '?'))[-5:]}"
        count = seen_labels.get(raw_lbl, 0) + 1
        seen_labels[raw_lbl] = count
        label = raw_lbl if count == 1 else f"{raw_lbl} ({count})"
        dur = int(r.get("duration_seconds") or 0)
        rows.append({
            "Run": label,
            "Duration": dur,
            "DurationLabel": _format_duration(dur),
            "Status": r.get("status", "UNKNOWN"),
            "Pipeline": str(r.get("pipeline_id", "—")),
            "Date": _fmt_dt(r.get("created_at") or ""),
        })

    df = pd.DataFrame(rows)
    max_val = max(int(df["Duration"].max()), int(avg_seconds or 0), 10)
    y_max = int(max_val * 1.25)

    color_scale = alt.Scale(
        domain=["RESOLVED", "ESCALATED", "ACTIVE", "OPEN", "RETRY"],
        range=["#10B981", "#F43F5E", "#38BDF8", "#38BDF8", "#F59E0B"],
    )

    y_axis = alt.Y(
        "Duration:Q",
        scale=alt.Scale(domain=[0, y_max]),
        axis=alt.Axis(title="Duration (s)", labelColor="#94A3B8", titleColor="#94A3B8"),
    )

    bars = (
        alt.Chart(df)
        .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, size=44)
        .encode(
            x=alt.X("Run:N", sort=None, axis=alt.Axis(labelAngle=0, title=None, labelColor="#94A3B8")),
            y=y_axis,
            color=alt.Color("Status:N", scale=color_scale, legend=None),
            tooltip=[
                alt.Tooltip("Pipeline:N", title="Run ID"),
                alt.Tooltip("Status:N", title="Status"),
                alt.Tooltip("DurationLabel:N", title="Duration"),
                alt.Tooltip("Date:N", title="Created"),
            ],
        )
    )

    labels = (
        alt.Chart(df)
        .mark_text(dy=15, fontSize=11, fontWeight="bold", color="#FFFFFF")
        .encode(
            x=alt.X("Run:N", sort=None),
            y=alt.Y("Duration:Q", scale=alt.Scale(domain=[0, y_max])),
            text=alt.Text("DurationLabel:N"),
        )
    )

    layers = []
    if avg_seconds and avg_seconds > 0:
        avg_df = pd.DataFrame([{"Avg": avg_seconds, "AvgLabel": f"Avg MTTR: {_format_duration(avg_seconds)}"}])
        rule = (
            alt.Chart(avg_df)
            .mark_rule(color="#F59E0B", strokeDash=[6, 4], strokeWidth=1.8, opacity=0.85)
            .encode(y=alt.Y("Avg:Q", scale=alt.Scale(domain=[0, y_max])))
        )
        avg_text = (
            alt.Chart(avg_df)
            .mark_text(align="right", dx=-4, dy=-8, fontSize=11, fontWeight="bold", color="#F59E0B")
            .encode(x=alt.value("width"), y=alt.Y("Avg:Q", scale=alt.Scale(domain=[0, y_max])), text="AvgLabel:N")
        )
        layers.append(rule)
        layers.extend([bars, labels, avg_text])
    else:
        layers.extend([bars, labels])

    chart = (
        alt.layer(*layers)
        .properties(height=250)
        .configure(background="transparent")
        .configure_view(strokeWidth=0)
        .configure_axis(gridColor="rgba(148, 163, 184, 0.14)", domainColor="rgba(148, 163, 184, 0.22)")
    )
    st.altair_chart(chart, use_container_width=True)


def _render_tracker_body(incident_id: str, session_key: str) -> bool:
    code, details = api_get(f"/api/v1/incidents/{incident_id}/details")
    if code != 200 or not isinstance(details, dict):
        st.warning("Could not load details for this incident.")
        return False

    inc = details["incident"]
    analyses = details.get("analyses", [])
    actions = details.get("actions", [])
    validations = details.get("validations", [])
    diffs = details.get("diffs", [])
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

    report_md = _build_postmortem_md(details)

    with st.container(border=True):
        h1, h_dl, h2 = st.columns([5.5, 1.15, 0.85], vertical_alignment="center")
        h1.markdown(
            f'<div class="tracker-title"><span>Live Tracker ·</span>'
            f'<code>{repo_name}</code><span>· Run</span>'
            f'<code>{run_id}</code>{_status_badge(current_status)}{dur_label}</div>',
            unsafe_allow_html=True,
        )
        h_dl.download_button(
            "📄 Report",
            data=report_md,
            file_name=f"incident_{str(incident_id)[:8]}_report.md",
            mime="text/markdown",
            key=f"{session_key}_dl_{incident_id}",
            use_container_width=True,
        )
        if h2.button("Close", key=f"{session_key}_close_{incident_id}", use_container_width=True):
            st.session_state[session_key] = None
            st.rerun()

        links = []
        if repo_name and run_id and str(run_id).isdigit():
            links.append(f"[Failed Run #{run_id}](https://github.com/{repo_name}/actions/runs/{run_id})")
        if repo_name and fix_branch:
            links.append(f"[Fix Branch `{fix_branch}`](https://github.com/{repo_name}/tree/{fix_branch})")
        if pr_url:
            pr_lbl = _extract_pr_number(pr_url) or "Open Pull Request"
            links.append(f"**[🔗 Open {pr_lbl}]({pr_url})**")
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
                st.markdown(f"- **Root Cause:** {_escape_md_dunders(latest_a['root_cause'])}")
                st.markdown(f"- **Recommended Fix:** {_escape_md_dunders(latest_a['recommendation'])}")
            else:
                st.caption("AI root-cause diagnosis will appear here once completed.")

            if diffs:
                st.divider()
                st.markdown("**Code Patch Diff (GitHub Unified Diff)**")
                for d in diffs:
                    st.caption(f"File: `{d.get('filename', 'patch')}`")
                    st.code(str(d.get("patch", "")), language="diff")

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
                        pr_lbl = _extract_pr_number(payload["pr_url"]) or "Open PR"
                        header_parts.append(f"[{pr_lbl}]({payload['pr_url']})")
                    st.markdown(" · ".join(header_parts))

                    if act["action_type"] == "UPDATE_FILE" and payload.get("content"):
                        fp = payload.get("file_path") or payload.get("path") or "updated_file"
                        msg = payload.get("commit_message") or payload.get("message") or ""
                        if diffs:
                            with st.expander(f"View full updated file: `{fp}`" + (f" — {msg}" if msg else ""), expanded=False):
                                st.code(str(payload["content"]), language=_guess_code_lang(fp))
                        else:
                            caption_txt = f"File: `{fp}`" + (f" — *{msg}*" if msg else "")
                            st.caption(caption_txt)
                            st.code(str(payload["content"]), language=_guess_code_lang(fp))
                    elif payload:
                        display_payload = {k: v for k, v in payload.items() if k not in ("pr_url", "diff")}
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
                show_ts = st.toggle(
                    "Show raw GitHub timestamps",
                    value=False,
                    key=f"{session_key}_ts_{incident_id}",
                )
                cleaned = _clean_ci_logs(evidence_logs, strip_timestamps=not show_ts)
                highlights = _extract_error_highlights(cleaned, max_lines=8)
                if highlights:
                    st.markdown("**Key Error Lines Detected**")
                    st.code(highlights, language="text")
                st.caption("Full captured failure evidence & GitHub Actions log tail:")
                st.code(cleaned or evidence_logs, language="text", height=320)
            else:
                st.caption("No raw CI logs persisted for this incident yet.")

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

    @st.fragment(run_every=5)
    def _auto_watch_probe():
        """Quietly polls for brand-new webhook incidents and opens the tracker automatically."""
        code, body = api_get("/api/v1/incidents/", params={"limit": 10})
        if code != 200 or not isinstance(body, list):
            return
        demo_ids = [i["id"] for i in body if i.get("repository") == DEMO_REPO]
        known = st.session_state.auto_watch_known_ids
        if known is None:
            st.session_state.auto_watch_known_ids = set(demo_ids)
            return
        new_ids = [iid for iid in demo_ids if iid not in known]
        if new_ids:
            st.session_state.auto_watch_known_ids.update(new_ids)
            st.session_state.demo_tracked_id = new_ids[0]
            st.session_state.sync_notice = "New webhook incident detected — opening Live Tracker!"
            st.rerun()


def render_live_tracker(incident_id: str, session_key: str):
    code, quick = api_get(f"/api/v1/incidents/{incident_id}")
    status = quick.get("status", "OPEN") if (code == 200 and isinstance(quick, dict)) else "OPEN"
    is_active = status not in ("RESOLVED", "ESCALATED")
    if is_active and hasattr(st, "fragment"):
        _live_tracker_fragment(incident_id, session_key)
    else:
        _render_tracker_body(incident_id, session_key)


# ─────────────────────────────────────────────
# Sidebar Navigation + Telemetry Panel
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
        st.caption("**System Health & Telemetry**")
        api_status, api_body = api_get("/health")
        if api_status == 200 and isinstance(api_body, dict):
            st.markdown(
                '<div class="sb-stat"><span><span class="sb-live-dot"></span>API Status</span><code>Online</code></div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="sb-stat"><span>Model</span><code>{api_body.get("llm_model", GEMINI_MODEL)}</code></div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                '<div class="sb-stat"><span>Webhooks</span><code>Ready</code></div>',
                unsafe_allow_html=True,
            )
            r_code, repos = api_get("/api/v1/repos/")
            ext_count = len([r for r in (repos or []) if r.get("repository") != DEMO_REPO]) if r_code == 200 else 0
            p_code, p_body = api_get("/api/v1/incidents/learning/patterns", params={"limit": 25})
            pat_count = p_body.get("count", 0) if (p_code == 200 and isinstance(p_body, dict)) else 0
            st.markdown(
                f'<div class="sb-stat"><span>Connected Repos</span><code>{ext_count}</code></div>',
                unsafe_allow_html=True,
            )
            st.markdown(
                f'<div class="sb-stat"><span>Learned Patterns</span><code>{pat_count}</code></div>',
                unsafe_allow_html=True,
            )
        else:
            st.error("API · Offline")

        st.divider()
        origin = _get_public_origin()
        st.caption("**Quick Links**")
        st.markdown(
            f"- [Demo Repo ↗](https://github.com/{DEMO_REPO})\n"
            f"- [API Docs (`/docs`) ↗]({origin}/docs)\n"
            f"- [Metrics (`/metrics`) ↗]({origin}/metrics)\n"
            f"- [Source on GitHub ↗]({SOURCE_REPO_URL})"
        )


# ─────────────────────────────────────────────
# Page 1: Live Demo (Host Webhook Repo — Zero Input Required)
# ─────────────────────────────────────────────
def page_demo():
    if st.session_state.sync_notice:
        st.toast(st.session_state.sync_notice, icon="ℹ️")
        st.session_state.sync_notice = None

    st.markdown('<div class="live-pill"><span class="sb-live-dot" style="margin-right:0;"></span>Live Production</div>', unsafe_allow_html=True)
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

    an_code, an_body = api_get("/api/v1/incidents/analytics/summary", params={"repository": DEMO_REPO})
    analytics = an_body if (an_code == 200 and isinstance(an_body, dict)) else None
    run_meta = {
        r["id"]: r for r in (analytics.get("recent_runs") or []) if isinstance(r, dict) and r.get("id")
    } if analytics else {}

    total = len(incidents)
    resolved = sum(1 for i in incidents if i.get("status") == "RESOLVED")
    escalated = sum(1 for i in incidents if i.get("status") == "ESCALATED")
    active = total - resolved - escalated
    rate = f"{int((resolved / total) * 100)}%" if total > 0 else "—"
    avg_mttr = _format_duration(analytics.get("avg_resolution_seconds")) if analytics else "—"

    # Responsive bordered KPI cards
    st.markdown(
        f"""
        <div class="kpi-grid">
          <div class="kpi-box"><div class="kpi-lbl">Incidents</div><div class="kpi-val">{total}</div></div>
          <div class="kpi-box cyan"><div class="kpi-lbl">Active</div><div class="kpi-val">{active}</div></div>
          <div class="kpi-box green"><div class="kpi-lbl">Resolved</div><div class="kpi-val">{resolved}</div></div>
          <div class="kpi-box red"><div class="kpi-lbl">Escalated</div><div class="kpi-val">{escalated}</div></div>
          <div class="kpi-box emerald"><div class="kpi-lbl">Resolution Rate</div><div class="kpi-val">{rate}</div></div>
          <div class="kpi-box amber"><div class="kpi-lbl">Avg MTTR</div><div class="kpi-val">{avg_mttr}</div></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Controls bar: Search + Filter + Sync + GitHub PRs
    qcol, fcol, scol, lcol = st.columns([2.2, 1.4, 1.8, 1.4], vertical_alignment="bottom")
    search_query = qcol.text_input(
        "Search Incidents",
        placeholder="Run ID, PR #, or error keyword...",
        key="demo_search",
    ).strip().lower()
    status_filter = fcol.selectbox("Status", ["All", "Active", "RESOLVED", "ESCALATED"], key="demo_filter")
    if scol.button("🔄 Sync Latest Failure", type="primary", use_container_width=True):
        with st.spinner("Checking GitHub Actions…"):
            s_code, s_body = api_post(f"/api/v1/webhooks/github/sync?repository={DEMO_REPO}&branch=main")
        if s_code == 202 and isinstance(s_body, dict) and s_body.get("incident_id"):
            st.session_state.demo_tracked_id = s_body["incident_id"]
            st.session_state.sync_notice = s_body.get("message")
            st.rerun()
        else:
            st.info((s_body or {}).get("message", f"Sync response: {s_code}"))
    lcol.link_button("📂 GitHub PRs", f"https://github.com/{DEMO_REPO}/pulls", use_container_width=True)

    # Hands-free Auto-Watch toggle
    auto_on = st.toggle(
        "🟢 Auto-Watch Webhooks (auto-opens new failures every 5s)",
        value=st.session_state.auto_watch,
        key="auto_watch_toggle",
    )
    if auto_on != st.session_state.auto_watch:
        st.session_state.auto_watch = auto_on
        if auto_on:
            st.session_state.auto_watch_known_ids = {i["id"] for i in incidents}
        st.rerun()
    if st.session_state.auto_watch and hasattr(st, "fragment"):
        _auto_watch_probe()

    # Auto-open an active incident if none explicitly selected
    if not st.session_state.demo_tracked_id:
        active_list = [i for i in incidents if i.get("status") not in ("RESOLVED", "ESCALATED")]
        if active_list:
            st.session_state.demo_tracked_id = active_list[0]["id"]

    # Auto-collapse chart while inspecting an incident so the tracker opens above the fold
    if analytics and analytics.get("recent_runs"):
        with st.expander(
            "📊 Remediation Speed & MTTR (Chronological)",
            expanded=not bool(st.session_state.demo_tracked_id),
        ):
            _render_duration_chart(analytics["recent_runs"], analytics.get("avg_resolution_seconds"))

    if st.session_state.demo_tracked_id:
        render_live_tracker(st.session_state.demo_tracked_id, session_key="demo_tracked_id")

    st.divider()
    st.subheader("Webhook Incident History")
    filtered = incidents
    if status_filter == "Active":
        filtered = [i for i in filtered if i.get("status") not in ("RESOLVED", "ESCALATED")]
    elif status_filter != "All":
        filtered = [i for i in filtered if i.get("status") == status_filter]
    if search_query:
        def _matches(inc_item: dict) -> bool:
            m = run_meta.get(inc_item["id"], {})
            haystack = " ".join([
                str(inc_item.get("pipeline_id", "")),
                str(inc_item.get("branch", "")),
                str(m.get("pr_url", "")),
                str(m.get("root_cause", "")),
            ]).lower()
            return search_query in haystack
        filtered = [i for i in filtered if _matches(i)]

    if not filtered:
        st.info("No matching incidents. Adjust your search/filter or click **Sync Latest Failure**.")
    else:
        for inc in filtered[:12]:
            meta = run_meta.get(inc["id"], {})
            dur_str = _format_duration(meta.get("duration_seconds")) if meta.get("duration_seconds") else "—"
            pr_url = meta.get("pr_url")
            pr_lbl = _extract_pr_number(pr_url)
            rc_preview = (meta.get("root_cause") or "").strip()

            with st.container(border=True):
                r1, r2, r3, r4, r5, r6 = st.columns([2.95, 1.55, 1.0, 1.2, 1.65, 1.65], vertical_alignment="center")
                r1.markdown(f"**Run `{inc.get('pipeline_id', '—')}`** · `{inc.get('branch', 'main')}`")
                r2.markdown(_status_badge(inc.get("status", "")), unsafe_allow_html=True)
                r3.markdown(f'<span class="dur-pill">⏱️ {dur_str}</span>', unsafe_allow_html=True)
                if pr_url and pr_lbl:
                    r4.markdown(f'<a class="pr-link" href="{pr_url}" target="_blank">{pr_lbl} ↗</a>', unsafe_allow_html=True)
                else:
                    r4.caption("—")
                r5.caption(_fmt_dt(inc.get("created_at", "")))
                if r6.button("Inspect →", key=f"demo_trk_{inc['id']}", use_container_width=True):
                    st.session_state.demo_tracked_id = inc["id"]
                    st.rerun()
                if rc_preview:
                    short_rc = rc_preview if len(rc_preview) <= 135 else rc_preview[:132] + "…"
                    st.caption(_escape_md_dunders(short_rc))

    # Learned Failure Patterns memory viewer
    p_code, p_body = api_get("/api/v1/incidents/learning/patterns", params={"limit": 20})
    patterns = (p_body.get("patterns") or []) if (p_code == 200 and isinstance(p_body, dict)) else []
    with st.expander(f"🧠 Learned Failure Patterns ({len(patterns)})", expanded=False):
        if not patterns:
            st.caption("Resolved failure signatures are stored here automatically to accelerate future recurring incidents.")
        else:
            df_pat = pd.DataFrame([
                {
                    "Signature": p.get("failure_signature", ""),
                    "Root Cause": (p.get("root_cause") or "")[:90],
                    "Occurrences": p.get("occurrences", 1),
                    "Success Rate": f"{p.get('success_rate', 100):.0f}%",
                }
                for p in patterns
            ])
            st.dataframe(df_pat, use_container_width=True, hide_index=True)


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
# Page 3: About, Architecture & Guardrail Sandbox
# ─────────────────────────────────────────────
def _render_guardrail_sandbox():
    st.subheader("🛡️ Interactive Guardrail Sandbox")
    st.caption("Test AutoFixOps's live policy & Python AST safety engine with zero API keys or tokens required.")

    presets = [
        ("🚫 Edit tests/", "UPDATE_FILE", "tests/test_app.py", "def test_total():\n    assert True\n"),
        ("🚫 Broken Syntax", "UPDATE_FILE", "app/main.py", "if __name__ == '__main__':\n    print(calculate_total(100, 2;\n"),
        ("🚫 Path Traversal", "UPDATE_FILE", "../.env", "SECRET_KEY=hacked\n"),
        ("✅ Valid Fix", "UPDATE_FILE", "app/main.py", "def calculate_total(price, quantity):\n    return price * quantity\n"),
    ]
    pcols = st.columns(4)
    for col, (lbl, act, fp, code_txt) in zip(pcols, presets):
        if col.button(lbl, use_container_width=True, key=f"sb_pre_{lbl}"):
            st.session_state.sb_action_input = act
            st.session_state.sb_path_input = fp
            st.session_state.sb_code_input = code_txt
            st.session_state.sandbox_result = None
            st.rerun()

    with st.container(border=True):
        sc1, sc2 = st.columns([1.4, 2.6])
        action_val = sc1.selectbox(
            "Action Type",
            ["UPDATE_FILE", "DELETE_DATABASE", "RM_RF", "ADD_DEPENDENCY", "FIX_PYTEST_CONFIG"],
            key="sb_action_input",
        )
        path_val = sc2.text_input("Target File Path", key="sb_path_input")
        code_val = st.text_area(
            "Proposed File Content",
            height=115,
            key="sb_code_input",
        )
        if st.button("🛡️ Run Guardrail Check", type="primary", key="sb_run_btn"):
            r_code, r_body = api_post(
                "/api/v1/incidents/guardrails/check",
                data={"action_type": action_val, "file_path": path_val, "content": code_val},
            )
            if r_code == 200 and isinstance(r_body, dict):
                st.session_state.sandbox_result = r_body
            else:
                st.error(f"Guardrail endpoint returned HTTP {r_code}: {(r_body or {}).get('detail', '')}")

        res = st.session_state.sandbox_result
        if res:
            if res.get("allowed"):
                st.success(f"✅ ALLOWED — {res.get('reason', '')}")
            else:
                st.error(f"🚫 BLOCKED ({res.get('blocked_by', 'POLICY')}) — {res.get('reason', '')}")

            pills_html = []
            for chk in res.get("checks") or []:
                cls = "check-pass" if chk.get("passed") else "check-fail"
                sym = "✓" if chk.get("passed") else "✕"
                pills_html.append(f'<span class="check-pill {cls}">{sym} {chk.get("name")}</span>')
            if pills_html:
                st.markdown("".join(pills_html), unsafe_allow_html=True)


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
                "Displays live MTTR analytics, auto-watch mode, red/green PR diffs, clean CI logs, and post-mortem exports."
            )
    with s2:
        with st.container(border=True, height=195):
            st.markdown("#### 🔧 Run on Your Repo")
            st.markdown(
                "Multi-tenant onboarding for any developer or team. Live-verifies your **GitHub Token** and "
                "**Gemini API Key**, encrypts them at rest with Fernet, and keeps your repository completely isolated."
            )

    st.divider()
    st.subheader("LangGraph Autonomous Workflow")
    st.markdown(
        """
        <div class="flow-wrap">
          <div class="flow-row">
            <div class="flow-node blue">
              <div class="flow-title">1. GitHub Webhook</div>
              <div class="flow-sub">HMAC-SHA256 verified<br/>&amp; loop-protected</div>
            </div>
            <div class="flow-arrow">→</div>
            <div class="flow-node blue">
              <div class="flow-title">2. FastAPI + Celery</div>
              <div class="flow-sub">Persist incident, fetch<br/>CI logs &amp; queue task</div>
            </div>
            <div class="flow-arrow">→</div>
            <div class="flow-node">
              <div class="flow-title">3. Classify &amp; Cache</div>
              <div class="flow-sub">Match learned pattern<br/>or categorize failure</div>
            </div>
            <div class="flow-arrow">→</div>
            <div class="flow-node">
              <div class="flow-title">4. Gemini RCA &amp; Plan</div>
              <div class="flow-sub">Inspect logs + source<br/>files, draft minimal fix</div>
            </div>
          </div>
          <div class="flow-connector">↓ &nbsp; Structured remediation plan passed to guardrails &nbsp; ↓</div>
          <div class="flow-row">
            <div class="flow-node amber">
              <div class="flow-title">5. AST &amp; Policy Guard</div>
              <div class="flow-sub"><code>ast.parse()</code> check,<br/>block <code>tests/</code> &amp; traversal</div>
            </div>
            <div class="flow-arrow">→</div>
            <div class="flow-node blue">
              <div class="flow-title">6. Isolated Branch &amp; PR</div>
              <div class="flow-sub">Commit to <code>autofixops/fix-*</code><br/>&amp; save unified diff</div>
            </div>
            <div class="flow-arrow">→</div>
            <div class="flow-node blue">
              <div class="flow-title">7. GitHub Actions CI</div>
              <div class="flow-sub">Wait for real pass/fail<br/>on modified commit</div>
            </div>
            <div class="flow-arrow">→</div>
            <div class="flow-node green">
              <div class="flow-title">8. Learn &amp; RESOLVED ✅</div>
              <div class="flow-sub">Save pattern in Postgres<br/>&amp; expose PR link</div>
            </div>
          </div>
          <div class="flow-branches">
            <div class="flow-branch retry">🔁 Retry Loop (CI failed or 0-diff): feeds fresh failure logs back into Gemini RCA (up to 3 attempts)</div>
            <div class="flow-branch escalate">⚠️ Escalation Gate: unsafe action, blocked <code>tests/</code> edit, or max retries → alerts engineer safely</div>
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.divider()
    _render_guardrail_sandbox()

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
        with st.container(border=True, height=320):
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
        with st.container(border=True, height=320):
            st.markdown("#### ⚙️ Architecture Stack")
            st.markdown(
                """
                - **API & Webhooks:** FastAPI + Uvicorn (HMAC-SHA256 verification)
                - **AI Inference:** Google Gemini (`gemini-3.5-flash-lite`) via LangChain
                - **Orchestration:** LangGraph stateful workflow + Celery & Redis
                - **Persistence & UI:** PostgreSQL + Streamlit (`@st.fragment` & Altair)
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
