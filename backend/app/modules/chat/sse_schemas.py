from typing import Any, Literal

from pydantic import BaseModel, Field


class SseEnvelope(BaseModel):
    type: str
    data: dict[str, Any] = Field(default_factory=dict)


class SseStatusData(BaseModel):
    stage: str
    text: str


class SseMessageData(BaseModel):
    content: str
    mode: Literal["delta", "complete"] = "delta"


class SseTraceRefData(BaseModel):
    trace_id: str
