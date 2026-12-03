from enum import Enum
from pydantic import BaseModel, Field, ConfigDict


class Speaker(str, Enum):
    agent = "agent"
    customer = "customer"
    system = "system"


class Turn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    speaker: Speaker
    text: str = Field(min_length=1, max_length=10_000)
    timestamp: str | None = None


class CallSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    call_id: str = Field(min_length=1, max_length=128)
    policy_version: str = Field(default="v1", min_length=1, max_length=32)
    turns: list[Turn] = Field(min_length=1, max_length=500)


class Finding(BaseModel):
    rule_id: str
    category: str
    severity: str
    description: str
    evidence: str
    turn_index: int
    source: str = "deterministic"


class AuditResult(BaseModel):
    call_id: str
    status: str
    risk_score: int
    findings: list[Finding]
    policy_version: str
    evaluated_by: list[str]
    created_at: str
