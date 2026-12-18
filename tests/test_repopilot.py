import asyncio
import json
import subprocess
from pathlib import Path

import pytest
from langchain_core.messages import AIMessage
from pydantic import ValidationError

from src.config import ROOT, RECURSION_LIMIT
from src.agent.graph import build_graph, triage
from src.agent.search import search_code
from src.agent.schemas import IssueReport
from src.agent.tools import load_tools, unpack, ACTIVE
from eval.run_eval import dataset_cases, score
from scripts.seed_repo import seed

from eval.failure_demo import ScriptedModel

def test_fixture_has_all_15_exact_symbols_and_git_history():
    repo = seed()
    for case in dataset_cases():
        found = search_code(repo, case["metadata"]["fixture_symbol"])
        assert found[0]["path"] == case["expected_output"]["target_file"]
    assert int(subprocess.check_output(["git", "-C", str(repo), "rev-list", "--count", "HEAD"])) == 6

def test_broader_search_and_no_match():
    repo = seed()
    assert search_code(repo, "decrement_inventory") == []
    assert search_code(repo, "reserve stock quantity inventory", True)[0]["symbol"] == "reserve_stock"
    assert search_code(repo, "quasar xenon ziggurat", True) == []

def test_schema_rejects_invalid():
    with pytest.raises(ValidationError):
        IssueReport.model_validate({"severity": "urgent"})
    assert score({}, dataset_cases()[0]["expected_output"])["schema_valid"] == 0
    assert RECURSION_LIMIT == 6

def test_path_scope(tmp_path):
    outside = tmp_path / "not_repo"
    outside.mkdir()
    with pytest.raises(ValueError):
        search_code(outside, "anything")

def test_actual_mcp_router_and_failure_fix():
    async def run():
        repo = seed()
        tools = await load_tools(repo)
        assert set(tools) == ACTIVE and len(tools) == 4
        for name, args in [
            ("git_log", {"repo_path":str(repo), "max_count":1}),
            ("git_diff", {"repo_path":str(repo), "target":"HEAD~1"})]:
            assert unpack(await tools[name].ainvoke(args))
        model = ScriptedModel()
        report = "Stock increases when customers reserve an item instead of decreasing available inventory."
        before = await triage(report, repo, session_id="offline-test-before",
                              graph=build_graph(repo, tools, model, allow_retry=False))
        after = await triage(report, repo, session_id="offline-test-after",
                             graph=build_graph(repo, tools, model))
        assert before["output"]["status"] == "needs_review"
        assert after["output"]["status"] == "located"
        assert after["output"]["target_file"] == "shop/inventory/stock.py"
        assert after["output"]["retry_count"] == 1
        assert [e["node"] for e in after["events"]] == ["classify","functional_search","retry_search","draft"]
        assert score(after["output"], dataset_cases()[6]["expected_output"])["all_correct"] == 1
        path = ROOT / "docs/langfuse_traces/offline_failure_fix.json"
        path.write_text(json.dumps({"mode":"scripted model + real MCP + real LangGraph; NOT Langfuse or model evaluation",
                                    "before":before, "after":after}, indent=2), encoding="utf-8")
    asyncio.run(run())

@pytest.mark.parametrize("category", ["security", "regression"])
def test_category_routes(category):
    async def run():
        repo = seed()
        tools = await load_tools(repo)
        state = await triage("Stock reserve corrupts quantity.", repo, session_id="offline-route",
            graph=build_graph(repo, tools, ScriptedModel(category, "reserve_stock")))
        assert state["events"][1]["node"] == category + "_search"
        assert state["output"]["status"] == "located"
        assert state["output"]["retry_count"] == 0
        assert state["history"]
        if category == "regression":
            assert "Diff with" in state["history"]
    asyncio.run(run())

def test_hallucinated_location_rejected():
    async def run():
        repo = seed()
        tools = await load_tools(repo)
        state = await triage("Stock reserve corrupts quantity.", repo, session_id="offline-invalid",
              graph=build_graph(repo, tools, ScriptedModel(symbol="reserve_stock", invalid_location=True)))
        assert state["output"]["status"] == "needs_review" and state["output"]["target_file"] is None
        assert state["warnings"]
    asyncio.run(run())

def test_streamlit_loads():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "src/app.py")).run(timeout=30)
    assert not app.exception
    assert app.title[0].value == "RepoPilot AI"
