"""Real-model evaluation; no fabricated scores. Run as python -m eval.run_eval."""
import argparse
import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError
from src.config import ROOT, DATASET_NAME, default_repo, get_langfuse, make_model, MODEL
from src.agent.graph import build_graph, triage
from src.agent.tools import load_tools
from src.agent.schemas import IssueReport

FIELDS = ("severity", "component", "target_file")

def score(output, expected):
    try:
        validated = IssueReport.model_validate(output)
    except (ValidationError, TypeError):
        return {"schema_valid": 0, **{f: 0 for f in FIELDS}, "all_correct": 0}
    result = {"schema_valid": 1, **{f: int(getattr(validated, f) == expected[f]) for f in FIELDS}}
    return {**result, "all_correct": int(all(result.values()))}

def dataset_cases():
    cases = json.loads((ROOT / "eval/dataset.json").read_text())
    assert len(cases) == 15 and len({c["id"] for c in cases}) == 15
    return cases

def sync_dataset(client, cases):
    client.create_dataset(name=DATASET_NAME, description="15 synthetic shop bugs with exact ground-truth fields")
    for c in cases:
        # Stable UUID prevents duplicate records when the dataset is synchronized again.
        from uuid import uuid5, NAMESPACE_URL
        client.create_dataset_item(dataset_name=DATASET_NAME,
            id=str(uuid5(NAMESPACE_URL, DATASET_NAME + "/" + c["id"])),
            input={"id": c["id"], **c["input"]}, expected_output=c["expected_output"])
    remote = client.get_dataset(DATASET_NAME)
    by_id = {item.input["id"]: item for item in remote.items if isinstance(item.input, dict) and "id" in item.input}
    if set(by_id) != {c["id"] for c in cases}:
        raise RuntimeError("Langfuse dataset differs from the local curated set.")
    for c in cases:
        if by_id[c["id"]].expected_output != c["expected_output"] or by_id[c["id"]].input["report"] != c["input"]["report"]:
            raise RuntimeError("Langfuse dataset contents differ from local ground truth.")
    return by_id

async def main(args):
    # Always use the fixture, not REPO_PATH, to keep ground truth meaningful.
    from scripts.seed_repo import seed
    repo = seed()
    cases = dataset_cases()
    client = None if args.local_only else get_langfuse()
    by_id = sync_dataset(client, cases) if client else {}
    run_name = datetime.now(timezone.utc).strftime("triage-%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:6]
    graph = build_graph(repo, await load_tools(repo), make_model())
    rows = []
    for c in cases:
        async def execute():
            try:
                state = await triage(c["input"]["report"], repo, session_id=run_name,
                                     tags=["evaluation", c["id"]], graph=graph,
                                     callback=None if client else False)
                return {"output": state["output"], "events": state["events"], "warnings": state["warnings"]}
            except Exception as exc:
                return {"output": None, "error": f"{type(exc).__name__}: {str(exc)[:500]}"}
        if client:
            with by_id[c["id"]].run(run_name=run_name, run_metadata={"model": MODEL}) as span:
                row = await execute()
                row["trace_id"] = span.trace_id
                row["scores"] = score(row["output"], c["expected_output"])
                span.update(output=row)
                for name, value in row["scores"].items():
                    client.create_score(trace_id=span.trace_id, name=name, value=value)
        else:
            row = await execute()
            row["scores"] = score(row["output"], c["expected_output"])
        rows.append({"id": c["id"], "expected": c["expected_output"], **row})
        print(c["id"], row["scores"], row.get("error", ""), flush=True)
    totals = {k: sum(r["scores"][k] for r in rows) for k in rows[0]["scores"]}
    result = {"run": run_name, "model": MODEL, "mode": "local" if args.local_only else "langfuse_dataset",
              "n": len(rows), "counts": totals, "accuracy": {k: v / len(rows) for k, v in totals.items()},
              "execution_errors": sum("error" in r for r in rows), "cases": rows}
    out = ROOT / "eval/results" / f"{run_name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    if client:
        client.flush()
    print(json.dumps({k:v for k,v in result.items() if k != "cases"}, indent=2))
    print("Results:", out)
    return 1 if result["execution_errors"] else 0

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--local-only", action="store_true", help="Skip dataset sync and remote scoring; still runs real Ollama.")
    raise SystemExit(asyncio.run(main(parser.parse_args())))
