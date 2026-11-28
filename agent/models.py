"""Validated domain contracts shared by HTTP, workflow, and storage."""
from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["critical", "high", "medium", "low"]
Status = Literal["open", "acknowledged", "in_progress", "resolved"]

def now() -> str:
    return datetime.now(timezone.utc).isoformat()

class Alert(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    id: str | None = Field(default=None, max_length=200)
    title: str = Field(min_length=1, max_length=300)
    description: str = Field(min_length=1, max_length=10000)
    source: str = Field(default="manual", min_length=1, max_length=100)
    severity: Severity | None = None
    labels: dict[str, str] = Field(default_factory=dict)
    value: float | None = Field(default=None, allow_inf_nan=False)
    timestamp: str | None = None

class IncidentPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Status | None = None
    note: str | None = Field(default=None, min_length=1, max_length=4000)
    step: int | None = Field(default=None, ge=0)
    completed: bool | None = None
    escalate: bool = False

class LLMClassification(BaseModel):
    severity: Severity
    category: Literal["infrastructure", "application", "database", "network", "security", "general"]
    summary: str = Field(min_length=1, max_length=4000)

class LLMSummary(BaseModel):
    summary: str = Field(min_length=1, max_length=4000)
