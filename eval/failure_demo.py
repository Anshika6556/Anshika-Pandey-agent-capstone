"""Controlled failure-to-fix trace with a scripted model; NOT model evaluation."""
import argparse
import asyncio
import json
from uuid import uuid4
from langchain_core.messages import AIMessage
from src.config import ROOT, get_langfuse
from src.agent.graph import build_graph, triage
from src.agent.tools import load_tools
from scripts.seed_repo import seed

class ScriptedModel:
    """Test double only: isolates routing, retrieval, validation and callbacks from Ollama."""
    def __init__(self, category="functional", symbol="decrement_inventory", invalid_location=False):
        self.category = category
        self.symbol = symbol
        self.invalid_location = invalid_location

    async def ainvoke(self, messages, config=None):
        payload = json.loads(messages[-1].content)
        if "candidates" not in payload:
            output = {"category": self.category, "severity": "high", "symbol": self.symbol,
                      "keywords": ["reserve", "stock", "quantity", "inventory"]}
        else:
            first = payload["candidates"][0]
            output = {"severity": "high", "component": "Inventory",
                      "target_file": "made_up.py" if self.invalid_location else first["path"],
                      "suspected_function": first["symbol"], "summary": "Scripted integration test",
                      "possible_cause": "Test-double diagnosis", "suggested_fix": "Inspect source"}
        return AIMessage(content=json.dumps(output))


async def main(local_only):
    repo = seed()
    tools = await load_tools(repo)
    client = None if local_only else get_langfuse()
    session_id = "failure-fix-" + uuid4().hex[:12]
    data = {"mode":"scripted model; real LangGraph and MCP; not Qwen evaluation"}
    for label, enabled in [("before", False), ("after", True)]:
        graph = build_graph(repo, tools, ScriptedModel(), allow_retry=enabled)
        async def run():
            return await triage("Stock increases when customers reserve an item instead of decreasing available inventory.",
                                repo, session_id=session_id, graph=graph,
                                tags=["failure-fix", "scripted-model", label],
                                callback=None if client else False)
        if client:
            with client.start_as_current_observation(name="retry-control-"+label, as_type="chain") as span:
                state = await run()
                span.update(output=state["output"])
                state["trace_id"] = span.trace_id
        else:
            state = await run()
        data[label] = state
    assert data["before"]["output"]["status"] == "needs_review"
    assert data["after"]["output"]["target_file"] == "shop/inventory/stock.py"
    if client:
        client.flush()
    path = ROOT / "docs/langfuse_traces" / ("failure_fix_langfuse.json" if client else "offline_failure_fix.json")
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    for label in ("before", "after"):
        state = data[label]
        print(label, state["output"]["status"], state["output"]["target_file"], state.get("trace_id", "local-only"))
    print(path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-only", action="store_true")
    asyncio.run(main(parser.parse_args().local_only))
