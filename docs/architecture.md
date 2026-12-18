# Design and state

```mermaid
flowchart TD
    A[Bug report and local Git repo] --> B[Classify with Qwen3]
    B -->|security| C[Exact symbol search then Git log]
    B -->|regression| D[Git log and diff then exact symbol search]
    B -->|functional| E[Exact symbol search then Git log]
    C --> F{Candidates found?}
    D --> F
    E --> F
    F -->|No| G[One broader symbol search]
    F -->|Yes| H[Draft and verify issue JSON]
    G --> H
    H --> I[Located or manual review]
```

State: report, plan (category/severity/symbol/keywords), candidate evidence, Git context, retry count, warnings, events and output. LangGraph conditional edges dispatch exactly one branch and conditionally execute the broad search. The retry is modeled as a dedicated node rather than an unbounded cycle; all paths terminate at draft. Four tools are whitelisted after discovery. Search candidates include repository-relative path, function, line and bounded code excerpt. The model cannot override the repo path and tools do not expose writes.

Langfuse callback traces are generated through child runnable configs; local events record elapsed node time, retry count and actual model usage metadata when available. Model output, tool data and source code are treated as untrusted. Only candidate paths and symbols may be cited in a located report.
