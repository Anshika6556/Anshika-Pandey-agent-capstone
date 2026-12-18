# Verification report

Environment: Linux, Python 3.12.16, Git 2.56.1. Top-level packages are pinned to the versions installed and tested here. `pip check` returned no broken requirements.

## Actual test results

`python -m pytest -q`: **9 passed**, 1 tooling deprecation warning, 16.25 seconds (final repeat).

- All 15 expected file paths are present in tracked source and resolved by their known exact symbols (fixture integrity, not model prediction).
- Six actual Git commits were generated.
- Both official Git MCP tools and both custom FastMCP tools discovered and called through langchain-mcp-adapters.
- All three LangGraph category routes executed using the scripted model.
- Controlled exact-search miss produced an unresolved result before retry; with the fix, broad search returned three candidates and the stock source file was selected.
- A proposed file absent from the retrieved evidence was rejected.
- Invalid Pydantic output was rejected; non-repository path rejected.
- Streamlit AppTest loaded the entry page without exceptions.
- Python source compiled; package dependencies passed pip check.

The integration tests use an explicitly scripted model only. They exercise real orchestration and MCP, but do not establish actual Qwen prediction quality. One test asserted a correct grounded response from the scripted model; this is not a 15-case evaluation score.

## Not verified here

- Ollama executable and the local Ollama HTTP endpoint were unavailable. The real Qwen3 model was not executed.
- No Langfuse API keys or project were supplied. No remote dataset was created and no cloud trace was generated.
- Windows execution was not available; PowerShell setup is written for standard Python 3.12, Git and Ollama installations.
- The ten-minute video has not been recorded or uploaded.

Actual local integration evidence: [offline_failure_fix.json](langfuse_traces/offline_failure_fix.json). For genuine model and Langfuse proof, follow README and the trace collection instructions. No artificial cloud screenshots, model metrics or public video links are supplied.
