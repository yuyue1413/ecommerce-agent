from typing import Any
from uuid import UUID
from datetime import datetime

from pydantic import BaseModel, Field


class AgentTraceStep(BaseModel):
    trace_id: str
    session_id: UUID | None = None
    message_id: UUID | None = None
    user_id: UUID | None = None
    step_name: str
    intent: str | None = None
    status: str = "success"
    tool_name: str | None = None
    tool_args: dict[str, Any] = Field(default_factory=dict)
    observation_summary: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    latency_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None


class TraceTimelineError(BaseModel):
    code: str | None = None
    message: str | None = None


class TraceTimelineStep(BaseModel):
    step_name: str
    title: str
    description: str
    intent: str | None = None
    status: str
    tool_name: str | None = None
    tool_args_summary: dict[str, Any] = Field(default_factory=dict)
    observation_summary: str | None = None
    latency_ms: int | None = None
    error: TraceTimelineError | None = None
    created_at: datetime | None = None


class TraceTimelineResponse(BaseModel):
    trace_id: str
    status: str
    intent: str | None = None
    summary: str
    total_latency_ms: int | None = None
    steps: list[TraceTimelineStep] = Field(default_factory=list)
