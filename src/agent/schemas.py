from typing import Literal
from pydantic import BaseModel, Field, ConfigDict

Severity = Literal["critical", "high", "medium", "low"]
Category = Literal["security", "regression", "functional"]

class RoutePlan(BaseModel):
    model_config = ConfigDict(extra="forbid")
    category: Category
    severity: Severity
    symbol: str = Field(min_length=1, max_length=80, pattern=r"^[A-Za-z_][A-Za-z0-9_]*$")
    keywords: list[str] = Field(min_length=1, max_length=8)

class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    severity: Severity
    component: str = Field(min_length=1, max_length=100)
    target_file: str | None
    suspected_function: str | None
    summary: str = Field(min_length=1, max_length=500)
    possible_cause: str = Field(min_length=1, max_length=800)
    suggested_fix: str = Field(min_length=1, max_length=800)

class Evidence(BaseModel):
    path: str
    line: int = Field(ge=1)
    symbol: str
    excerpt: str
    score: int

class IssueReport(Draft):
    category: Category
    status: Literal["located", "needs_review"]
    retry_count: int = Field(ge=0, le=1)
    evidence: list[Evidence] = Field(max_length=3)
