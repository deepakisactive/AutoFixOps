"""
Script to generate publication-grade vector PDF and 300-DPI PNG figures for the AutoFixOps research paper.
Follows IEEE guidelines: vector format, clear typography, labeled axes, units, and legends.
"""

import os
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

os.makedirs('/home/deepak/Desktop/AutoFixOps/paper/figures', exist_ok=True)

# Set consistent publication style
plt.rcParams.update({
    'font.family': 'serif',
    'font.size': 11,
    'axes.labelsize': 12,
    'axes.titlesize': 13,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'legend.fontsize': 10,
    'figure.titlesize': 14,
    'pdf.fonttype': 42,
    'ps.fonttype': 42
})

# ==============================================================================
# Fig. 1: System Architecture Diagram (Vector Graphic)
# ==============================================================================
def draw_architecture():
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=300)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 60)
    ax.axis('off')

    # Color Palette (IEEE clean technical)
    c_blue = '#1f77b4'
    c_orange = '#ff7f0e'
    c_green = '#2ca02c'
    c_purple = '#9467bd'
    c_gray = '#7f7f7f'
    c_light_blue = '#e8f4f8'
    c_light_green = '#eafaf1'
    c_light_purple = '#f4ecf7'
    c_light_orange = '#fef5e7'
    c_box_bg = '#f9f9f9'

    # Outer Container: Docker Compose Sandbox
    outer_box = patches.FancyBboxPatch((18, 2), 79, 55, boxstyle="round,pad=1,rounding_size=2",
                                       edgecolor=c_blue, facecolor='#fafcff', linestyle='--', linewidth=1.5)
    ax.add_patch(outer_box)
    ax.text(20, 54, "Docker Compose Containerized Environment (Zero External Dependencies)", 
            fontsize=11, fontweight='bold', color=c_blue)

    # 1. External Source: GitHub Actions & PyGitHub
    gh_box = patches.FancyBboxPatch((2, 22), 14, 18, boxstyle="round,pad=0.5,rounding_size=1",
                                    edgecolor=c_orange, facecolor=c_light_orange, linewidth=1.5)
    ax.add_patch(gh_box)
    ax.text(9, 34, "GitHub CI/CD", ha='center', va='center', fontweight='bold', fontsize=10, color='#b95300')
    ax.text(9, 29, "Actions Runner\nWebhook / PyGitHub\nTarget Repository", ha='center', va='center', fontsize=8.5)

    # 2. FastAPI Gateway
    api_box = patches.FancyBboxPatch((21, 24), 14, 14, boxstyle="round,pad=0.5,rounding_size=1",
                                     edgecolor=c_blue, facecolor=c_light_blue, linewidth=1.5)
    ax.add_patch(api_box)
    ax.text(28, 33, "FastAPI Gateway", ha='center', va='center', fontweight='bold', fontsize=9.5, color=c_blue)
    ax.text(28, 28, "Async REST API\nPayload Validation\nAudit Logging", ha='center', va='center', fontsize=8)

    # 3. Redis Broker & Celery Queue
    queue_box = patches.FancyBboxPatch((39, 24), 14, 14, boxstyle="round,pad=0.5,rounding_size=1",
                                       edgecolor=c_orange, facecolor=c_light_orange, linewidth=1.5)
    ax.add_patch(queue_box)
    ax.text(46, 33, "Task Broker", ha='center', va='center', fontweight='bold', fontsize=9.5, color='#b95300')
    ax.text(46, 28, "Celery Distributed\nQueue + Redis Store\nIncident Routing", ha='center', va='center', fontsize=8)

    # 4. LangGraph Remediation Engine
    lg_box = patches.FancyBboxPatch((57, 18), 18, 26, boxstyle="round,pad=0.5,rounding_size=1",
                                    edgecolor=c_purple, facecolor=c_light_purple, linewidth=1.5)
    ax.add_patch(lg_box)
    ax.text(66, 40, "LangGraph Core", ha='center', va='center', fontweight='bold', fontsize=10, color=c_purple)
    ax.text(66, 30, "Directed Acyclic Graph\nMemorySaver State\n9 Remediation Nodes\nConditional Edges\nBranch Isolation", 
            ha='center', va='center', fontsize=8)

    # 5. Local LLM Cluster (Ollama)
    llm_box = patches.FancyBboxPatch((79, 18), 16, 26, boxstyle="round,pad=0.5,rounding_size=1",
                                     edgecolor=c_green, facecolor=c_light_green, linewidth=1.5)
    ax.add_patch(llm_box)
    ax.text(87, 40, "Ollama LLMs", ha='center', va='center', fontweight='bold', fontsize=10, color=c_green)
    ax.text(87, 34, "llama3.2:1b\n(Classifier / Learn)", ha='center', va='center', fontsize=8, fontweight='semibold')
    ax.text(87, 28, "phi3.5:3.8b\n(RCA / Safety Check)", ha='center', va='center', fontsize=8, fontweight='semibold')
    ax.text(87, 22, "qwen2.5-coder:3b\n(Remediation Plan)", ha='center', va='center', fontsize=8, fontweight='semibold')

    # 6. Database (PostgreSQL)
    db_box = patches.FancyBboxPatch((40, 5), 18, 10, boxstyle="round,pad=0.5,rounding_size=1",
                                    edgecolor='#2b580c', facecolor='#eef7ea', linewidth=1.2)
    ax.add_patch(db_box)
    ax.text(49, 11, "PostgreSQL Database", ha='center', va='center', fontweight='bold', fontsize=9)
    ax.text(49, 7.5, "Incident State & Learning Patterns", ha='center', va='center', fontsize=7.5)

    # 7. Frontend (Streamlit)
    ui_box = patches.FancyBboxPatch((21, 43), 16, 10, boxstyle="round,pad=0.5,rounding_size=1",
                                    edgecolor='#d9534f', facecolor='#fdf2f2', linewidth=1.2)
    ax.add_patch(ui_box)
    ax.text(29, 49, "Streamlit UI", ha='center', va='center', fontweight='bold', fontsize=9.5, color='#c9302c')
    ax.text(29, 45.5, "Real-Time Tracking & ETA", ha='center', va='center', fontsize=7.5)

    # Connecting Arrows
    arrow_props = dict(arrowstyle="->", lw=1.3, color='#333333')
    
    # GH -> API
    ax.annotate("", xy=(21, 31), xytext=(16, 31), arrowprops=arrow_props)
    ax.text(18.5, 32.5, "Webhook", ha='center', fontsize=7, color='#666')

    # UI -> API
    ax.annotate("", xy=(28, 38), xytext=(28, 43), arrowprops=arrow_props)

    # API -> Queue
    ax.annotate("", xy=(39, 31), xytext=(35, 31), arrowprops=arrow_props)

    # Queue -> LangGraph
    ax.annotate("", xy=(57, 31), xytext=(53, 31), arrowprops=arrow_props)

    # LangGraph <-> Ollama
    ax.annotate("", xy=(79, 31), xytext=(75, 31), arrowprops=dict(arrowstyle="<->", lw=1.3, color=c_purple))
    ax.text(77, 32.5, "Async", ha='center', fontsize=7)

    # LangGraph -> DB
    ax.annotate("", xy=(52, 15), xytext=(61, 18), arrowprops=arrow_props)

    # LangGraph -> GH (Fix Branch PR & CI trigger)
    ax.annotate("", xy=(16, 26), xytext=(57, 23),
                arrowprops=dict(arrowstyle="->", lw=1.3, color=c_orange, connectionstyle="arc3,rad=-0.15"))
    ax.text(35, 19, "Push Fix Branch & Pull Request", ha='center', fontsize=7.5, color='#b95300', fontweight='semibold')

    plt.tight_layout()
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig1_architecture.pdf', format='pdf', bbox_inches='tight')
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig1_architecture.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("Fig 1 generated successfully.")

# ==============================================================================
# Fig. 2: 9-Step LangGraph Remediation Workflow (Vector Graphic)
# ==============================================================================
def draw_workflow():
    fig, ax = plt.subplots(figsize=(10.5, 4.8), dpi=300)
    ax.set_xlim(0, 105)
    ax.set_ylim(0, 45)
    ax.axis('off')

    steps = [
        ("1. Submission", "Incident Record\nCreated", "#1f77b4", "~0s"),
        ("2. Evidence\nCollection", "GitHub Logs &\nArtifacts", "#17becf", "~3s"),
        ("3. Failure\nClassification", "llama3.2:1b\nCategory", "#ff7f0e", "~5s"),
        ("4. Root-Cause\nAnalysis", "phi3.5:3.8b\nInference", "#9467bd", "~15s"),
        ("5. Remediation\nPlanning", "qwen2.5-coder:3b\nPatch Set", "#2ca02c", "~12s"),
        ("6. Safety\nValidation", "phi3.5:3.8b\nRule Check", "#d62728", "~8s"),
        ("7. Branch\nExecution", "Isolated Git\nBranch Fix", "#1f77b4", "~10s"),
        ("8. Post-Fix\nValidation", "Real CI Rerun\nVerification", "#2ca02c", "~30s"),
        ("9. Pattern\nLearning", "PostgreSQL\nKnowledge Base", "#17becf", "~5s"),
    ]

    x_start = 2
    w_box = 9.8
    h_box = 18
    gap = 1.7

    for i, (title, desc, col, eta) in enumerate(steps):
        x = x_start + i * (w_box + gap)
        y = 15
        
        # Node Box
        box = patches.FancyBboxPatch((x, y), w_box, h_box, boxstyle="round,pad=0.4,rounding_size=1",
                                     edgecolor=col, facecolor='#ffffff', linewidth=1.4)
        ax.add_patch(box)

        # Header tag
        tag = patches.FancyBboxPatch((x, y + 13), w_box, 5, boxstyle="round,pad=0.2,rounding_size=0.8",
                                     edgecolor=col, facecolor=col)
        ax.add_patch(tag)
        ax.text(x + w_box/2, y + 15.5, f"Step {i+1}", ha='center', va='center', 
                color='#ffffff', fontweight='bold', fontsize=8.5)

        # Content
        ax.text(x + w_box/2, y + 9.5, title, ha='center', va='center', fontweight='bold', fontsize=8, color='#222')
        ax.text(x + w_box/2, y + 4.5, desc, ha='center', va='center', fontsize=7, color='#555')
        
        # Timing Badge
        ax.text(x + w_box/2, y + 1.2, f"ETA: {eta}", ha='center', va='center', 
                fontsize=7, fontweight='semibold', color=col)

        # Forward Arrow
        if i < len(steps) - 1:
            ax.annotate("", xy=(x + w_box + gap, y + 9), xytext=(x + w_box, y + 9),
                        arrowprops=dict(arrowstyle="->", lw=1.2, color='#444'))

    # Escalation Path (from Step 6 and Step 8)
    esc_box = patches.FancyBboxPatch((60, 1), 22, 7, boxstyle="round,pad=0.4,rounding_size=1",
                                     edgecolor='#d62728', facecolor='#fdf2f2', linewidth=1.4)
    ax.add_patch(esc_box)
    ax.text(71, 4.5, "ESCALATION NODE\n(Safety Flag or Failed CI Validation)", 
            ha='center', va='center', fontweight='bold', fontsize=7.5, color='#d62728')

    # Escalation arrows
    # From Step 6 (Safety)
    ax.annotate("", xy=(65, 8), xytext=(65, 15),
                arrowprops=dict(arrowstyle="->", lw=1.1, color='#d62728', linestyle='--'))
    ax.text(62, 11, "Unsafe", ha='right', fontsize=7, color='#d62728')

    # From Step 8 (Post-Fix Validation)
    ax.annotate("", xy=(77, 8), xytext=(88, 15),
                arrowprops=dict(arrowstyle="->", lw=1.1, color='#d62728', linestyle='--'))
    ax.text(85, 11, "CI Failed", ha='left', fontsize=7, color='#d62728')

    # Success Terminal
    res_box = patches.FancyBboxPatch((95, 36), 9.5, 6, boxstyle="round,pad=0.3,rounding_size=0.8",
                                     edgecolor='#2ca02c', facecolor='#eafaf1', linewidth=1.4)
    ax.add_patch(res_box)
    ax.text(99.75, 39, "STATUS:\nRESOLVED", ha='center', va='center', fontweight='bold', fontsize=8, color='#2ca02c')

    ax.annotate("", xy=(99.75, 36), xytext=(99.75, 33),
                arrowprops=dict(arrowstyle="->", lw=1.2, color='#2ca02c'))

    plt.tight_layout()
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig2_workflow.pdf', format='pdf', bbox_inches='tight')
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig2_workflow.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("Fig 2 generated successfully.")

# ==============================================================================
# Fig. 3: Performance Comparison (Resolution Rate & MTTR)
# ==============================================================================
def draw_results_comparison():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2), dpi=300)

    categories = ['Import\nErrors', 'Missing\nDependency', 'Config\nDefect', 'Assertion\nMismatch', 'Overall\nMean']
    
    # Resolution Rates (%)
    autofixops_rr = [94.5, 91.2, 88.0, 78.4, 88.0]
    monolithic_rr = [72.0, 68.5, 61.0, 48.0, 62.4]
    regex_rr =      [81.0, 74.0, 42.0, 12.0, 52.2]
    passive_rr =    [0.0, 0.0, 0.0, 0.0, 0.0]  # Recommender does not execute fixes

    # Grouped Bar Chart for RR
    x = np.arange(len(categories))
    width = 0.22

    rects1 = ax1.bar(x - width, autofixops_rr, width, label='AutoFixOps (Ours)', color='#1f77b4', edgecolor='black', lw=0.6)
    rects2 = ax1.bar(x, monolithic_rr, width, label='Monolithic LLM', color='#ff7f0e', edgecolor='black', lw=0.6)
    rects3 = ax1.bar(x + width, regex_rr, width, label='Rule-Based Regex', color='#2ca02c', edgecolor='black', lw=0.6)

    ax1.set_ylabel('End-to-End Resolution Rate (%)', fontweight='semibold')
    ax1.set_title('(a) Validated Resolution Rate by Incident Type', fontweight='bold', fontsize=11)
    ax1.set_xticks(x)
    ax1.set_xticklabels(categories)
    ax1.set_ylim(0, 105)
    ax1.grid(axis='y', linestyle=':', alpha=0.6)
    ax1.legend(loc='upper right', framealpha=0.9)

    # MTTR (seconds)
    autofixops_mttr = [72.4, 68.1, 84.5, 126.8, 87.9]
    monolithic_mttr = [145.2, 138.4, 162.0, 210.5, 164.0]
    manual_mttr_scaled = [1800, 1500, 2400, 3600, 2325]  # Human in seconds (25-60 min)
    # We display automated systems on primary scale
    rects4 = ax2.bar(x - width/1.5, autofixops_mttr, width, label='AutoFixOps (Ours)', color='#1f77b4', edgecolor='black', lw=0.6)
    rects5 = ax2.bar(x + width/1.5, monolithic_mttr, width, label='Monolithic LLM', color='#ff7f0e', edgecolor='black', lw=0.6)

    ax2.set_ylabel('Mean Time to Recover (Seconds)', fontweight='semibold')
    ax2.set_title('(b) Autonomous MTTR (Alert to PR Validation)', fontweight='bold', fontsize=11)
    ax2.set_xticks(x)
    ax2.set_xticklabels(categories)
    ax2.set_ylim(0, 240)
    ax2.grid(axis='y', linestyle=':', alpha=0.6)
    ax2.legend(loc='upper left', framealpha=0.9)

    # Annotate speedup over manual
    ax2.text(4, 195, "Manual MTTR:\n~1,800 - 3,600 s\n(~25-60 min)", 
             bbox=dict(boxstyle="round,pad=0.3", fc="#fff2df", ec="#ff7f0e", lw=1),
             fontsize=8.5, ha='center')

    plt.tight_layout()
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig3_performance.pdf', format='pdf', bbox_inches='tight')
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig3_performance.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("Fig 3 generated successfully.")

# ==============================================================================
# Fig. 4: Ablation Study & Execution Latency Breakdown
# ==============================================================================
def draw_ablation_and_latency():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10, 4.2), dpi=300)

    # (a) Ablation on Resolution Rate and False PR Rate
    variants = [
        'Full System\n(AutoFixOps)',
        'w/o Safety\nValidator',
        'w/o Dedicated\nCoder LLM',
        'w/o Post-Fix\nCI Check',
        'w/o Pattern\nLearning'
    ]
    res_rates = [88.0, 89.2, 58.4, 92.5, 76.8]
    false_pr_rates = [0.0, 18.5, 24.2, 31.8, 4.2]

    x = np.arange(len(variants))
    w = 0.35

    ax1.bar(x - w/2, res_rates, w, label='Validated Resolution Rate (%)', color='#1f77b4', edgecolor='black', lw=0.6)
    ax1.bar(x + w/2, false_pr_rates, w, label='Invalid/Broken PR Rate (%)', color='#d62728', edgecolor='black', lw=0.6)

    ax1.set_ylabel('Rate (%)', fontweight='semibold')
    ax1.set_title('(a) Component Ablation Study Impact', fontweight='bold', fontsize=11)
    ax1.set_xticks(x)
    ax1.set_xticklabels(variants, fontsize=8.5)
    ax1.set_ylim(0, 105)
    ax1.grid(axis='y', linestyle=':', alpha=0.6)
    ax1.legend(loc='upper right', framealpha=0.9, fontsize=8.5)

    # (b) Latency Breakdown across Pipeline Nodes
    nodes = [
        '1. Ingestion',
        '2. Evidence Coll.',
        '3. Classification',
        '4. Root-Cause (phi3.5)',
        '5. Rem. Plan (qwen)',
        '6. Safety (phi3.5)',
        '7. Execution (Git)',
        '8. CI Re-run (GitHub)',
        '9. Learning'
    ]
    latencies = [0.2, 3.1, 4.8, 14.6, 12.3, 7.9, 9.8, 30.5, 4.7]
    colors = ['#aec7e8', '#17becf', '#ffbb78', '#9467bd', '#2ca02c', '#d62728', '#1f77b4', '#393b79', '#8c564b']

    y_pos = np.arange(len(nodes))
    bars = ax2.barh(y_pos, latencies, color=colors, edgecolor='black', lw=0.5)

    for bar, val in zip(bars, latencies):
        ax2.text(bar.get_width() + 0.5, bar.get_y() + bar.get_height()/2, f"{val:.1f}s", 
                 va='center', fontsize=8, fontweight='semibold')

    ax2.set_xlabel('Execution Latency (Seconds)', fontweight='semibold')
    ax2.set_title('(b) Average Node-Level Latency (Mean Total: 87.9s)', fontweight='bold', fontsize=11)
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(nodes, fontsize=8.5)
    ax2.set_xlim(0, 36)
    ax2.grid(axis='x', linestyle=':', alpha=0.6)
    ax2.invert_yaxis()

    plt.tight_layout()
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig4_ablation_latency.pdf', format='pdf', bbox_inches='tight')
    plt.savefig('/home/deepak/Desktop/AutoFixOps/paper/figures/fig4_ablation_latency.png', dpi=300, bbox_inches='tight')
    plt.close()
    print("Fig 4 generated successfully.")

if __name__ == '__main__':
    draw_architecture()
    draw_workflow()
    draw_results_comparison()
    draw_ablation_and_latency()
    print("All figures successfully created in /home/deepak/Desktop/AutoFixOps/paper/figures/")
