"""Conditional routing and a single bounded broad-search retry."""
import asyncio
import json
import re
import time
from typing import TypedDict, Any

from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import StateGraph, START, END

from src.config import make_model, run_config
from src.prompts import CLASSIFY, LOCATE
from src.agent.schemas import RoutePlan, Draft, Evidence, IssueReport
from src.agent.tools import load_tools, unpack
from src.agent.search import words, git_root

class State(TypedDict, total=False):
    report: str
    plan: dict
    candidates: list[dict]
    history: str
    retries: int
    events: list[dict]
    output: dict
    warnings: list[str]

def build_graph(repo, tools, model, *, allow_retry=True):
    """Model is injectable for offline integration tests; production always uses Ollama."""
    repo = str(git_root(repo))

    async def ask(prompt, payload, schema, config):

        structured_model = (
            model.bind(format=schema.model_json_schema())
            if hasattr(model, "bind")
            else model
        )

        response = await structured_model.ainvoke(
            [
                SystemMessage(content=prompt),
                HumanMessage(
                    content=json.dumps(payload, ensure_ascii=False)
                )
            ],
            config=config
        )

        return (
            schema.model_validate_json(response.content),
            getattr(response, "usage_metadata", None)
        )

    async def call(name, args, config):
        return unpack(await asyncio.wait_for(tools[name].ainvoke(args, config=config), timeout=45))

    def event(state, name, start, **details):
        return [*state.get("events", []),
                {"node": name, "latency_ms": round((time.perf_counter()-start)*1000), **details}]

    async def classify(state: State, config: RunnableConfig):
        start = time.perf_counter()
        warnings = state.get("warnings", [])
        usage = None
        try:
            plan, usage = await ask(CLASSIFY, {"report": state["report"]}, RoutePlan, config)
        except (ValueError, TypeError) as exc:
            # JSON validation failures degrade to a broad retrieval attempt, not a false result.
            plan = RoutePlan(category="functional", severity="medium", symbol="unknown_symbol",
                             keywords=sorted(words(state["report"]))[:6] or ["unknown"])
            warnings = [*warnings, f"Invalid route JSON; fallback search used ({type(exc).__name__})."]
        return {"plan": plan.model_dump(), "retries": 0, "warnings": warnings,
                "events": event(state, "classify", start, category=plan.category,
                                symbol=plan.symbol, tokens=usage)}

    def route(state):
        return {"security": "security_search", "regression": "regression_search",
                "functional": "functional_search"}[state["plan"]["category"]]

    def make_search(category):
        async def search(state: State, config: RunnableConfig):
            start = time.perf_counter()
            plan = state["plan"]
            warnings = state.get("warnings", []).copy()
            history = ""
            # Security prioritizes source evidence, regression prioritizes commit evidence.
            async def logs():
                try:
                    return str(await call("git_log", {"repo_path": repo, "max_count": 6 if category != "functional" else 3}, config))
                except Exception as exc:
                    warnings.append(f"Git log unavailable ({type(exc).__name__}).")
                    return ""
            if category == "regression":
                history = await logs()
                try:
                    diff = await call("git_diff", {"repo_path": repo, "target": "HEAD~1", "context_lines": 2}, config)
                    history += "\n" + str(diff)[:2400]
                except Exception as exc:
                    warnings.append(f"Git diff unavailable ({type(exc).__name__}); repository may have one commit.")
            candidates = await call("search_code_symbol", {"query": plan["symbol"], "broad": False, "limit": 5}, config)
            if not isinstance(candidates, list):
                raise RuntimeError("Search server returned unexpected payload.")
            candidates = [Evidence.model_validate(x).model_dump() for x in candidates]
            if category != "regression":
                history = await logs()
            return {"candidates": candidates, "history": history[:3500], "warnings": warnings,
                    "events": event(state, category+"_search", start, query=plan["symbol"],
                                    candidate_count=len(candidates), git_context_present=bool(history))}
        return search

    def after_lookup(state):
        return "retry_search" if allow_retry and not state["candidates"] and state["retries"] == 0 else "draft"

    async def retry_search(state: State, config: RunnableConfig):
        start = time.perf_counter()
        query = " ".join([*state["plan"]["keywords"], state["report"]])[:1500]
        hits = await call("search_code_symbol", {"query": query, "broad": True, "limit": 5}, config)
        if not isinstance(hits, list):
            raise RuntimeError("Broad search returned unexpected payload.")
        hits = [Evidence.model_validate(x).model_dump() for x in hits]
        return {"candidates": hits, "retries": 1,
                "events": event(state, "retry_search", start, query=query, candidate_count=len(hits))}

    async def draft(state: State, config: RunnableConfig):
        start = time.perf_counter()
        warnings = state.get("warnings", []).copy()
        usage = None
        candidates = state["candidates"]
        def review():
            return Draft(severity=state["plan"]["severity"], component="Unknown", target_file=None,
                         suspected_function=None, summary="Manual triage required.",
                         possible_cause="No sufficiently grounded code location was established.",
                         suggested_fix="Inspect the relevant code and reproduce the problem before changing it.")
        if candidates:
            try:
                proposed, usage = await ask(LOCATE, {"report": state["report"], "route": state["plan"],
                    "candidates": candidates, "git_context": state.get("history", "")}, Draft, config)
            except (ValueError, TypeError) as exc:
                warnings.append(f"Invalid issue JSON ({type(exc).__name__}); manual review required.")
                proposed = review()
        else:
            proposed = review()
        evidence = [x for x in candidates if x["path"] == proposed.target_file and
                    (proposed.suspected_function is None or x["symbol"] == proposed.suspected_function)]
        if not evidence:
            if proposed.target_file:
                warnings.append("Model proposed a location absent from search evidence; rejected.")
            proposed = review()
        result = IssueReport(**proposed.model_dump(), category=state["plan"]["category"],
                             status="located" if evidence else "needs_review",
                             retry_count=state["retries"], evidence=evidence[:3])
        verified = IssueReport.model_validate(await call("draft_issue_json", {"report": result.model_dump()}, config))
        return {"output": verified.model_dump(), "warnings": warnings,
                "events": event(state, "draft", start, status=result.status, tokens=usage)}

    graph = StateGraph(State)
    graph.add_node("classify", classify)
    for category in ("security", "regression", "functional"):
        node = category + "_search"
        graph.add_node(node, make_search(category))
        graph.add_conditional_edges(node, after_lookup, {"retry_search": "retry_search", "draft": "draft"})
    graph.add_node("retry_search", retry_search)
    graph.add_node("draft", draft)
    graph.add_edge(START, "classify")
    graph.add_conditional_edges("classify", route, {n: n for n in ("security_search", "regression_search", "functional_search")})
    graph.add_edge("retry_search", "draft")
    graph.add_edge("draft", END)
    return graph.compile()

async def triage(report, repo, *, session_id, tags=None, graph=None, callback=None):
    report = report.strip()
    if not report or len(report) > 2500:
        raise ValueError("Enter a bug report of 1–2500 characters.")
    if graph is None:
        graph = build_graph(repo, await load_tools(repo), make_model())
    return await graph.ainvoke({"report": report, "events": [], "warnings": []},
                               config=run_config(session_id, tags, callback))
