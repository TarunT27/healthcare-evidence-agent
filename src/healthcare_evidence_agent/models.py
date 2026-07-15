from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator


class EvidenceRecord(BaseModel):
    id: str = Field(min_length=3, max_length=200)
    resource_type: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=20_000)
    source_url: str
    updated_at: datetime
    metadata: dict[str, Any] = Field(default_factory=dict)


class Citation(BaseModel):
    record_id: str
    title: str
    source_url: str
    quote: str = Field(max_length=500)

    @field_validator("source_url")
    @classmethod
    def require_https_source(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("Citation source must use HTTPS")
        return value


class AgentResponse(BaseModel):
    answer: str
    citations: list[Citation] = Field(default_factory=list)
    disclaimer: str
    guardrail_triggered: str | None = None


class QueryRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2_000)
    top_k: int = Field(default=3, ge=1, le=8)
