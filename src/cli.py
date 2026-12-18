import argparse
import asyncio
import json
from uuid import uuid4
from src.config import default_repo, langfuse_enabled, get_langfuse
from src.agent.graph import triage

def main():
    parser = argparse.ArgumentParser(description="Read-only issue triage")
    parser.add_argument("report")
    parser.add_argument("--repo")
    args = parser.parse_args()
    result = asyncio.run(triage(args.report, args.repo or default_repo(), session_id=uuid4().hex, tags=["cli"]))
    print(json.dumps(result["output"], indent=2))
    if langfuse_enabled():
        get_langfuse().flush()

if __name__ == "__main__":
    main()
