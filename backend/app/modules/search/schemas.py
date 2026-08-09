from typing import Any

from pydantic import BaseModel, Field

from app.modules.catalog.product_schemas import ProductSummary


class RAGEvidence(BaseModel):
    chunk_type: str
    content: str
    score: float
    chunk_id: str | None = None
    source_table: str | None = None
    source_id: str | None = None
    topic: str | None = None
    sentiment: str | None = None
    rating: float | None = None
    trust_level: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RAGSearchItem(BaseModel):
    product: ProductSummary
    score: float
    evidence: list[RAGEvidence] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class RAGSearchResponse(BaseModel):
    query: str
    top_k: int
    items: list[RAGSearchItem] = Field(default_factory=list)
    metadata: dict = Field(default_factory=dict)
