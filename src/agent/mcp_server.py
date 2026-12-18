"""Two narrowly typed FastMCP tools, scoped to a repository by the host."""
import os
import asyncio
from fastmcp import FastMCP
from src.agent.search import search_code
from src.agent.schemas import IssueReport

mcp = FastMCP("RepoPilot local code tools")

@mcp.tool
async def search_code_symbol(query: str, broad: bool = False, limit: int = 5) -> list[dict]:
    """Find exact declaration names, or use a ranked token search when broad=true."""
    return await asyncio.to_thread(
        search_code, os.environ["REPOPILOT_REPO"], query, broad, limit
    )

@mcp.tool
def draft_issue_json(report: IssueReport) -> dict:
    """Validate a proposed issue against the strict Pydantic report contract."""
    return IssueReport.model_validate(report).model_dump(mode="json")

if __name__ == "__main__":
    mcp.run(transport="stdio", show_banner=False)
