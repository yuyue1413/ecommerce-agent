from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class UserPreferenceValue(BaseModel):
    type: str
    term: str | None = None
    value: Any = None
    text: str | None = None


class UserPreference(BaseModel):
    id: UUID | None = None
    user_id: UUID | None = None
    key: str
    value: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str | None = None
    created_at: datetime | None = None
    updated_at: datetime | None = None


class UserPreferenceUpsertRequest(BaseModel):
    value: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str | None = "user"


class UserPreferenceListResponse(BaseModel):
    items: list[UserPreference] = Field(default_factory=list)


class AgentMemory(BaseModel):
    id: UUID | None = None
    user_id: UUID
    session_id: UUID | None = None
    memory_type: str
    content: str
    structured_data: dict[str, Any] = Field(default_factory=dict)
    importance: float = Field(default=0.5, ge=0.0, le=1.0)
    created_at: datetime | None = None

