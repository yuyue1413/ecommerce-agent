from pydantic import BaseModel, Field

from app.modules.catalog.review_schemas import ProductReview


class ProductSummary(BaseModel):
    id: str
    name: str
    category: str
    price: float
    image_url: str | None = None
    average_rating: float | None = None
    review_count: int = 0
    my_rating: int | None = None


class ProductFAQ(BaseModel):
    id: str
    product_id: str
    question: str
    answer: str


class ProductDetail(ProductSummary):
    description: str | None = None
    attributes: dict = Field(default_factory=dict)
    faqs: list[ProductFAQ] = Field(default_factory=list)
    reviews: list[ProductReview] = Field(default_factory=list)


class ProductListResponse(BaseModel):
    items: list[ProductSummary]
    total: int
    page: int
    page_size: int
