# Ten-minute demo recording plan

Do not claim results until you have run the real evaluation. Record your screen and webcam/audio if required.

| Time | Show | Say |
|---|---|---|
| 0:00–1:00 | README problem and title | "RepoPilot is a local, read-only agent that identifies likely bug locations from issue reports and Git history." |
| 1:00–2:15 | Architecture diagram | Explain the three routes, one retry, 4 MCP tools, 8192 context and recursion limit 6. |
| 2:15–3:30 | Repo folders and .env.example | Explain the synthetic fixture, prompt versions, graph, schemas and dataset. Never show real API keys. |
| 3:30–5:30 | Streamlit live run | Choose BUG-01 or BUG-07; analyze; show path, evidence, severity, component, JSON and timeline. Explain that suggested fix requires human verification. |
| 5:30–6:30 | Retry demonstration | Pick a report lacking an exact symbol; use a real example that triggers a retry. If it doesn't, select another observed retry from actual evaluation. |
| 6:30–8:00 | Langfuse dataset and scores | Show actual run, 15 items, schema/field counts and errors. Discuss weak cases honestly. |
| 8:00–9:00 | Trace tree | Expand classify, chosen search, MCP calls, retry if present, draft. Show token and latency data. |
| 9:00–10:00 | Failure-to-fix and conclusion | Demonstrate deterministic before/after control and actual Langfuse traces if collected. Explain limitations and extensions. |

Before recording: verify local app, run dataset evaluation, save actual trace screenshots, check link accessibility after uploading the video to Google Drive with appropriate sharing. Add the video link to README. Don't expose API keys or private source in recording.
