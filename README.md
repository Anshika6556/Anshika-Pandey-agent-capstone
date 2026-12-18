# RepoPilot AI — GitHub Issue Triage & Bug Locator Agent

**Student:** Divyanshu Singh  
**Track:** Agent  
**Orchestration:** Conditional Router + Retry Graph (LangGraph)  
**Model:** Ollama Qwen3:4b, context window 8192; local inference  
**Demo video:** Not recorded yet. Add the publicly accessible Google Drive video link here after recording using [demo script](docs/demo_script.md).

## Problem statement

Manually triaging software bugs wastes time when developers must find affected source files, review commit history and assign severity. RepoPilot converts a natural-language issue into a structured, evidence-grounded report. It analyzes an existing local Git checkout; it does not automatically change code, open GitHub issues, or run untrusted source code.

## Architecture

![Architecture](docs/architecture.svg)

The model classifies the issue and proposes an exact search symbol. A conditional edge selects a security, regression or functional search node. The regression route inspects Git history and the latest commit diff; the other routes prioritize exact source lookup then retrieve Git history. An empty search triggers one ranked broad search using the report and extracted keywords. A second model call drafts the report, but the host rejects a proposed file/function not present in the retrieved candidates. A custom MCP tool validates the final JSON. An unresolved issue is reported as `needs_review` with null file/unknown component.

- Exactly four active tools: official `git_log`, `git_diff`; custom `search_code_symbol`, `draft_issue_json`.
- `langchain-mcp-adapters` connects both stdio servers; tools are invoked by LangGraph in a bounded order, rather than an uncontrolled autonomous loop.
- `recursion_limit=6`, one broad retry maximum.
- Langfuse v3 CallbackHandler captures graph nodes, selected branch, tool arguments/results, model latency and token usage. Session ID/tags are passed via runnable config. Prompts are versioned in `src/prompts.py` and can be mirrored with `scripts/sync_prompts.py`.
- This is an agent project, not a RAG project; embeddings and a vector database are not required.

## Windows setup (Python 3.12 recommended)

Install [Git for Windows](https://git-scm.com/download/win), [Python](https://www.python.org/downloads/) and [Ollama](https://ollama.com/download/windows). Restart the terminal after installation. From PowerShell in the extracted repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
ollama pull qwen3:4b
ollama list
python -m scripts.seed_repo
python -m streamlit run src/app.py
```

If PowerShell blocks activation, use Command Prompt and run `.venv\Scripts\activate.bat`, or in your current PowerShell window run `Set-ExecutionPolicy -Scope Process Bypass` and activate again. Ollama normally starts its service on Windows automatically; if it is not running, start the Ollama app or run `ollama serve` in a separate terminal. Do not start a second server if the port is already in use.

Subsequent launch (activated environment): `python -m streamlit run src/app.py`. Alternatively `powershell -ExecutionPolicy Bypass -File scripts/run.ps1` seeds and launches in one command. On Linux/macOS, use Python 3.12, `source .venv/bin/activate`, `cp .env.example .env`, then `bash scripts/run.sh`.

Open the terminal's local URL (normally http://localhost:8501). Choose a sample bug or type your own. Click **Analyze issue**. Inspect the result, evidence, graph timeline, history and downloadable JSON. To use another local repository, enter its absolute root path in the sidebar (must contain .git). Start with the synthetic fixture on low-memory machines. A repository URL is not automatically cloned; use an existing trusted checkout.

### Optional CLI

```powershell
python -m src.cli "Stock increases when customers reserve an item instead of decreasing available inventory."
```

### Langfuse setup (required for final grading proof)

1. Create a project at https://cloud.langfuse.com (or your own instance).
2. Generate project API keys. Fill `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` in `.env`; use the correct regional host shown by your project.
3. Run `python -m scripts.sync_prompts` once to publish the checked-in v1 templates. Local inference uses the source templates intentionally for reproducibility.
4. Restart Streamlit, analyze a sample. Locate the trace in Langfuse using tags `repopilot` / `streamlit`; expand graph, LLM and MCP tool observations.
5. Run the real dataset evaluation below. Save real screenshots as described in [trace instructions](docs/langfuse_traces/README.md).

**Privacy:** Cloud Langfuse receives prompts and code excerpts. Use the synthetic fixture or a repository you have permission to share. Leave Langfuse keys blank for local-only demo. Never commit .env; do not use this tool with an untrusted Git checkout. The agent runs no repository code, but the underlying Git installation should be current.

## Dataset and reproducibility

`data/sample_repo/` contains 15 intentionally buggy Python functions across five synthetic shop components. `data/baseline.json` contains working originals and `scripts/seed_repo.py` generates a separate local Git checkout with one baseline commit and five change commits. The dataset is authored for this mini project; it contains no external or personal data. The seed is idempotent: to restore the fixture, first close the app and move or delete only the generated `data/demo_workspace/`, then rerun the seed command. No nested .git is shipped in the archive; it is constructed by the seed script. The archive also contains a real Git bundle, `data/sample_repo.bundle`, which preserves the six commits from the verified fixture. Optionally reconstruct that exact history with `git clone data/sample_repo.bundle data/bundle_checkout` (a separate directory).

`eval/dataset.json` has 15 independent issue reports and exact expected severity, component and target_file labels. These labels never enter the production graph. Severity rubric: critical = auth bypass/disclosure/irreversible loss; high = core failure, wrong financial movement or stock corruption; medium = limited wrong behavior; low = cosmetic. Exact values are case sensitive by design.

## Evaluation

```powershell
python -m pytest -q
python -m eval.run_eval --local-only
python -m eval.run_eval
```

The first command checks code, all fixture paths, real stdio MCP wiring, three conditional branches, retry, hallucination guardrail and Streamlit entry. Its integration tests use an explicitly scripted model, not Qwen. The second runs real Ollama across all 15 cases without cloud dataset setup or remote tracing. The third syncs Langfuse dataset items with stable IDs, runs all 15 through the real model, attaches observations using the Langfuse Dataset SDK, creates numeric scores per trace and writes a timestamped JSON report to `eval/results/`.

Scores: schema validity, exact severity, exact component, exact target_file and all-correct rate. Failed executions count as zero and are reported separately. The results file includes raw outputs and local node timings. The fixture contains only one relevant function per source file; evaluation is a controlled mini-project benchmark, not proof of production-level accuracy.

**Proof status:** See [verification report](docs/verification.md) for checks actually performed. Qwen3 inference, real 15-case scores, remote Langfuse traces and your demo video must be completed on a machine with Ollama and a configured Langfuse project. No fabricated traces or scores are included. See [failure-to-fix](eval/failure_case.md).

## Submission checklist (100 marks)

| Criterion | Marks | Implementation / evidence |
|---|---:|---|
| Local MCP and tools | 20 | `src/agent/tools.py`, `mcp_server.py`, fixture and integration test |
| Orchestration and reliability | 25 | `src/agent/graph.py`, bounded retry, all 3 branches |
| Langfuse observability | 20 | `src/config.py`, prompt sync, trace collection instructions |
| Deterministic evaluation and failure-to-fix | 20 | 15 cases, actual evaluation runner, reproducible regression test |
| Repo and video | 15 | README, .env.example, architecture, demo script; record/upload video |

## References

- [Official Git MCP server](https://github.com/modelcontextprotocol/servers/tree/main/src/git)
- [LangChain MCP adapters](https://docs.langchain.com/oss/python/langchain/mcp)
- [LangGraph](https://docs.langchain.com/oss/python/langgraph/overview)
- [Langfuse LangChain integration](https://langfuse.com/docs/integrations/langchain/tracing)
- [Langfuse datasets](https://langfuse.com/docs/evaluation/experiments/datasets)
- [FastMCP](https://gofastmcp.com/)
- [Ollama Qwen3](https://ollama.com/library/qwen3)

## Known limitations

The agent uses symbol/token retrieval, not a full program dependency graph. Complex multi-file failures, misleading names, giant repositories and ambiguous reports can produce weak candidates. Search handles Python AST best; other supported languages use simple declaration heuristics. It reads up to 10,000 tracked source paths, with file and excerpt size caps. The latest diff may not contain the relevant historical change. The report is a hypothesis, not a confirmed fix. A 4B model can misclassify severity or return invalid JSON; the validation and no-evidence fallback protect against fabricated locations but cannot guarantee semantic correctness.
