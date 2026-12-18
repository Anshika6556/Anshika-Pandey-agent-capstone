"""RepoPilot dashboard. Run from project root: python -m streamlit run src/app.py."""
import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import streamlit as st
from src.config import ROOT, MODEL, default_repo, langfuse_enabled, get_langfuse
from src.agent.graph import triage

# 1. Page and visual styling (presentation only).
st.set_page_config(
    page_title="RepoPilot AI", page_icon="🔎", layout="wide",
    initial_sidebar_state="expanded",
)
st.markdown("""
<style>
    .stApp { background: linear-gradient(135deg, #f4f8f7, #e9f3f1); }
    [data-testid="stMainBlockContainer"], .block-container {
        max-width: 1500px; padding: 2.1rem 2.2rem 2.2rem;
    }
    [data-testid="stHeader"] { background: transparent; }
    [data-testid="stSidebar"] {
        background: linear-gradient(155deg, #102b2e, #1a4442);
        border-right: 1px solid #315451;
    }
    [data-testid="stSidebar"] [data-testid="stSidebarContent"] {
        color: #eef8f6;
    }
    [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
        color: #f4fcfa; letter-spacing: -.02em;
    }
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
        color: #b6d2cc;
    }
    [data-testid="stSidebar"] [data-testid="stTextInput"] input {
        background: #214747; color: #f0faf8;
    }
    .rp-brand {
        display: flex; align-items: center; gap: .75rem;
        margin: .2rem 0 1.5rem;
    }
    .rp-mark {
        width: 42px; height: 42px; flex-shrink: 0;
        display: flex; align-items: center; justify-content: center;
        border-radius: 12px; background: #16665f; color: white;
        font-size: 1.35rem; font-weight: 700; border: 1px solid #4c9084;
    }
    .rp-name { color: #fff; font-size: 1.25rem; font-weight: 750; line-height: 1.2; }
    .rp-sub { color: #b6d2cc; font-size: .74rem; margin-top: .18rem; }
    .rp-header {
        background: linear-gradient(110deg, #143739, #1f625d);
        border: 1px solid #28615c; color: #ffffff;
        border-radius: 13px; padding: 1.05rem 1.35rem;
        margin-bottom: .4rem; box-shadow: 0 4px 12px #14373912;
    }
    .rp-header h1 {
        color: #ffffff; font-size: 1.65rem; font-weight: 700;
        margin: 0; padding: 0; letter-spacing: -.035em;
    }
    .rp-header p { color: #cde5df; font-size: .88rem; margin: .35rem 0 0; }
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"],
    [data-testid="stMain"] [data-testid="stVerticalBlock"] > [data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 12px;
    }
    [data-testid="stMain"] [data-testid="stVerticalBlockBorderWrapper"]:has(> div) {
        background: #ffffffb8;
    }
    [data-testid="stMain"] [data-testid="stMetric"] {
        padding: .75rem 1rem; border: 1px solid #d3e5e1;
        background: linear-gradient(135deg, #ffffff, #eef8f5);
        border-radius: 11px; min-height: 107px;
    }
    [data-testid="stMetricLabel"] { font-weight: 600; }
    [data-testid="stMetricValue"] { font-size: 1.65rem; color: #183536; }
    [data-testid="stButton"] button, [data-testid="stDownloadButton"] button {
        border-radius: 8px; font-weight: 600;
    }
    [data-testid="stButton"] button[kind="primary"] {
        background: #087f78; color: white; border: 1px solid #087f78;
        box-shadow: 0 3px 10px #087f7826;
    }
    [data-testid="stButton"] button[kind="primary"]:hover:not(:disabled) {
        background: #066760; border-color: #066760;
    }
    [data-testid="stButton"] button:disabled { opacity: .55; }
    [data-testid="stExpander"] details {
        background: #ffffff; border: 1px solid #d5e2df; border-radius: 10px;
    }
    [data-testid="stDataFrame"] { border-radius: 8px; overflow: hidden; }
    [data-testid="stAlert"] { border-radius: 9px; }
    @media (max-width: 768px) {
        [data-testid="stMainBlockContainer"], .block-container { padding: 1.5rem 1rem; }
        .rp-header h1 { font-size: 1.35rem; }
    }
</style>
""", unsafe_allow_html=True)

# 2. Session and same local repository configuration.
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid4().hex
samples = json.loads((ROOT / "data/sample_queries.json").read_text(encoding="utf-8"))

with st.sidebar:
    st.markdown("""
    <div class="rp-brand">
        <div class="rp-mark">RP</div>
        <div><div class="rp-name">RepoPilot AI</div>
        <div class="rp-sub">Local repository assistant</div></div>
    </div>
    """, unsafe_allow_html=True)
    st.header("Configuration")
    st.caption("MODEL")
    st.markdown(f"**{MODEL}**")
    st.caption("Ollama · Local inference")
    st.divider()
    st.subheader("Repository")
    try:
        initial = str(default_repo())
    except Exception as exc:
        initial = ""
        st.warning(f"Fixture setup: {exc}")
    repo = st.text_input("Local Git repository root", value=initial)
    st.caption("4 tools · 8192 context · 1 retry")
    st.divider()
    st.subheader("Integrations")
    if langfuse_enabled():
        st.success("Langfuse: Configured")
    else:
        st.info("Langfuse: Not configured")
    st.warning("Read-only analysis. Only analyze repositories you trust. With Langfuse configured, issue text and code snippets may be sent to your Langfuse host.")
    if st.button("＋ New session", use_container_width=True):
        st.session_state.session_id = uuid4().hex
        st.session_state.pop("result", None)
        st.session_state.pop("analysis_input", None)
        st.rerun()

# 3. Compact issue entry card.
st.markdown("""
<div class="rp-header">
    <h1>Bug Analysis &amp; Triage</h1>
    <p>Locate the relevant source file, inspect Git history and draft an evidence-based issue report.</p>
</div>
""", unsafe_allow_html=True)

with st.container(border=True):
    left, right = st.columns([1, 2], gap="large")
    with left:
        choice = st.selectbox("Example bug report", ["Custom report"] + [c["id"] for c in samples])
        analyze_slot = st.empty()
        st.caption("Select an example or enter your own report.")
    with right:
        default = next((c["report"] for c in samples if c["id"] == choice), "")
        report = st.text_area(
            "Describe the observed bug", value=default, key="report_" + choice,
            height=120, max_chars=2500,
            placeholder="What happened? What did you expect?",
        )
    analyze = analyze_slot.button(
        "Analyze issue", type="primary", use_container_width=True,
        disabled=not report.strip() or not repo.strip(),
    )

# 4. Existing agent execution and Langfuse tracing (unchanged).
if analyze:
    st.session_state.pop("result", None)
    st.session_state.pop("analysis_input", None)
    with st.spinner("Inspecting Git and source files…"):
        try:
            result = asyncio.run(triage(report, repo, session_id=st.session_state.session_id,
                                        tags=["streamlit"]))
            st.session_state.result = result
            st.session_state.analysis_input = (repo, report)
            if langfuse_enabled():
                get_langfuse().flush()
        except Exception as exc:
            st.error(f"Analysis failed: {type(exc).__name__}: {exc}")
            st.info("Verify Ollama is running, the qwen3:4b model is downloaded, Git is installed and the virtual environment is active.")

# 5. Result dashboard: all values come from the agent, not the design reference.
if "result" in st.session_state:
    state = st.session_state.result
    output = state["output"]
    st.subheader("Triage result")
    previous_input = st.session_state.get("analysis_input")
    if previous_input is not None and previous_input != (repo, report):
        st.info("Displaying the previous analysis. Analyze again to use the edited inputs.")

    cols = st.columns(3)
    cols[0].metric("Severity", output["severity"].title())
    cols[1].metric("Component", output["component"])
    cols[2].metric("Broader retries", f'{output["retry_count"]} / 1')

    with st.expander("Target file & grounding", expanded=True):
        if output["status"] == "needs_review":
            st.warning("No grounded location was established. Manual investigation is needed.")
        else:
            st.success("Candidate location found; verify it by reproducing the bug.")
        st.markdown("**Target file**")
        st.code(output["target_file"] or "Not established", language=None)
        if output.get("suspected_function"):
            st.markdown("**Suspected function**")
            st.code(output["suspected_function"], language=None)
        st.write(output["summary"])
        st.markdown("**Possible cause**")
        st.write(output["possible_cause"])
        st.markdown("**Suggested fix**")
        st.write(output["suggested_fix"])
        for evidence in output["evidence"]:
            st.caption(f'{evidence["path"]}:{evidence["line"]} · {evidence["symbol"]}')
            st.code(evidence["excerpt"], language="python" if evidence["path"].endswith(".py") else None)

    for warning in state.get("warnings", []):
        st.warning(warning)

    with st.expander("Routing & retry timeline", expanded=True):
        # Preserve all event data. Display milliseconds as readable seconds as well.
        events = []
        for event in state["events"]:
            row = dict(event)
            if isinstance(row.get("latency_ms"), (int, float)):
                row["latency_s"] = round(row["latency_ms"] / 1000, 2)
            events.append(row)
        st.dataframe(events, hide_index=True, use_container_width=True,
                     column_config={
                         "node": "Node",
                         "latency_s": st.column_config.NumberColumn("Latency (s)", format="%.2f"),
                         "latency_ms": "Latency (ms)",
                         "category": "Category",
                         "query": "Search query",
                         "candidate_count": "Candidates",
                         "status": "Status",
                     })
    with st.expander("Git context"):
        st.code(state.get("history") or "No Git context", language=None)
    with st.expander("Structured issue JSON"):
        st.json(output)

    st.download_button("Download issue JSON", json.dumps(output, indent=2),
                       "issue.json", "application/json", use_container_width=True)
else:
    with st.container(border=True):
        st.caption("RESULTS")
        st.markdown("**No analysis yet**")
        st.write("Choose a sample or describe a bug, then select Analyze issue.")
