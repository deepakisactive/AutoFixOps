"""
AutoFixOps Presentation Generator
Generates a professional 16-slide PPTX for the semester AI DevOps project,
including Research Foundations (ICSE 2023, EuroSys 2024 RCACopilot) and
AutoFixOps implementation & contributions.
"""

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

# ─── Colour Palette ──────────────────────────────────────────────────────────
BG_DARK     = RGBColor(0x0D, 0x1B, 0x2A)   # deep navy
BG_CARD     = RGBColor(0x11, 0x26, 0x3A)   # slightly lighter navy
ACCENT_BLUE = RGBColor(0x00, 0x8B, 0xFF)   # electric blue
ACCENT_CYAN = RGBColor(0x00, 0xD4, 0xFF)   # cyan
ACCENT_GRN  = RGBColor(0x00, 0xE5, 0x96)   # green
ACCENT_ORG  = RGBColor(0xFF, 0x6B, 0x35)   # orange
ACCENT_PUR  = RGBColor(0xA8, 0x6F, 0xFF)   # purple
WHITE       = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GREY  = RGBColor(0xB0, 0xC4, 0xD8)
MID_GREY    = RGBColor(0x52, 0x6A, 0x82)
YELLOW      = RGBColor(0xFF, 0xD6, 0x00)

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)
TOTAL_SLIDES = 16

# ─── Helper utilities ─────────────────────────────────────────────────────────

def dim_color(col: RGBColor, factor=5):
    return RGBColor(col[0] // factor, col[1] // factor, col[2] // factor)


def new_prs():
    prs = Presentation()
    prs.slide_width  = SLIDE_W
    prs.slide_height = SLIDE_H
    return prs


def blank_slide(prs):
    blank_layout = prs.slide_layouts[6]   # completely blank
    return prs.slides.add_slide(blank_layout)


def fill_bg(slide, color: RGBColor):
    background = slide.background
    fill = background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_rect(slide, left, top, width, height, fill_color=None,
             line_color=None, line_width_pt=1.5):
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        left, top, width, height
    )
    if fill_color:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_color
    else:
        shape.fill.background()
    if line_color:
        shape.line.color.rgb = line_color
        shape.line.width = Pt(line_width_pt)
    else:
        shape.line.fill.background()
    return shape


def add_text(slide, text, left, top, width, height,
             font_size=18, bold=False, color=WHITE,
             align=PP_ALIGN.LEFT, wrap=True, italic=False):
    txBox = slide.shapes.add_textbox(left, top, width, height)
    tf = txBox.text_frame
    tf.word_wrap = wrap
    tf.margin_left = Inches(0.04)
    tf.margin_right = Inches(0.04)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size  = Pt(font_size)
    run.font.bold  = bold
    run.font.color.rgb = color
    run.font.italic = italic
    return txBox


def slide_header(slide, title, subtitle=None, accent=ACCENT_BLUE):
    """Consistent top header bar for content slides."""
    add_rect(slide, Inches(0), Inches(0), SLIDE_W, Inches(0.06), fill_color=accent)
    add_text(slide, title,
             Inches(0.5), Inches(0.12), Inches(12), Inches(0.60),
             font_size=27, bold=True, color=WHITE)
    if subtitle:
        add_text(slide, subtitle,
                 Inches(0.5), Inches(0.68), Inches(12), Inches(0.38),
                 font_size=14, color=LIGHT_GREY, italic=True)


def slide_number(slide, n, total=TOTAL_SLIDES):
    add_text(slide, f"{n} / {total}",
             Inches(12.0), Inches(7.18), Inches(1.15), Inches(0.28),
             font_size=11, color=MID_GREY, align=PP_ALIGN.RIGHT)


def footer_bar(slide, text="AutoFixOps  ·  AI DevOps Semester Project"):
    add_rect(slide, Inches(0), Inches(7.16), SLIDE_W, Inches(0.34),
             fill_color=RGBColor(0x07, 0x12, 0x1D))
    add_text(slide, text,
             Inches(0.4), Inches(7.18), Inches(10), Inches(0.28),
             font_size=10, color=MID_GREY)


# ─── SLIDE 1 — Title ─────────────────────────────────────────────────────────

def slide_title(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)

    add_rect(sl, Inches(0), Inches(0), SLIDE_W, Inches(0.08), fill_color=ACCENT_BLUE)
    add_rect(sl, Inches(0), Inches(0.08), SLIDE_W, Inches(7.42), fill_color=BG_DARK)

    # decorative glow boxes
    add_rect(sl, Inches(-0.3), Inches(1.5), Inches(4), Inches(4),
             fill_color=RGBColor(0x00, 0x3A, 0x6E))
    add_rect(sl, Inches(10.5), Inches(3), Inches(4), Inches(4),
             fill_color=RGBColor(0x00, 0x2A, 0x52))

    # logo mark
    add_rect(sl, Inches(5.9), Inches(0.9), Inches(1.5), Inches(0.08),
             fill_color=ACCENT_CYAN)

    # main title
    add_text(sl, "AutoFixOps",
             Inches(1.5), Inches(1.2), Inches(10), Inches(1.5),
             font_size=72, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    # subtitle
    add_text(sl, "Autonomous CI/CD Pipeline Remediation with AI",
             Inches(1.5), Inches(2.65), Inches(10), Inches(0.7),
             font_size=26, color=ACCENT_CYAN, align=PP_ALIGN.CENTER)

    add_text(sl, "Detect  ›  Diagnose  ›  Fix  ›  Validate  ›  Learn",
             Inches(2), Inches(3.3), Inches(9.33), Inches(0.5),
             font_size=17, color=LIGHT_GREY, align=PP_ALIGN.CENTER)

    # divider
    add_rect(sl, Inches(4.5), Inches(3.95), Inches(4.33), Inches(0.04),
             fill_color=ACCENT_BLUE)

    # meta
    add_text(sl, "AI DevOps Semester Project  |  2026",
             Inches(2), Inches(4.15), Inches(9.33), Inches(0.4),
             font_size=14, color=MID_GREY, align=PP_ALIGN.CENTER)

    # tech pills
    pills = [("FastAPI", ACCENT_BLUE), ("LangGraph", ACCENT_PUR),
             ("Ollama LLMs", ACCENT_GRN), ("Docker Compose", ACCENT_ORG),
             ("Streamlit", ACCENT_CYAN)]
    x = Inches(1.4)
    for label, col in pills:
        w = Inches(1.8)
        add_rect(sl, x, Inches(5.1), w, Inches(0.42),
                 fill_color=dim_color(col, 4),
                 line_color=col, line_width_pt=1.5)
        add_text(sl, label, x, Inches(5.1), w, Inches(0.42),
                 font_size=12, bold=True, color=col, align=PP_ALIGN.CENTER)
        x += Inches(2.1)

    slide_number(sl, 1)
    return sl


# ─── SLIDE 2 — Problem Statement ─────────────────────────────────────────────

def slide_problem(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "The Problem", "CI failures are slow, expensive, and interrupt developer flow", ACCENT_ORG)
    footer_bar(sl)
    slide_number(sl, 2)

    pain_points = [
        ("⏱", "Mean-Time-To-Recover (MTTR)", "Engineers spend 30–60 min per failure diagnosing logs, reproducing, and patching."),
        ("💸", "Developer Context Switching", "Interrupted deep work = hours of lost productivity per incident."),
        ("🔁", "Repetitive & Predictable Failures", "80% of CI failures are recurring patterns — yet humans fix them manually each time."),
        ("🔇", "Alert Fatigue", "Too many alerts → teams start ignoring them → critical failures slip through."),
    ]

    cols = [Inches(0.35), Inches(6.85)]
    rows = [Inches(1.4), Inches(3.7)]
    w, h = Inches(5.9), Inches(2.1)

    for i, (icon, heading, body) in enumerate(pain_points):
        col = cols[i % 2]
        row = rows[i // 2]
        add_rect(sl, col, row, w, h,
                 fill_color=BG_CARD, line_color=ACCENT_ORG, line_width_pt=1.2)
        add_text(sl, icon, col + Inches(0.15), row + Inches(0.12),
                 Inches(0.6), Inches(0.5), font_size=24)
        add_text(sl, heading, col + Inches(0.8), row + Inches(0.12),
                 Inches(4.8), Inches(0.45), font_size=15, bold=True, color=YELLOW)
        add_text(sl, body, col + Inches(0.15), row + Inches(0.6),
                 w - Inches(0.3), Inches(1.3), font_size=13, color=LIGHT_GREY, wrap=True)

    return sl


# ─── SLIDE 3 — Research Foundation & Our Implementation (NEW) ─────────────────

def slide_research(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Research Foundation & Our Implementation",
                 "Bridging academic incident diagnosis research into an end-to-end autonomous DevOps platform",
                 ACCENT_PUR)
    footer_bar(sl)
    slide_number(sl, 3)

    # ── Flow indicator banner at top (Research -> Implementation -> Contribution) ──
    flow_y = Inches(1.15)
    flow_w = Inches(3.75)
    flow_h = Inches(0.36)

    # Flow Step 1: Research Foundation
    add_rect(sl, Inches(0.30), flow_y, flow_w, flow_h,
             fill_color=dim_color(ACCENT_BLUE, 5), line_color=ACCENT_BLUE, line_width_pt=1)
    add_text(sl, "📚 1. Research Foundation (MSR 2023, 2024)",
             Inches(0.30), flow_y + Inches(0.04), flow_w, flow_h,
             font_size=11, bold=True, color=ACCENT_CYAN, align=PP_ALIGN.CENTER)

    # Arrow 1
    add_text(sl, "›", Inches(4.10), flow_y - Inches(0.02), Inches(0.25), flow_h,
             font_size=20, bold=True, color=MID_GREY, align=PP_ALIGN.CENTER)

    # Flow Step 2: Implementation
    add_rect(sl, Inches(4.40), flow_y, flow_w, flow_h,
             fill_color=dim_color(ACCENT_PUR, 5), line_color=ACCENT_PUR, line_width_pt=1)
    add_text(sl, "⚙️ 2. AutoFixOps Implementation",
             Inches(4.40), flow_y + Inches(0.04), flow_w, flow_h,
             font_size=11, bold=True, color=ACCENT_PUR, align=PP_ALIGN.CENTER)

    # Arrow 2
    add_text(sl, "›", Inches(8.20), flow_y - Inches(0.02), Inches(0.25), flow_h,
             font_size=20, bold=True, color=MID_GREY, align=PP_ALIGN.CENTER)

    # Flow Step 3: Contribution
    add_rect(sl, Inches(8.50), flow_y, Inches(4.53), flow_h,
             fill_color=dim_color(ACCENT_GRN, 5), line_color=ACCENT_GRN, line_width_pt=1)
    add_text(sl, "🚀 3. Practical DevOps Application",
             Inches(8.50), flow_y + Inches(0.04), Inches(4.53), flow_h,
             font_size=11, bold=True, color=ACCENT_GRN, align=PP_ALIGN.CENTER)

    # ── Three Columns Layout ───────────────────────────────────────────────────
    col_y = Inches(1.60)
    col_h = Inches(4.88)

    # ── SECTION 1: Primary Research Paper ───────────────────────────────────────
    c1_x = Inches(0.30)
    c1_w = Inches(3.70)
    add_rect(sl, c1_x, col_y, c1_w, col_h,
             fill_color=BG_CARD, line_color=ACCENT_BLUE, line_width_pt=1.5)

    # Badge
    add_rect(sl, c1_x + Inches(0.12), col_y + Inches(0.12), Inches(3.46), Inches(0.30),
             fill_color=dim_color(ACCENT_BLUE, 4), line_color=ACCENT_BLUE, line_width_pt=1)
    add_text(sl, "📄 SECTION 1: PRIMARY RESEARCH",
             c1_x + Inches(0.12), col_y + Inches(0.14), Inches(3.46), Inches(0.28),
             font_size=10, bold=True, color=ACCENT_CYAN, align=PP_ALIGN.CENTER)

    # Paper Title
    add_text(sl, "\"Recommending Root-Cause and Mitigation Steps for Cloud Incidents using Large Language Models\"",
             c1_x + Inches(0.15), col_y + Inches(0.48), Inches(3.40), Inches(0.72),
             font_size=11, bold=True, color=WHITE, wrap=True)

    # Metadata
    add_text(sl, "🏢 Microsoft Research   |   🏛️ ICSE 2023",
             c1_x + Inches(0.15), col_y + Inches(1.22), Inches(3.40), Inches(0.26),
             font_size=10, bold=True, color=YELLOW)

    # Divider line
    add_rect(sl, c1_x + Inches(0.15), col_y + Inches(1.52), Inches(3.40), Inches(0.02),
             fill_color=MID_GREY)

    # Bullets / Explanations
    c1_bullets = [
        ("Research Focus:", "Evaluates LLM-based root-cause identification and mitigation step recommendations across a large collection of real-world cloud incidents.", ACCENT_CYAN),
        ("Core Idea (Plain Language):", "Instead of engineers manually investigating every incident, LLMs assist by understanding why an incident occurred and suggesting possible solutions.", WHITE),
        ("Key Takeaway:", "Demonstrated that LLMs can extract meaningful incident context and propose viable mitigation steps from unstructured telemetry and issue logs.", LIGHT_GREY)
    ]
    cur_y = col_y + Inches(1.62)
    for head, body, col in c1_bullets:
        add_text(sl, f"• {head}", c1_x + Inches(0.15), cur_y, Inches(3.40), Inches(0.22),
                 font_size=10, bold=True, color=col)
        cur_y += Inches(0.22)
        add_text(sl, body, c1_x + Inches(0.25), cur_y, Inches(3.30), Inches(0.75),
                 font_size=9.5, color=LIGHT_GREY, wrap=True)
        cur_y += Inches(0.80)

    # ── SECTION 2: Supporting Research ─────────────────────────────────────────
    c2_x = Inches(4.15)
    c2_w = Inches(3.70)
    add_rect(sl, c2_x, col_y, c2_w, col_h,
             fill_color=BG_CARD, line_color=ACCENT_PUR, line_width_pt=1.5)

    # Badge
    add_rect(sl, c2_x + Inches(0.12), col_y + Inches(0.12), Inches(3.46), Inches(0.30),
             fill_color=dim_color(ACCENT_PUR, 4), line_color=ACCENT_PUR, line_width_pt=1)
    add_text(sl, "🔬 SECTION 2: SUPPORTING RESEARCH",
             c2_x + Inches(0.12), col_y + Inches(0.14), Inches(3.46), Inches(0.28),
             font_size=10, bold=True, color=ACCENT_PUR, align=PP_ALIGN.CENTER)

    # Paper Title
    add_text(sl, "\"Automatic Root Cause Analysis via Large Language Models for Cloud Incidents\"\n(RCACopilot)",
             c2_x + Inches(0.15), col_y + Inches(0.48), Inches(3.40), Inches(0.72),
             font_size=11, bold=True, color=WHITE, wrap=True)

    # Metadata
    add_text(sl, "🏢 Microsoft Research & Univs   |   🏛️ EuroSys 2024",
             c2_x + Inches(0.15), col_y + Inches(1.22), Inches(3.40), Inches(0.26),
             font_size=10, bold=True, color=YELLOW)

    # Divider line
    add_rect(sl, c2_x + Inches(0.15), col_y + Inches(1.52), Inches(3.40), Inches(0.02),
             fill_color=MID_GREY)

    # Bullets
    c2_bullets = [
        ("Research Focus:", "Leverages LLMs and diagnostic telemetry/logs to automate and explain root causes of complex cloud system incidents.", ACCENT_PUR),
        ("Role in AutoFixOps:", "Directly informs and supports the dedicated Root-Cause Analysis (RCA) step in AutoFixOps, guiding structured log parsing and hypothesis testing.", WHITE),
        ("Key Insight:", "Effective diagnosis requires domain-tailored reasoning prompts and grounding analysis in actual runtime evidence rather than generic suggestions.", LIGHT_GREY)
    ]
    cur_y = col_y + Inches(1.62)
    for head, body, col in c2_bullets:
        add_text(sl, f"• {head}", c2_x + Inches(0.15), cur_y, Inches(3.40), Inches(0.22),
                 font_size=10, bold=True, color=col)
        cur_y += Inches(0.22)
        add_text(sl, body, c2_x + Inches(0.25), cur_y, Inches(3.30), Inches(0.75),
                 font_size=9.5, color=LIGHT_GREY, wrap=True)
        cur_y += Inches(0.80)

    # ── SECTION 3: What We Implemented & What We Added ─────────────────────────
    c3_x = Inches(8.00)
    c3_w = Inches(5.03)
    add_rect(sl, c3_x, col_y, c3_w, col_h,
             fill_color=BG_CARD, line_color=ACCENT_GRN, line_width_pt=1.5)

    # Badge
    add_rect(sl, c3_x + Inches(0.12), col_y + Inches(0.12), Inches(4.79), Inches(0.30),
             fill_color=dim_color(ACCENT_GRN, 4), line_color=ACCENT_GRN, line_width_pt=1)
    add_text(sl, "🛠️ SECTION 3: WHAT WE IMPLEMENTED & OUR CONTRIBUTION",
             c3_x + Inches(0.12), col_y + Inches(0.14), Inches(4.79), Inches(0.28),
             font_size=10, bold=True, color=ACCENT_GRN, align=PP_ALIGN.CENTER)

    # Sub-box A: Research Concepts Borrowed
    add_text(sl, "Research Concepts Adopted:",
             c3_x + Inches(0.15), col_y + Inches(0.48), Inches(4.70), Inches(0.24),
             font_size=10.5, bold=True, color=ACCENT_CYAN)
    add_text(sl, "• LLM-based incident analysis  • Root-cause identification  • Mitigation recommendations",
             c3_x + Inches(0.25), col_y + Inches(0.70), Inches(4.65), Inches(0.24),
             font_size=9.5, color=LIGHT_GREY)

    # Sub-box B: What AutoFixOps Implemented
    add_text(sl, "Our AutoFixOps Implementation:",
             c3_x + Inches(0.15), col_y + Inches(0.98), Inches(4.70), Inches(0.24),
             font_size=10.5, bold=True, color=YELLOW)

    impl_items = [
        "Ingests raw failure logs from GitHub Actions CI workflow runs",
        "Multi-LLM routing: llama3.2:1b (classify) › phi3.5:3.8b (RCA) › qwen2.5-coder:3b (plan)",
        "Pre-execution safety validation via phi3.5:3.8b before touching repositories",
        "Applies automated file patches on dedicated isolated branches (autofixops/fix-*)",
        "Reruns actual GitHub Actions CI to validate fix — no mocked or fabricated passes",
        "Stores incident patterns, causes, and remediation actions in PostgreSQL"
    ]
    cur_y = col_y + Inches(1.22)
    for itm in impl_items:
        add_text(sl, f"✓ {itm}", c3_x + Inches(0.20), cur_y, Inches(4.70), Inches(0.26),
                 font_size=9, color=WHITE)
        cur_y += Inches(0.27)

    # Sub-box C: Contribution & Honest Academic Distinction
    add_rect(sl, c3_x + Inches(0.15), cur_y + Inches(0.08), Inches(4.73), Inches(1.85),
             fill_color=dim_color(ACCENT_GRN, 6), line_color=ACCENT_GRN, line_width_pt=1)

    add_text(sl, "💡 Our Implementation Contribution & Distinction:",
             c3_x + Inches(0.22), cur_y + Inches(0.12), Inches(4.60), Inches(0.24),
             font_size=10, bold=True, color=ACCENT_GRN)

    contribution_text = (
        "• We did not invent LLM-based RCA or remediation — we built a practical, end-to-end "
        "DevOps platform inspired by this published research.\n"
        "• Academic papers stopped at recommendations; AutoFixOps closes the loop: "
        "Detection → RCA → Safe Execution → Post-Fix CI Verification → Pattern Learning.\n"
        "• Fully local deployment: multi-LLMs via Ollama, LangGraph workflow, FastAPI, "
        "Celery, Redis, PostgreSQL, Streamlit, and Docker Compose."
    )
    add_text(sl, contribution_text,
             c3_x + Inches(0.22), cur_y + Inches(0.38), Inches(4.60), Inches(1.50),
             font_size=9, color=LIGHT_GREY, wrap=True)

    # ── Citations bar at bottom ────────────────────────────────────────────────
    cite_y = Inches(6.58)
    cite_h = Inches(0.48)
    add_rect(sl, Inches(0.30), cite_y, Inches(12.73), cite_h,
             fill_color=RGBColor(0x07, 0x14, 0x22), line_color=MID_GREY, line_width_pt=1)

    add_text(sl, "📖 Paper References & Citations:",
             Inches(0.40), cite_y + Inches(0.04), Inches(2.3), Inches(0.38),
             font_size=9.5, bold=True, color=ACCENT_CYAN)

    cite_1 = "[1] Ahmed et al., \"Recommending Root-Cause and Mitigation Steps for Cloud Incidents using LLMs\", ICSE 2023 (Microsoft Research) · microsoft.com/en-us/research/publication"
    cite_2 = "[2] Chen et al., \"Automatic Root Cause Analysis via Large Language Models for Cloud Incidents\" (RCACopilot), EuroSys 2024 · yinfangchen.github.io/assets/pdf/rcacopilot_paper.pdf"

    add_text(sl, f"{cite_1}\n{cite_2}",
             Inches(2.75), cite_y + Inches(0.04), Inches(10.15), Inches(0.40),
             font_size=8.5, color=LIGHT_GREY, wrap=True)

    return sl


# ─── SLIDE 4 — Solution Overview ─────────────────────────────────────────────

def slide_solution(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "AutoFixOps: The Solution", "One platform — fully automated, from alert to resolution")
    footer_bar(sl)
    slide_number(sl, 4)

    # 5-step pipeline arrows
    steps = [
        ("🚨", "Detect",    "GitHub Actions\nfailure webhook"),
        ("🔍", "Diagnose",  "LLM root-cause\nanalysis"),
        ("🔧", "Fix",       "AI generates &\napplies patches"),
        ("✅", "Validate",  "Real CI run on\nfix branch"),
        ("🧠", "Learn",     "Pattern stored\nfor next time"),
    ]
    colors = [ACCENT_ORG, ACCENT_BLUE, ACCENT_PUR, ACCENT_GRN, ACCENT_CYAN]

    bx, by, bw, bh = Inches(0.3), Inches(1.5), Inches(2.3), Inches(2.6)
    gap = Inches(0.18)

    for i, (icon, label, desc) in enumerate(steps):
        x = bx + i * (bw + gap)
        col = colors[i]
        add_rect(sl, x, by, bw, bh,
                 fill_color=dim_color(col, 5),
                 line_color=col, line_width_pt=2)
        add_text(sl, icon, x, by + Inches(0.12), bw, Inches(0.55),
                 font_size=30, align=PP_ALIGN.CENTER)
        add_text(sl, label, x, by + Inches(0.65), bw, Inches(0.45),
                 font_size=17, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(sl, desc, x, by + Inches(1.1), bw, Inches(1.3),
                 font_size=12, color=LIGHT_GREY, align=PP_ALIGN.CENTER, wrap=True)
        # arrow
        if i < len(steps) - 1:
            ax = x + bw + Inches(0.02)
            add_text(sl, "›", ax, by + Inches(0.9), gap + Inches(0.14), Inches(0.6),
                     font_size=28, bold=True, color=ACCENT_BLUE, align=PP_ALIGN.CENTER)

    # key differentiators
    add_rect(sl, Inches(0.3), Inches(4.35), Inches(12.73), Inches(2.65),
             fill_color=BG_CARD, line_color=ACCENT_BLUE, line_width_pt=1)

    add_text(sl, "Why AutoFixOps?",
             Inches(0.5), Inches(4.45), Inches(5), Inches(0.45),
             font_size=15, bold=True, color=ACCENT_CYAN)

    diffs = [
        "🔄  No human needed — end-to-end automation",
        "🤖  Multi-LLM routing: right model for each step",
        "🔀  Branch isolation — never touches main directly",
        "📊  Real-time dashboard with step-level progress bars",
        "♻️  Learning system — same fix never applied twice",
        "🔒  Safety validation before any code is pushed",
    ]
    x_off = [Inches(0.5), Inches(6.7)]
    for i, d in enumerate(diffs):
        add_text(sl, d,
                 x_off[i % 2], Inches(4.95 + (i // 2) * 0.55),
                 Inches(5.8), Inches(0.45),
                 font_size=13, color=LIGHT_GREY)

    return sl


# ─── SLIDE 5 — Architecture Diagram ─────────────────────────────────────────

def slide_architecture(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "System Architecture", "Docker Compose — five containerised services, zero external dependencies", ACCENT_CYAN)
    footer_bar(sl)
    slide_number(sl, 5)

    def svc_box(label, sublabel, x, y, w=Inches(2.4), h=Inches(1.1), col=ACCENT_BLUE):
        add_rect(sl, x, y, w, h,
                 fill_color=dim_color(col, 6),
                 line_color=col, line_width_pt=1.8)
        add_text(sl, label, x, y + Inches(0.08), w, Inches(0.45),
                 font_size=14, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_text(sl, sublabel, x, y + Inches(0.52), w, Inches(0.5),
                 font_size=11, color=LIGHT_GREY, align=PP_ALIGN.CENTER, wrap=True)

    def arrow(sl, x1, y1, x2, y2, label="", col=ACCENT_BLUE):
        line = sl.shapes.add_connector(1, x1, y1, x2, y2)
        line.line.color.rgb = col
        line.line.width = Pt(1.5)
        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            add_text(sl, label, mx - Inches(0.6), my - Inches(0.25),
                     Inches(1.2), Inches(0.4), font_size=9, color=col, align=PP_ALIGN.CENTER)

    # External
    svc_box("GitHub Actions", "Test-AutoFixOps\nCI / Webhook",
            Inches(0.2), Inches(1.3), col=ACCENT_ORG)

    # Streamlit
    svc_box("Streamlit Frontend", "Incident submit\nReal-time tracking",
            Inches(10.5), Inches(1.3), col=ACCENT_CYAN)

    # FastAPI
    svc_box("FastAPI (api:8000)", "REST endpoints\nIncident CRUD",
            Inches(4.5), Inches(1.3), col=ACCENT_BLUE)

    arrow(sl, Inches(2.6), Inches(1.85), Inches(4.5), Inches(1.85),
          "Webhook", ACCENT_ORG)
    arrow(sl, Inches(10.5), Inches(1.85), Inches(6.9), Inches(1.85),
          "HTTP", ACCENT_CYAN)

    # Celery worker
    svc_box("Celery Worker", "Async task queue\nLangGraph engine",
            Inches(4.5), Inches(3.2), col=ACCENT_PUR)
    arrow(sl, Inches(5.7), Inches(2.4), Inches(5.7), Inches(3.2),
          "enqueue", ACCENT_PUR)

    # Redis
    svc_box("Redis", "Celery broker\n& result backend",
            Inches(2.0), Inches(3.2), Inches(2.1), Inches(1.1), col=ACCENT_ORG)
    arrow(sl, Inches(4.5), Inches(3.75), Inches(4.1), Inches(3.75),
          "", ACCENT_ORG)

    # PostgreSQL
    svc_box("PostgreSQL (db)", "Incident state\n& learning patterns",
            Inches(7.1), Inches(3.2), col=ACCENT_GRN)
    arrow(sl, Inches(6.9), Inches(3.75), Inches(7.1), Inches(3.75),
          "", ACCENT_GRN)

    # Ollama LLMs
    svc_box("Ollama (LLMs)", "llama3.2 · phi3.5\nqwen2.5-coder",
            Inches(4.5), Inches(5.1), col=ACCENT_CYAN)
    arrow(sl, Inches(5.7), Inches(4.3), Inches(5.7), Inches(5.1),
          "inference", ACCENT_CYAN)

    # GitHub API (output)
    svc_box("GitHub API", "Push fix branch\nCreate PR",
            Inches(7.1), Inches(5.1), col=ACCENT_ORG)
    arrow(sl, Inches(6.9), Inches(5.65), Inches(7.1), Inches(5.65),
          "", ACCENT_ORG)

    add_text(sl, "All services run in Docker Compose — no Kubernetes, no cloud dependency.",
             Inches(0.5), Inches(6.65), Inches(12), Inches(0.4),
             font_size=12, color=MID_GREY, italic=True, align=PP_ALIGN.CENTER)

    return sl


# ─── SLIDE 6 — Technology Stack ──────────────────────────────────────────────

def slide_tech_stack(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Technology Stack", "Every component chosen for reliability and local-first operation", ACCENT_GRN)
    footer_bar(sl)
    slide_number(sl, 6)

    rows = [
        ("Orchestration",     "Docker Compose",               "Multi-container local deployment, zero cloud dependency", ACCENT_ORG),
        ("API Layer",         "FastAPI + Uvicorn",             "Async REST API with SQLAlchemy ORM and Alembic migrations", ACCENT_BLUE),
        ("Task Queue",        "Celery + Redis",                "Distributed async tasks; Redis as broker & result store", ACCENT_ORG),
        ("AI Workflow",       "LangGraph (state machine)",     "Directed graph of AI nodes; MemorySaver checkpointer", ACCENT_PUR),
        ("LLMs (local)",      "Ollama — 3 models",             "llama3.2:1b · phi3.5:3.8b · qwen2.5-coder:3b (no API key needed)", ACCENT_CYAN),
        ("Database",          "PostgreSQL",                    "Incident records, execution logs, learning patterns", ACCENT_GRN),
        ("Frontend",          "Streamlit",                     "Real-time dashboard, incident tracking, step progress bars", ACCENT_BLUE),
        ("CI Integration",    "GitHub Actions + PyGitHub",     "Read logs, push branches, create PRs, poll CI status", ACCENT_ORG),
        ("Testing",           "pytest — 77 tests",             "Unit + integration tests; all green before every deployment", ACCENT_GRN),
    ]

    col_headers = ["Layer", "Technology", "Description"]
    col_x = [Inches(0.25), Inches(2.5), Inches(5.5)]
    col_w = [Inches(2.2), Inches(2.9), Inches(7.3)]

    for j, (h, x, w) in enumerate(zip(col_headers, col_x, col_w)):
        add_rect(sl, x, Inches(1.2), w - Inches(0.05), Inches(0.38),
                 fill_color=RGBColor(0x00, 0x3A, 0x6E))
        add_text(sl, h, x + Inches(0.08), Inches(1.22), w, Inches(0.35),
                 font_size=12, bold=True, color=ACCENT_CYAN)

    for i, (layer, tech, desc, col) in enumerate(rows):
        y = Inches(1.6) + i * Inches(0.57)
        bg = BG_CARD if i % 2 == 0 else BG_DARK
        add_rect(sl, col_x[0], y, Inches(12.83), Inches(0.55), fill_color=bg)

        add_rect(sl, col_x[0] + Inches(0.08), y + Inches(0.18),
                 Inches(0.12), Inches(0.18), fill_color=col)

        add_text(sl, layer, col_x[0] + Inches(0.28), y + Inches(0.07),
                 col_w[0] - Inches(0.3), Inches(0.4), font_size=12, color=LIGHT_GREY)
        add_text(sl, tech, col_x[1] + Inches(0.05), y + Inches(0.07),
                 col_w[1] - Inches(0.1), Inches(0.4), font_size=12, bold=True, color=col)
        add_text(sl, desc, col_x[2] + Inches(0.05), y + Inches(0.07),
                 col_w[2] - Inches(0.1), Inches(0.4), font_size=11, color=LIGHT_GREY)

    return sl


# ─── SLIDE 7 — 9-Step LangGraph Workflow ─────────────────────────────────────

def slide_workflow(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "9-Step LangGraph Workflow", "Every incident follows the same directed graph — from submission to resolution", ACCENT_PUR)
    footer_bar(sl)
    slide_number(sl, 7)

    steps = [
        ("1", "Submission",          "Incident created\nin system",            "~0s",   ACCENT_BLUE),
        ("2", "Evidence Collection", "GitHub CI logs\ngathered",               "~3s",   ACCENT_CYAN),
        ("3", "Classification",      "Failure type\ndetected (llama3.2)",      "~5s",   ACCENT_ORG),
        ("4", "Root-Cause Analysis", "Primary cause\nfound (phi3.5)",          "~15s",  ACCENT_PUR),
        ("5", "Remediation Plan",    "Fix actions\ngenerated (qwen2.5)",       "~12s",  ACCENT_GRN),
        ("6", "Safety Validation",   "Plan safety-\nchecked (phi3.5)",         "~8s",   ACCENT_ORG),
        ("7", "Execution",           "Patch applied\nto GitHub branch",        "~10s",  ACCENT_BLUE),
        ("8", "Post-Fix Validation", "Real CI run\nverified on fix branch",    "~30s",  ACCENT_GRN),
        ("9", "Learning",            "Pattern stored\nin PostgreSQL",           "~5s",   ACCENT_CYAN),
    ]

    bw, bh = Inches(5.8), Inches(0.68)
    lx, rx = Inches(0.22), Inches(6.77)
    sy = Inches(1.35)
    gap = Inches(0.08)

    for i, (num, title, desc, timing, col) in enumerate(steps):
        if i < 5:
            x, y = lx, sy + i * (bh + gap)
        else:
            x, y = rx, sy + (i - 5) * (bh + gap)

        add_rect(sl, x, y, bw, bh,
                 fill_color=dim_color(col, 7),
                 line_color=col, line_width_pt=1.5)

        add_rect(sl, x + Inches(0.08), y + Inches(0.13), Inches(0.42), Inches(0.42),
                 fill_color=col)
        add_text(sl, num, x + Inches(0.08), y + Inches(0.1), Inches(0.42), Inches(0.42),
                 font_size=13, bold=True, color=BG_DARK, align=PP_ALIGN.CENTER)

        add_text(sl, title, x + Inches(0.6), y + Inches(0.06), Inches(3.2), Inches(0.38),
                 font_size=13, bold=True, color=col)
        add_text(sl, desc, x + Inches(0.6), y + Inches(0.4), Inches(3.1), Inches(0.28),
                 font_size=10, color=LIGHT_GREY)
        add_text(sl, timing, x + bw - Inches(1.1), y + Inches(0.2),
                 Inches(0.95), Inches(0.3), font_size=12, bold=True,
                 color=ACCENT_GRN, align=PP_ALIGN.RIGHT)

    add_rect(sl, Inches(6.55), Inches(1.35), Inches(0.04), Inches(5.5),
             fill_color=MID_GREY)

    add_text(sl, "⏱  Total typical time: ~88 seconds  |  MemorySaver checkpoint per node",
             Inches(0.22), Inches(6.8), Inches(12.89), Inches(0.35),
             font_size=12, color=MID_GREY, italic=True, align=PP_ALIGN.CENTER)

    return sl


# ─── SLIDE 8 — AI Model Routing ──────────────────────────────────────────────

def slide_ai_routing(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "AI Model Routing", "Right-sized model for each task — speed vs. reasoning vs. code", ACCENT_CYAN)
    footer_bar(sl)
    slide_number(sl, 8)

    models = [
        {
            "name": "llama3.2:1b",
            "role": "Speed Champion",
            "size": "1B parameters",
            "tasks": ["Failure Classification", "Learning Pattern Extraction"],
            "why": "Fast inference for straightforward categorisation tasks. Low resource cost.",
            "color": ACCENT_CYAN,
            "icon": "⚡",
        },
        {
            "name": "phi3.5:3.8b",
            "role": "Deep Reasoner",
            "size": "3.8B parameters",
            "tasks": ["Root-Cause Analysis", "Safety Validation"],
            "why": "Microsoft's reasoning-tuned model. Excellent at causal chains and risk assessment.",
            "color": ACCENT_PUR,
            "icon": "🔬",
        },
        {
            "name": "qwen2.5-coder:3b",
            "role": "Code Specialist",
            "size": "3B parameters",
            "tasks": ["Remediation Plan Generation", "Code Fix Authoring"],
            "why": "Alibaba's code-specific model. Understands Python, pytest, requirements.txt structure.",
            "color": ACCENT_GRN,
            "icon": "💻",
        },
    ]

    bw, bh = Inches(3.9), Inches(4.4)
    by = Inches(1.35)
    gaps = [Inches(0.3), Inches(4.5), Inches(8.7)]

    for i, m in enumerate(models):
        x = gaps[i]
        col = m["color"]
        add_rect(sl, x, by, bw, bh,
                 fill_color=dim_color(col, 6),
                 line_color=col, line_width_pt=2)

        add_text(sl, m["icon"], x + Inches(0.15), by + Inches(0.12),
                 Inches(0.6), Inches(0.55), font_size=28)
        add_text(sl, m["name"], x + Inches(0.8), by + Inches(0.18),
                 Inches(2.9), Inches(0.42), font_size=16, bold=True, color=col)
        add_text(sl, m["role"], x + Inches(0.8), by + Inches(0.58),
                 Inches(2.9), Inches(0.32), font_size=12, color=YELLOW, italic=True)
        add_text(sl, m["size"], x + Inches(0.15), by + Inches(0.95),
                 Inches(3.6), Inches(0.32), font_size=11, color=MID_GREY)

        add_rect(sl, x + Inches(0.15), by + Inches(1.25), bw - Inches(0.3), Inches(0.03),
                 fill_color=col)

        add_text(sl, "Tasks:", x + Inches(0.15), by + Inches(1.35),
                 Inches(3.6), Inches(0.32), font_size=12, bold=True, color=WHITE)
        for j, task in enumerate(m["tasks"]):
            add_text(sl, f"  › {task}",
                     x + Inches(0.15), by + Inches(1.68 + j * 0.42),
                     Inches(3.6), Inches(0.38), font_size=12, color=col)

        add_text(sl, "Why this model?",
                 x + Inches(0.15), by + Inches(2.65),
                 Inches(3.6), Inches(0.32), font_size=12, bold=True, color=WHITE)
        add_text(sl, m["why"],
                 x + Inches(0.15), by + Inches(3.0),
                 bw - Inches(0.3), Inches(1.2),
                 font_size=11, color=LIGHT_GREY, wrap=True)

    return sl


# ─── SLIDE 9 — GitHub Integration ────────────────────────────────────────────

def slide_github(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "GitHub Integration", "Safe, isolated fixes — main branch never touched directly", ACCENT_ORG)
    footer_bar(sl)
    slide_number(sl, 9)

    flow = [
        ("CI Fails on main",    "GitHub Actions run\nfails with error logs",  ACCENT_ORG),
        ("Incident Created",    "AutoFixOps receives\nthe failure signal",     ACCENT_BLUE),
        ("Unique Branch",       "autofixops/fix-{id[:8]}\ncreated from main",  ACCENT_PUR),
        ("Patch Applied",       "Fix committed\nto isolated branch",           ACCENT_GRN),
        ("CI Runs Again",       "GitHub Actions\nruns on fix branch",          ACCENT_CYAN),
        ("PR Created",          "[AutoFixOps] PR\nopened for review",          ACCENT_GRN),
    ]

    bw, bh = Inches(1.95), Inches(1.5)
    by = Inches(1.5)
    sx = Inches(0.3)

    for i, (title, desc, col) in enumerate(flow):
        x = sx + i * (bw + Inches(0.22))
        add_rect(sl, x, by, bw, bh,
                 fill_color=dim_color(col, 6),
                 line_color=col, line_width_pt=1.8)
        add_text(sl, str(i + 1), x + Inches(0.08), by + Inches(0.07),
                 Inches(0.32), Inches(0.32), font_size=13, bold=True, color=col)
        add_text(sl, title, x + Inches(0.05), by + Inches(0.38),
                 bw - Inches(0.1), Inches(0.4), font_size=13, bold=True,
                 color=col, align=PP_ALIGN.CENTER)
        add_text(sl, desc, x + Inches(0.05), by + Inches(0.82),
                 bw - Inches(0.1), Inches(0.62), font_size=11, color=LIGHT_GREY,
                 align=PP_ALIGN.CENTER, wrap=True)
        if i < len(flow) - 1:
            ax = x + bw + Inches(0.04)
            add_text(sl, "→", ax, by + Inches(0.55), Inches(0.2), Inches(0.4),
                     font_size=20, bold=True, color=ACCENT_BLUE, align=PP_ALIGN.CENTER)

    # Key safety points
    add_rect(sl, Inches(0.3), Inches(3.3), Inches(12.73), Inches(3.45),
             fill_color=BG_CARD, line_color=ACCENT_GRN, line_width_pt=1)

    add_text(sl, "🔐  Safety Guarantees",
             Inches(0.5), Inches(3.42), Inches(5), Inches(0.4),
             font_size=15, bold=True, color=ACCENT_GRN)

    points = [
        ("Branch Isolation",       "Every incident gets its own branch. main is never touched."),
        ("Real CI Validation",     "Post-fix check waits for actual GitHub Actions to pass — no fake fallback."),
        ("Safety Validator LLM",   "phi3.5 checks the remediation plan for dangerous actions before execution."),
        ("Human Reviewable PR",    "All fixes land as a PR — engineers can review, reject, or merge at will."),
        ("Idempotent Actions",     "Running the same fix twice produces the same safe outcome."),
        ("Failure Escalation",     "If the fix branch CI also fails → incident escalated, not silently resolved."),
    ]
    cx = [Inches(0.5), Inches(6.8)]
    for i, (k, v) in enumerate(points):
        x = cx[i % 2]
        y = Inches(3.9 + (i // 2) * 0.7)
        add_text(sl, f"✓  {k}:", x, y, Inches(2.2), Inches(0.35),
                 font_size=12, bold=True, color=ACCENT_GRN)
        add_text(sl, v, x + Inches(2.25), y, Inches(3.8), Inches(0.35),
                 font_size=12, color=LIGHT_GREY)

    return sl


# ─── SLIDE 10 — Remediation Actions ──────────────────────────────────────────

def slide_remediation(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Remediation Actions", "What AutoFixOps can actually fix today", ACCENT_GRN)
    footer_bar(sl)
    slide_number(sl, 10)

    actions = [
        ("FIX_PYTEST_CONFIG",   "pytest / ModuleNotFoundError",
         "Creates conftest.py with sys.path fix so test runner can import the application module.",
         "conftest.py", ACCENT_BLUE),
        ("ADD_DEPENDENCY",      "Missing Python Package",
         "Appends the missing package to requirements.txt, triggering a re-install on the fix branch CI run.",
         "requirements.txt", ACCENT_GRN),
        ("UPDATE_FILE",         "Any File Change Needed",
         "General-purpose action: creates or replaces any file in the repo with LLM-authored content.",
         "any path", ACCENT_PUR),
        ("CREATE_PULL_REQUEST", "Open PR for Review",
         "Opens a titled PR from the fix branch to main with a structured description of the applied fix.",
         "GitHub PR", ACCENT_CYAN),
        ("RESTART_CONTAINER",   "Transient Runtime Failure",
         "Graceful Docker container restart. No-op if container not reachable (keeps pipeline running).",
         "docker service", ACCENT_ORG),
    ]

    bw, bh = Inches(12.73), Inches(0.88)
    bx = Inches(0.3)
    by_start = Inches(1.35)

    for i, (action, trigger, desc, target, col) in enumerate(actions):
        y = by_start + i * (bh + Inches(0.1))
        bg = BG_CARD if i % 2 == 0 else BG_DARK
        add_rect(sl, bx, y, bw, bh, fill_color=bg, line_color=col, line_width_pt=1.2)

        add_rect(sl, bx + Inches(0.08), y + Inches(0.22), Inches(2.55), Inches(0.45),
                 fill_color=dim_color(col, 5), line_color=col, line_width_pt=1)
        add_text(sl, action, bx + Inches(0.1), y + Inches(0.22), Inches(2.55), Inches(0.45),
                 font_size=10, bold=True, color=col, align=PP_ALIGN.CENTER)

        add_text(sl, f"Trigger: {trigger}",
                 bx + Inches(2.75), y + Inches(0.05), Inches(4.5), Inches(0.38),
                 font_size=12, bold=True, color=YELLOW)
        add_text(sl, desc,
                 bx + Inches(2.75), y + Inches(0.45), Inches(7.5), Inches(0.38),
                 font_size=11, color=LIGHT_GREY)
        add_text(sl, f"📄 {target}",
                 bx + bw - Inches(1.8), y + Inches(0.22), Inches(1.6), Inches(0.38),
                 font_size=11, color=col, align=PP_ALIGN.RIGHT)

    add_text(sl, "LangGraph routes the correct action(s) based on the classification + RCA output — multiple actions can fire in sequence.",
             Inches(0.3), Inches(6.85), Inches(12.73), Inches(0.35),
             font_size=11, color=MID_GREY, italic=True, align=PP_ALIGN.CENTER)

    return sl


# ─── SLIDE 11 — Demo: Before & After ─────────────────────────────────────────

def slide_demo(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Live Demo: Before & After", "Real repo  ·  Real CI failure  ·  Real fix — no mocks", ACCENT_ORG)
    footer_bar(sl)
    slide_number(sl, 11)

    # Before panel
    add_rect(sl, Inches(0.25), Inches(1.3), Inches(6.0), Inches(5.5),
             fill_color=RGBColor(0x1A, 0x08, 0x08), line_color=ACCENT_ORG, line_width_pt=2)
    add_text(sl, "❌  BEFORE",
             Inches(0.4), Inches(1.42), Inches(5.7), Inches(0.42),
             font_size=16, bold=True, color=ACCENT_ORG)

    before_lines = [
        ("GitHub Actions workflow on main:", LIGHT_GREY, False),
        ("", WHITE, False),
        ("  tests/test_app.py::test_calculate_total FAILED", RGBColor(0xFF,0x55,0x55), True),
        ("  E  ModuleNotFoundError:", ACCENT_ORG, False),
        ("       No module named 'app'", ACCENT_ORG, False),
        ("", WHITE, False),
        ("  Root cause: sys.path does not include", LIGHT_GREY, False),
        ("  the project root — pytest cannot", LIGHT_GREY, False),
        ("  import the application module.", LIGHT_GREY, False),
        ("", WHITE, False),
        ("  CI Result: ✗ FAILURE", RGBColor(0xFF,0x44,0x44), True),
        ("  MTTR (manual): ~45 minutes", LIGHT_GREY, False),
    ]
    for j, (line, col, bold) in enumerate(before_lines):
        add_text(sl, line, Inches(0.4), Inches(1.95 + j * 0.35),
                 Inches(5.7), Inches(0.32), font_size=11, color=col, bold=bold)

    # After panel
    add_rect(sl, Inches(6.55), Inches(1.3), Inches(6.0), Inches(5.5),
             fill_color=RGBColor(0x04, 0x1A, 0x0C), line_color=ACCENT_GRN, line_width_pt=2)
    add_text(sl, "✅  AFTER  (AutoFixOps ~88s)",
             Inches(6.7), Inches(1.42), Inches(5.7), Inches(0.42),
             font_size=16, bold=True, color=ACCENT_GRN)

    after_lines = [
        ("Branch: autofixops/fix-{incident_id[:8]}", LIGHT_GREY, False),
        ("", WHITE, False),
        ("  Created: conftest.py", ACCENT_GRN, True),
        ("", WHITE, False),
        ("  import sys, os", ACCENT_CYAN, False),
        ("  sys.path.insert(0,", ACCENT_CYAN, False),
        ("    os.path.dirname(__file__))", ACCENT_CYAN, False),
        ("", WHITE, False),
        ("  GitHub Actions on fix branch:", LIGHT_GREY, False),
        ("  test_calculate_total  PASSED ✓", ACCENT_GRN, True),
        ("", WHITE, False),
        ("  CI Result: ✓ PASSING", ACCENT_GRN, True),
        ("  MTTR (AutoFixOps): ~88 seconds", ACCENT_CYAN, False),
    ]
    for j, (line, col, bold) in enumerate(after_lines):
        add_text(sl, line, Inches(6.7), Inches(1.95 + j * 0.35),
                 Inches(5.7), Inches(0.32), font_size=11, color=col, bold=bold)

    add_text(sl, "VS", Inches(5.95), Inches(3.8), Inches(0.6), Inches(0.6),
             font_size=22, bold=True, color=MID_GREY, align=PP_ALIGN.CENTER)

    return sl


# ─── SLIDE 12 — Dashboard & Frontend ─────────────────────────────────────────

def slide_frontend(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Dashboard & Frontend", "Streamlit UI — incident submission, real-time tracking, history", ACCENT_BLUE)
    footer_bar(sl)
    slide_number(sl, 12)

    features = [
        ("📋  Submit Incident",
         "Fill in repo, branch, failure type, log snippet. One click sends to FastAPI → Celery.",
         ACCENT_BLUE),
        ("🔄  Track Incident (real-time)",
         "Auto-navigates to tracking view after submit. 9-step progress bars refresh every 3 s.",
         ACCENT_PUR),
        ("⏱  Step Timing Bars",
         "Each LangGraph node shows expected duration + live elapsed time bar, so the user knows what's happening.",
         ACCENT_CYAN),
        ("🗂  Incident History",
         "All past incidents with status (INVESTIGATING → RESOLVED / ESCALATED), timestamps, and PR links.",
         ACCENT_GRN),
        ("⚙️  Repo Defaults",
         "Branch, owner, and repo pre-filled from saved defaults — no repeated form entry.",
         ACCENT_ORG),
    ]

    bw, bh = Inches(12.73), Inches(0.92)
    bx = Inches(0.3)

    for i, (title, desc, col) in enumerate(features):
        y = Inches(1.35) + i * (bh + Inches(0.08))
        add_rect(sl, bx, y, bw, bh,
                 fill_color=dim_color(col, 7),
                 line_color=col, line_width_pt=1.5)
        add_text(sl, title, bx + Inches(0.15), y + Inches(0.08),
                 Inches(4.5), Inches(0.42), font_size=14, bold=True, color=col)
        add_text(sl, desc, bx + Inches(4.7), y + Inches(0.1),
                 Inches(7.8), Inches(0.72), font_size=12, color=LIGHT_GREY, wrap=True)

    add_text(sl, "No authentication required — open dashboard for easy demo access.",
             Inches(0.3), Inches(6.85), Inches(12.73), Inches(0.32),
             font_size=11, color=MID_GREY, italic=True, align=PP_ALIGN.CENTER)

    return sl


# ─── SLIDE 13 — Real-Time Tracking ───────────────────────────────────────────

def slide_realtime(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Real-Time Step Tracking", "Users see exactly what AutoFixOps is doing — and how long each step takes", ACCENT_CYAN)
    footer_bar(sl)
    slide_number(sl, 13)

    steps_demo = [
        ("1. Submission",          "Complete",      1.0,   ACCENT_GRN,  "0s"),
        ("2. Evidence Collection", "Complete",      1.0,   ACCENT_GRN,  "3s"),
        ("3. Classification",      "Complete",      1.0,   ACCENT_GRN,  "5s"),
        ("4. Root-Cause Analysis", "In Progress",   0.65,  ACCENT_BLUE, "15s"),
        ("5. Remediation Plan",    "Pending",       0.0,   MID_GREY,    "12s"),
        ("6. Safety Validation",   "Pending",       0.0,   MID_GREY,    "8s"),
        ("7. Execution",           "Pending",       0.0,   MID_GREY,    "10s"),
        ("8. Post-Fix Validation", "Pending",       0.0,   MID_GREY,    "30s"),
        ("9. Learning",            "Pending",       0.0,   MID_GREY,    "5s"),
    ]

    bar_bx  = Inches(0.3)
    bar_w   = Inches(12.73)
    bar_h   = Inches(0.58)
    label_w = Inches(3.2)
    prog_x  = bar_bx + label_w + Inches(0.1)
    prog_w  = Inches(8.5)
    time_w  = Inches(0.9)

    add_text(sl, "Step",     bar_bx,                Inches(1.2), label_w,  Inches(0.3), font_size=11, bold=True, color=ACCENT_CYAN)
    add_text(sl, "Progress", prog_x,                Inches(1.2), prog_w,   Inches(0.3), font_size=11, bold=True, color=ACCENT_CYAN)
    add_text(sl, "ETA",      prog_x + prog_w + Inches(0.1), Inches(1.2), time_w, Inches(0.3), font_size=11, bold=True, color=ACCENT_CYAN)

    add_rect(sl, bar_bx, Inches(1.5), bar_w, Inches(0.03), fill_color=MID_GREY)

    for i, (name, status, pct, col, eta) in enumerate(steps_demo):
        y = Inches(1.6) + i * (bar_h + Inches(0.04))
        bg = BG_CARD if i % 2 == 0 else BG_DARK
        add_rect(sl, bar_bx, y, bar_w, bar_h, fill_color=bg)

        add_text(sl, name, bar_bx + Inches(0.1), y + Inches(0.12),
                 label_w - Inches(0.1), Inches(0.35), font_size=12,
                 color=col if status != "Pending" else MID_GREY, bold=(status == "In Progress"))

        track_h = Inches(0.2)
        track_y = y + (bar_h - track_h) / 2
        add_rect(sl, prog_x, track_y, prog_w, track_h,
                 fill_color=RGBColor(0x1A, 0x2A, 0x3A))

        if pct > 0:
            fill_w = int(prog_w * pct)
            fill_col = ACCENT_GRN if status == "Complete" else ACCENT_BLUE
            add_rect(sl, prog_x, track_y, fill_w, track_h, fill_color=fill_col)

        if pct > 0:
            pct_label = "100%" if status == "Complete" else f"{int(pct*100)}%"
            add_text(sl, pct_label, prog_x + fill_w + Inches(0.05), y + Inches(0.12),
                     Inches(0.6), Inches(0.35), font_size=10, color=col)

        if status == "Complete":
            badge_col = ACCENT_GRN
        elif status == "In Progress":
            badge_col = ACCENT_BLUE
        else:
            badge_col = MID_GREY
        add_text(sl, status, prog_x + prog_w - Inches(1.2), y + Inches(0.12),
                 Inches(1.1), Inches(0.35), font_size=10, color=badge_col, align=PP_ALIGN.RIGHT)

        add_text(sl, eta, prog_x + prog_w + Inches(0.1), y + Inches(0.12),
                 time_w, Inches(0.35), font_size=11, color=ACCENT_CYAN, bold=True)

    return sl


# ─── SLIDE 14 — Results & Metrics ────────────────────────────────────────────

def slide_results(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "Results & Metrics", "Measured outcomes from the AutoFixOps implementation", ACCENT_GRN)
    footer_bar(sl)
    slide_number(sl, 14)

    metrics = [
        ("77",        "Tests Passing",           "100% pass rate\nacross all components",          ACCENT_GRN,  "✓"),
        ("~88s",      "Mean Auto-MTTR",           "From alert to\nRESOLVED status",                 ACCENT_CYAN, "⚡"),
        ("9",         "LangGraph Nodes",          "Fully automated\nend-to-end pipeline",            ACCENT_PUR,  "🔗"),
        ("3",         "Local LLMs",               "No API keys,\nno cloud cost",                    ACCENT_ORG,  "🤖"),
        ("0",         "main Branch Touches",      "Every fix on\nan isolated branch",               ACCENT_GRN,  "🔐"),
        ("∞",         "Concurrent Incidents",     "Celery scales\nworkers horizontally",            ACCENT_BLUE, "∞"),
    ]

    bw, bh = Inches(3.9), Inches(2.3)
    positions = [
        (Inches(0.3),  Inches(1.4)),
        (Inches(4.5),  Inches(1.4)),
        (Inches(8.7),  Inches(1.4)),
        (Inches(0.3),  Inches(3.9)),
        (Inches(4.5),  Inches(3.9)),
        (Inches(8.7),  Inches(3.9)),
    ]

    for (metric, label, desc, col, icon), (x, y) in zip(metrics, positions):
        add_rect(sl, x, y, bw, bh,
                 fill_color=dim_color(col, 6),
                 line_color=col, line_width_pt=1.8)
        add_text(sl, icon, x + Inches(0.15), y + Inches(0.12),
                 Inches(0.7), Inches(0.5), font_size=22)
        add_text(sl, metric, x + Inches(0.9), y + Inches(0.1),
                 Inches(2.8), Inches(0.72), font_size=42, bold=True,
                 color=col, align=PP_ALIGN.CENTER)
        add_text(sl, label, x + Inches(0.1), y + Inches(0.88),
                 bw - Inches(0.2), Inches(0.38), font_size=13, bold=True,
                 color=WHITE, align=PP_ALIGN.CENTER)
        add_text(sl, desc, x + Inches(0.1), y + Inches(1.3),
                 bw - Inches(0.2), Inches(0.85), font_size=11, color=LIGHT_GREY,
                 align=PP_ALIGN.CENTER, wrap=True)

    return sl


# ─── SLIDE 15 — Learning System ──────────────────────────────────────────────

def slide_learning(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    slide_header(sl, "The Learning System", "AutoFixOps remembers — and gets faster with every incident", ACCENT_PUR)
    footer_bar(sl)
    slide_number(sl, 15)

    cycle_items = [
        (Inches(5.0), Inches(1.4),  "Incident\nOccurs",    ACCENT_ORG),
        (Inches(9.5), Inches(2.5),  "RCA +\nRemediation",  ACCENT_BLUE),
        (Inches(9.0), Inches(4.8),  "Pattern\nExtracted",  ACCENT_CYAN),
        (Inches(5.0), Inches(5.8),  "Stored in\nPostgreSQL",ACCENT_GRN),
        (Inches(1.0), Inches(4.8),  "Future\nLookup",      ACCENT_PUR),
        (Inches(0.8), Inches(2.5),  "Faster Fix\nNext Time",ACCENT_GRN),
    ]

    node_w, node_h = Inches(2.0), Inches(0.85)
    for (x, y, label, col) in cycle_items:
        add_rect(sl, x, y, node_w, node_h,
                 fill_color=dim_color(col, 5),
                 line_color=col, line_width_pt=2)
        add_text(sl, label, x, y, node_w, node_h,
                 font_size=13, bold=True, color=col, align=PP_ALIGN.CENTER, wrap=True)

    arrows = [
        (Inches(7.0),  Inches(1.82), "→", ACCENT_ORG),
        (Inches(9.85), Inches(3.55), "↓", ACCENT_BLUE),
        (Inches(7.3),  Inches(5.65), "←", ACCENT_CYAN),
        (Inches(3.0),  Inches(5.65), "←", ACCENT_GRN),
        (Inches(1.5),  Inches(4.5),  "↑", ACCENT_PUR),
        (Inches(3.0),  Inches(2.6),  "←", ACCENT_GRN),
    ]
    for (x, y, arrow, col) in arrows:
        add_text(sl, arrow, x, y, Inches(0.5), Inches(0.5),
                 font_size=22, bold=True, color=col, align=PP_ALIGN.CENTER)

    add_rect(sl, Inches(0.25), Inches(3.0), Inches(3.8), Inches(4.1),
             fill_color=BG_CARD, line_color=ACCENT_PUR, line_width_pt=1)
    add_text(sl, "📦 What Gets Stored",
             Inches(0.4), Inches(3.1), Inches(3.5), Inches(0.38),
             font_size=13, bold=True, color=ACCENT_PUR)

    stored = [
        "Failure type pattern",
        "Inferred root cause",
        "Remediation action(s) used",
        "Confidence score",
        "Timestamp & repo context",
        "llama3.2:1b extracts the pattern",
    ]
    for i, item in enumerate(stored):
        add_text(sl, f"  • {item}",
                 Inches(0.4), Inches(3.55 + i * 0.48),
                 Inches(3.5), Inches(0.42), font_size=11, color=LIGHT_GREY)

    add_text(sl, "Result: Recurring patterns are resolved faster with increasing confidence over time.",
             Inches(0.3), Inches(6.85), Inches(12.73), Inches(0.32),
             font_size=11, color=MID_GREY, italic=True, align=PP_ALIGN.CENTER)

    return sl


# ─── SLIDE 16 — Conclusion ────────────────────────────────────────────────────

def slide_conclusion(prs):
    sl = blank_slide(prs)
    fill_bg(sl, BG_DARK)
    add_rect(sl, Inches(0), Inches(0), SLIDE_W, Inches(0.07), fill_color=ACCENT_BLUE)
    slide_number(sl, 16)
    footer_bar(sl)

    add_text(sl, "AutoFixOps",
             Inches(1.5), Inches(0.3), Inches(10), Inches(1.0),
             font_size=52, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_text(sl, "Autonomous CI/CD Pipeline Remediation",
             Inches(1.5), Inches(1.2), Inches(10), Inches(0.5),
             font_size=22, color=ACCENT_CYAN, align=PP_ALIGN.CENTER)

    add_rect(sl, Inches(3.5), Inches(1.82), Inches(6.33), Inches(0.04),
             fill_color=ACCENT_BLUE)

    bullets_l = [
        ("🔗", "LangGraph", "9-node directed AI workflow"),
        ("🤖", "3 Local LLMs", "Classification · RCA · Code generation"),
        ("🐳", "Docker Compose", "5 services, zero cloud dependency"),
        ("⚡", "~88s MTTR",    "From alert to RESOLVED automatically"),
    ]
    bullets_r = [
        ("✅", "Real Validation", "Actual GitHub Actions CI, not mocked"),
        ("🔐", "Safe by Design",  "Branch isolation + safety LLM check"),
        ("♻️", "Self-Learning",   "Pattern DB prevents repeat failures"),
        ("📊", "Live Dashboard",  "Real-time step tracking with Streamlit"),
    ]

    for i, (icon, title, desc) in enumerate(bullets_l):
        y = Inches(2.1) + i * Inches(0.88)
        add_rect(sl, Inches(0.3), y, Inches(6.0), Inches(0.78),
                 fill_color=BG_CARD, line_color=ACCENT_BLUE, line_width_pt=1)
        add_text(sl, icon, Inches(0.4), y + Inches(0.15), Inches(0.45), Inches(0.45), font_size=20)
        add_text(sl, title, Inches(0.9), y + Inches(0.08), Inches(2.0), Inches(0.35),
                 font_size=14, bold=True, color=ACCENT_BLUE)
        add_text(sl, desc, Inches(0.9), y + Inches(0.44), Inches(5.2), Inches(0.28),
                 font_size=11, color=LIGHT_GREY)

    for i, (icon, title, desc) in enumerate(bullets_r):
        y = Inches(2.1) + i * Inches(0.88)
        add_rect(sl, Inches(6.73), y, Inches(6.0), Inches(0.78),
                 fill_color=BG_CARD, line_color=ACCENT_GRN, line_width_pt=1)
        add_text(sl, icon, Inches(6.83), y + Inches(0.15), Inches(0.45), Inches(0.45), font_size=20)
        add_text(sl, title, Inches(7.35), y + Inches(0.08), Inches(2.0), Inches(0.35),
                 font_size=14, bold=True, color=ACCENT_GRN)
        add_text(sl, desc, Inches(7.35), y + Inches(0.44), Inches(5.2), Inches(0.28),
                 font_size=11, color=LIGHT_GREY)

    add_text(sl, "Thank You  🎉",
             Inches(1.5), Inches(5.65), Inches(10), Inches(0.6),
             font_size=30, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_text(sl, "Questions welcome",
             Inches(1.5), Inches(6.2), Inches(10), Inches(0.38),
             font_size=16, color=MID_GREY, align=PP_ALIGN.CENTER)

    return sl


# ─── Main ─────────────────────────────────────────────────────────────────────

def main():
    prs = new_prs()

    slide_title(prs)        # Slide 1
    slide_problem(prs)      # Slide 2
    slide_research(prs)     # Slide 3 (NEW)
    slide_solution(prs)     # Slide 4
    slide_architecture(prs) # Slide 5
    slide_tech_stack(prs)   # Slide 6
    slide_workflow(prs)     # Slide 7
    slide_ai_routing(prs)   # Slide 8
    slide_github(prs)       # Slide 9
    slide_remediation(prs)  # Slide 10
    slide_demo(prs)         # Slide 11
    slide_frontend(prs)     # Slide 12
    slide_realtime(prs)     # Slide 13
    slide_results(prs)      # Slide 14
    slide_learning(prs)     # Slide 15
    slide_conclusion(prs)   # Slide 16

    out = "/home/deepak/Desktop/AutoFixOps/AutoFixOps_Presentation.pptx"
    prs.save(out)
    print(f"✅  Saved → {out}")
    print(f"   Slides: {len(prs.slides)}")


if __name__ == "__main__":
    main()

