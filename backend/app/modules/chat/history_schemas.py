from datetime import datetime

from pydantic import BaseModel, Field


class ChatHistoryProductCard(BaseModel):
    product_id: str
    name: str
    price: float
    image_url: str | None = None
    reason: str
    average_rating: float | None = None
    review_count: int = 0
    my_rating: int | None = None
    highlights: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    best_sku: dict | None = None
    price_range: dict | None = None
    review_summary: str | None = None


class ChatHistoryItem(BaseModel):
    id: str
    type: str
    role: str | None = None
    content: str | None = None
    trace_id: str | None = None
    cards: list[ChatHistoryProductCard] = Field(default_factory=list)
    question: str | None = None
    options: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)
    conclusion: str | None = None
    created_at: datetime | None = None


class ChatHistorySessionSummary(BaseModel):
    session_id: str
    title: str
    created_at: datetime
    updated_at: datetime
    last_message_at: datetime | None = None


class ChatHistorySessionListResponse(BaseModel):
    sessions: list[ChatHistorySessionSummary] = Field(default_factory=list)


class ChatHistorySessionDetail(ChatHistorySessionSummary):
    items: list[ChatHistoryItem] = Field(default_factory=list)
