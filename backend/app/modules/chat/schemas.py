from typing import Any

from pydantic import BaseModel, Field

from app.modules.commerce.cart_schemas import CartResponse


class ChatAttachment(BaseModel):
    id: str = Field(min_length=1, max_length=128)
    type: str = Field(default="image", min_length=1, max_length=32)
    url: str = Field(min_length=1, max_length=2048)
    mime_type: str | None = Field(default=None, max_length=128)
    width: int | None = Field(default=None, ge=1, le=20000)
    height: int | None = Field(default=None, ge=1, le=20000)
    source: str | None = Field(default=None, max_length=64)


class ChatStreamRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    session_id: str | None = None
    user_id: str = Field(default="local-dev-user", min_length=1, max_length=128)
    location_city: str | None = None
    location_lat: float | None = None
    location_lng: float | None = None
    client_timezone: str | None = None
    clarification_answer: dict[str, Any] | None = None
    attachments: list[ChatAttachment] = Field(default_factory=list, max_length=3)


class ProductCard(BaseModel):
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
    best_sku: dict[str, Any] | None = None
    price_range: dict[str, float | None] | None = None
    review_summary: str | None = None


class ChatStartEvent(BaseModel):
    type: str = "start"
    message_id: str
    session_id: str


class ChatDeltaEvent(BaseModel):
    type: str = "delta"
    content: str


class ChatProductCardsEvent(BaseModel):
    type: str = "product_cards"
    items: list[ProductCard]


class ChatClarificationEvent(BaseModel):
    type: str = "clarification"
    question: str
    options: list[str]


class ChatCompareTableEvent(BaseModel):
    type: str = "compare_table"
    columns: list[str]
    rows: list[list[str]]
    conclusion: str


class ChatCartUpdateEvent(BaseModel):
    type: str = "cart_update"
    action: str
    message: str
    cart: CartResponse


class ChatDoneEvent(BaseModel):
    type: str = "done"


class ChatErrorEvent(BaseModel):
    type: str = "error"
    code: str
    message: str
