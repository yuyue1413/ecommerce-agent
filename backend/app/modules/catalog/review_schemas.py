from datetime import datetime

from pydantic import BaseModel, Field


class ProductReviewUpsertRequest(BaseModel):
    rating: int = Field(ge=1, le=5)
    content: str | None = Field(default=None, max_length=1000)


class ProductReview(BaseModel):
    id: str
    user_id: str | None = None
    product_id: str
    nickname: str
    rating: int
    content: str | None = None
    created_at: datetime
    updated_at: datetime


class ProductReviewListResponse(BaseModel):
    items: list[ProductReview]


class ProductRatingSummary(BaseModel):
    product_id: str
    average_rating: float | None = None
    review_count: int = 0
    my_rating: int | None = None
