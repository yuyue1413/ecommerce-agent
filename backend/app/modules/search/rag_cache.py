from __future__ import annotations

from decimal import Decimal
import time
from typing import Any

from app.core.config import get_settings
from app.core.runtime_cache import TTLCache, fingerprint_payload
from app.modules.search.embedding_service import embed_multimodal_query, embed_query
from app.modules.search.rag_repository import (
    search_catalog_products,
    search_product_chunks,
    search_product_images_by_embedding,
)
from app.modules.search.schemas import RAGSearchResponse

_rag_search_result_cache = TTLCache(max_size=256, default_ttl_seconds=120)


def rag_search_result_cache_key(
    *,
    base_url: str,
    query: str,
    top_k: int,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str] | None,
    query_expansion_terms: list[str] | None,
    recall_terms: list[str] | None,
    image_refs: list[str] | None,
    image_intent: str | None,
    visual_terms: list[str] | None,
    visual_attributes: dict[str, Any] | None,
    visual_soft_attributes: dict[str, Any] | None = None,
    boost_terms: list[str] | None = None,
    ranking_hints: list[str] | None = None,
    question_type: str | None = None,
    retrieval_focus: list[str] | None = None,
    core_product_type: str | None = None,
    core_product_aliases: list[str] | None = None,
    must_match_product_type: bool = False,
    taxonomy_path: list[str] | None = None,
    blocked_product_types: list[str] | None = None,
    allowed_product_type_aliases: list[str] | None = None,
    hard_constraints: list[str] | None = None,
    soft_constraints: list[str] | None = None,
    negative_constraints: list[str] | None = None,
    inferred_constraints: list[str] | None = None,
    relaxable_constraints: list[str] | None = None,
    non_relaxable_constraints: list[str] | None = None,
) -> str | None:
    settings = get_settings()
    if not getattr(settings, "rag_result_cache_enabled", True):
        return None
    if image_refs:
        return None
    _rag_search_result_cache.max_size = int(getattr(settings, "rag_result_cache_max_size", 256))
    _rag_search_result_cache.default_ttl_seconds = float(getattr(settings, "rag_result_cache_ttl_seconds", 120))
    return fingerprint_payload(
        {
            "base_url": str(base_url or "").rstrip("/"),
            "query": query,
            "top_k": top_k,
            "category": category,
            "subcategory": subcategory,
            "min_price": str(min_price) if min_price is not None else None,
            "max_price": str(max_price) if max_price is not None else None,
            "brand": brand,
            "attributes": attributes or {},
            "excluded_terms": excluded_terms or [],
            "query_expansion_terms": query_expansion_terms or [],
            "recall_terms": recall_terms or [],
            "image_intent": image_intent,
            "visual_terms": visual_terms or [],
            "visual_attributes": visual_attributes or {},
            "visual_soft_attributes": visual_soft_attributes or {},
            "boost_terms": boost_terms or [],
            "ranking_hints": ranking_hints or [],
            "question_type": question_type,
            "retrieval_focus": retrieval_focus or [],
            "core_product_type": core_product_type,
            "core_product_aliases": core_product_aliases or [],
            "must_match_product_type": bool(must_match_product_type),
            "taxonomy_path": taxonomy_path or [],
            "blocked_product_types": blocked_product_types or [],
            "allowed_product_type_aliases": allowed_product_type_aliases or [],
            "hard_constraints": hard_constraints or [],
            "soft_constraints": soft_constraints or [],
            "negative_constraints": negative_constraints or [],
            "inferred_constraints": inferred_constraints or [],
            "relaxable_constraints": relaxable_constraints or [],
            "non_relaxable_constraints": non_relaxable_constraints or [],
            "embedding_model": settings.embedding_model,
            "embedding_dimensions": settings.embedding_dimensions,
            "runtime_signature": rag_runtime_signature(),
        },
        version="rag-search-result-v1",
    )


def get_cached_rag_search_response(cache_key: str, *, started_at: float) -> RAGSearchResponse | None:
    cached = _rag_search_result_cache.get(cache_key)
    if cached is None:
        return None
    response = RAGSearchResponse.model_validate(cached)
    response.metadata = dict(response.metadata or {})
    response.metadata["elapsed_ms"] = _elapsed_ms(started_at)
    response.metadata["rag_result_cache"] = {"status": "hit"}
    return response


def store_rag_search_response(cache_key: str, response: RAGSearchResponse) -> None:
    _rag_search_result_cache.set(cache_key, response.model_dump(mode="json"))


def clear_rag_search_result_cache() -> None:
    _rag_search_result_cache.clear()


def rag_runtime_signature() -> tuple[int, int, int, int, int]:
    return (
        id(embed_query),
        id(embed_multimodal_query),
        id(search_product_chunks),
        id(search_product_images_by_embedding),
        id(search_catalog_products),
    )


def _elapsed_ms(started_at: float) -> float:
    return round((time.perf_counter() - started_at) * 1000, 2)
