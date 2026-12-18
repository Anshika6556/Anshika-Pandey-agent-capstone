"""Expose exactly two official read-only Git and two custom MCP tools."""
import os
import sys
import json
from src.config import ROOT
from src.agent.search import git_root

ACTIVE = {"git_log", "git_diff", "search_code_symbol", "draft_issue_json"}

async def load_tools(repo):
    from langchain_mcp_adapters.client import MultiServerMCPClient
    from shutil import which
    root = git_root(repo)
    executable = which("mcp-server-git")
    if not executable:
        raise RuntimeError("mcp-server-git executable not on PATH; activate the virtual environment.")
    client = MultiServerMCPClient({
        "git": {"transport": "stdio", "command": executable, "args": []},
        "local": {"transport": "stdio", "command": sys.executable,
                  "args": ["-m", "src.agent.mcp_server"], "cwd": str(ROOT),
                  "env": {"REPOPILOT_REPO": str(root)}}})
    tools = {t.name: t for t in await client.get_tools() if t.name in ACTIVE}
    if set(tools) != ACTIVE:
        raise RuntimeError(f"Missing MCP tools: {ACTIVE - set(tools)}")
    return tools

def unpack(value):
    """Normalize adapter text blocks and structured MCP JSON results."""
    if isinstance(value, tuple):
        value = value[0]
    if isinstance(value, dict):
        if "structured_content" in value:
            return unpack(value["structured_content"])
        if set(value) == {"result"}:
            return unpack(value["result"])
        if value.get("type") == "text":
            return unpack(value.get("text", ""))
        return value
    if isinstance(value, str):
        try:
            return unpack(json.loads(value))
        except (ValueError, TypeError):
            return value
    if isinstance(value, list):
        if len(value) == 1 and isinstance(value[0], dict) and value[0].get("type") == "text":
            return unpack(value[0])
        if all(isinstance(x, dict) and x.get("type") == "text" for x in value):
            out = [unpack(x) for x in value]
            return out
    return value
