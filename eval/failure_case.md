# Failure-to-fix: exact symbol miss

**Observed integration failure:** The controlled model predicts `decrement_inventory` from this report: "Stock increases when customers reserve an item instead of decreasing available inventory." The real code contains `reserve_stock`, not `decrement_inventory`. The initial exact MCP lookup legitimately returns an empty list.

| Control | Without retry (before) | With retry (after) |
|---|---|---|
| Model | Same scripted route/draft test double | Same scripted route/draft test double |
| Exact lookup | 0 candidates | 0 candidates |
| Broader search | Not run | 3 candidates |
| Workflow | classify → functional_search → draft | classify → functional_search → retry_search → draft |
| Final status | needs_review | located |
| Selected file | null | shop/inventory/stock.py |
| Retry count | 0 | 1 |

**Fix:** Add a conditional edge to retry_search only on an empty candidate list, build a new ranked query from extracted keywords and the actual report, and preserve the hard one-retry budget. Validate the chosen path/function against retrieved evidence before emitting a located report.

**Reproduce:** `python -m pytest -q tests/test_repopilot.py::test_actual_mcp_router_and_failure_fix` or `python -m eval.failure_demo --local-only`. Inspect [actual local before/after states](../docs/langfuse_traces/offline_failure_fix.json). These runs use actual LangGraph and MCP calls but a scripted model, not real Qwen inference.

**Remote evidence:** With a project configured, run `python -m eval.failure_demo` to create two Langfuse traces using the same controlled input and model double. Inspect the two trace IDs in failure_fix_langfuse.json, export screenshots of node-level transitions and timings, and add them to docs/langfuse_traces. The real Qwen dataset evaluation is separate. Do not label the scripted comparison as a measured Qwen failure or Qwen accuracy gain.
