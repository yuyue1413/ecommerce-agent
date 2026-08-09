from __future__ import annotations

from decimal import Decimal
import asyncio
import json
import logging
import sys
import time
from typing import Any

import asyncpg
from fastapi import HTTPException

from app.core.config import get_settings
from app.modules.chat.attachment_service import local_attachment_data_url_from_url
from app.modules.chat.url_service import normalize_external_image_url
from app.modules.search.embedding_service import EmbeddingUnavailableError, embed_multimodal_query, embed_query
from app.modules.search.rag_repository import get_product_chunk_embedding_type
from app.modules.search.retrieval.policy import DEFAULT_FALLBACK_ORDER

logger = logging.getLogger(__name__)
_validated_embedding_column_types: set[str] = set()


def _pick(values: dict[str, Any], keys: set[str]) -> dict[str, Any]:
    return {key: values[key] for key in keys}


def _runtime_override(name: str, fallback: Any) -> Any:
    service_module = sys.modules.get("app.modules.search.rag_service")
    if service_module is None:
        return fallback
    return getattr(service_module, name, fallback)


def _settings() -> Any:
    return _runtime_override("get_settings", get_settings)()


def _parallel_recall_enabled() -> bool:
    return bool(getattr(_settings(), "rag_parallel_recall_enabled", True))


async def _embed_query_cached(
    embedding_query: str,
    cache: dict[str, list[float]],
    *,
    status: dict[str, Any],
) -> list[float]:
    cache_key = _embedding_cache_key(embedding_query, [])
    if cache_key not in cache:
        cache[cache_key] = await _runtime_override("embed_query", embed_query)(embedding_query)
    return cache[cache_key]


async def _embed_image_query_cached(
    fallback_text: str,
    cache: dict[str, list[float]],
    *,
    image_refs: list[str],
    status: dict[str, Any],
) -> list[float]:
    cache_key = _embedding_cache_key("image_only", image_refs)
    if cache_key in cache:
        return cache[cache_key]
    try:
        multimodal_embed = _runtime_override("embed_multimodal_query", embed_multimodal_query)
        cache[cache_key] = await multimodal_embed(text="", image_urls=image_refs)
        status["image_embedding_used"] = True
        status["image_embedding_dimension"] = len(cache[cache_key])
        status["image_embedding_strategy"] = "image_only"
        return cache[cache_key]
    except EmbeddingUnavailableError as image_only_exc:
        status["image_embedding_error"] = str(image_only_exc)[:160]
        try:
            fallback_key = _embedding_cache_key(fallback_text, image_refs)
            if fallback_key not in cache:
                multimodal_embed = _runtime_override("embed_multimodal_query", embed_multimodal_query)
                cache[fallback_key] = await multimodal_embed(text=fallback_text, image_urls=image_refs)
            status["image_embedding_used"] = True
            status["image_embedding_fallback"] = True
            status["image_embedding_dimension"] = len(cache[fallback_key])
            status["image_embedding_error"] = str(image_only_exc)[:160]
            status["image_embedding_strategy"] = "text_image"
            cache[cache_key] = cache[fallback_key]
            return cache[cache_key]
        except EmbeddingUnavailableError as exc:
            status["image_embedding_fallback"] = True
            status["image_embedding_error"] = str(exc)[:160]
            status["image_embedding_strategy"] = "text_only_fallback"
            cache[cache_key] = await _runtime_override("embed_query", embed_query)(fallback_text)
            status["image_embedding_dimension"] = len(cache[cache_key])
            return cache[cache_key]


def _embedding_cache_key(embedding_query: str, image_refs: list[str]) -> str:
    if not image_refs:
        return embedding_query
    return f"{embedding_query}\nimages={'|'.join(image_refs)}"


def _search_signature(
    *,
    query: str,
    embedding_query: str,
    image_refs: list[str],
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    query_expansion_terms: list[str],
    boost_terms: list[str],
) -> tuple[Any, ...]:
    return (
        query,
        embedding_query,
        tuple(image_refs),
        category or "",
        str(min_price) if min_price is not None else "",
        str(max_price) if max_price is not None else "",
        str(brand or ""),
        tuple(sorted((str(key), str(value)) for key, value in (attributes or {}).items())),
        tuple(excluded_terms),
        tuple(query_expansion_terms),
        tuple(boost_terms),
    )


def _build_degradation_stages(
    *,
    query: str,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    excluded_terms: list[str] | None,
    query_expansion_terms: list[str] | None,
    recall_terms: list[str] | None,
    all_boost_terms: list[str] | None = None,
    allow_price_relaxation: bool = False,
) -> list[dict[str, Any]]:
    excluded = _unique_terms(excluded_terms or [])
    expansion = _unique_terms(query_expansion_terms or [])
    recall = _unique_terms(recall_terms or [])
    fallback_order = list(DEFAULT_FALLBACK_ORDER)
    all_boost_terms = _unique_terms(all_boost_terms or [])
    all_soft_terms = _unique_terms(all_boost_terms)
    candidates: dict[str, dict[str, Any]] = {
        "strict": _stage(
            name="strict",
            query=query,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            excluded_terms=excluded,
            recall_terms=recall,
            query_expansion_terms=[],
            boost_terms=all_boost_terms,
            dropped_soft_terms=[],
            relaxed_constraints=[],
        ),
        "drop_soft": _stage(
            name="drop_soft",
            query=query,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            excluded_terms=excluded,
            recall_terms=recall,
            query_expansion_terms=[],
            boost_terms=[],
            dropped_soft_terms=all_soft_terms,
            relaxed_constraints=["soft_preferences"],
        ),
        "expansion": _stage(
            name="expansion",
            query=query,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            excluded_terms=excluded,
            recall_terms=recall,
            query_expansion_terms=expansion,
            boost_terms=[],
            dropped_soft_terms=all_soft_terms,
            relaxed_constraints=["soft_preferences", "query_expansion_terms"],
        ),
        "same_category_catalog": _stage(
            name="same_category_catalog",
            query=query,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            excluded_terms=excluded,
            recall_terms=recall,
            query_expansion_terms=expansion,
            boost_terms=[],
            dropped_soft_terms=all_soft_terms,
            relaxed_constraints=["soft_preferences", "catalog_same_category"],
            catalog_only=True,
        ),
        "drop_subcategory": _stage(
            name="drop_subcategory",
            query=query,
            category=category,
            subcategory=None,
            min_price=min_price,
            max_price=max_price,
            excluded_terms=excluded,
            recall_terms=recall,
            query_expansion_terms=expansion,
            boost_terms=[],
            dropped_soft_terms=all_soft_terms,
            relaxed_constraints=["subcategory", "soft_preferences"],
        ),
    }
    if allow_price_relaxation:
        candidates["relax_price"] = _stage(
            name="relax_price",
            query=query,
            category=category,
            subcategory=subcategory,
            min_price=None,
            max_price=None,
            excluded_terms=excluded,
            recall_terms=recall,
            query_expansion_terms=expansion,
            boost_terms=[],
            dropped_soft_terms=all_soft_terms,
            relaxed_constraints=["min_price", "max_price", "soft_preferences"],
            price_relaxation_allowed=True,
        )
    stages = [candidates[name] for name in fallback_order if name in candidates]
    if allow_price_relaxation and "relax_price" not in fallback_order:
        stages.append(candidates["relax_price"])
    if not stages:
        stages = [candidates["strict"]]
    return stages


def _stage(
    *,
    name: str,
    query: str,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    excluded_terms: list[str],
    recall_terms: list[str] | None = None,
    query_expansion_terms: list[str],
    boost_terms: list[str],
    dropped_soft_terms: list[str],
    relaxed_constraints: list[str],
    catalog_only: bool = False,
    price_relaxation_allowed: bool = False,
) -> dict[str, Any]:
    return {
        "name": name,
        "query": str(query or "").strip(),
        "category": category,
        "subcategory": subcategory,
        "min_price": min_price,
        "max_price": max_price,
        "excluded_terms": _unique_terms(excluded_terms),
        "recall_terms": _unique_terms(recall_terms or []),
        "query_expansion_terms": _unique_terms(query_expansion_terms),
        "boost_terms": _unique_terms(boost_terms),
        "dropped_soft_terms": _unique_terms(dropped_soft_terms),
        "relaxed_constraints": _unique_terms(relaxed_constraints),
        "catalog_only": catalog_only,
        "price_relaxation_allowed": price_relaxation_allowed,
    }


def _stage_query(query: str) -> str:
    parts = [str(query or "").strip()]
    return " ".join(term for term in _unique_terms(parts) if term).strip()


def _effective_query_expansion_terms(
    *,
    query: str,
    query_expansion_terms: list[str],
) -> list[str]:
    query_text = str(query or "").strip()
    terms = _unique_terms(query_expansion_terms)
    return [term for term in terms if term != query_text][:24]


def _effective_search_terms(
    *,
    query: str,
    category: str | None,
    subcategory: str | None,
    recall_terms: list[str] | None = None,
    query_expansion_terms: list[str],
    boost_terms: list[str],
) -> list[str]:
    return _unique_terms(
        [
            str(query or "").strip(),
            str(category or "").strip(),
            str(subcategory or "").strip(),
            *(recall_terms or []),
            *query_expansion_terms,
            *boost_terms,
        ]
    )[:32]


def _embedding_query(
    query: str,
    category: str | None,
    subcategory: str | None,
    recall_terms: list[str] | None,
    query_expansion_terms: list[str],
    boost_terms: list[str],
    *,
    image_intent: str | None = None,
    visual_terms: list[str] | None = None,
) -> str:
    if image_intent == "same_product" and visual_terms:
        return " ".join(
            _unique_terms(
                [
                    *(visual_terms or []),
                    str(category or "").strip(),
                    str(subcategory or "").strip(),
                    *(recall_terms or []),
                    *boost_terms,
                    *query_expansion_terms,
                    str(query or "").strip(),
                ]
            )[:32]
        ).strip()
    return " ".join(
        _effective_search_terms(
            query=query,
            category=category,
            subcategory=subcategory,
            recall_terms=recall_terms,
            query_expansion_terms=query_expansion_terms,
            boost_terms=boost_terms,
        )
    ).strip()


def _sql_filters(
    *,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
) -> dict[str, Any]:
    filters: dict[str, Any] = {}
    if category:
        filters["category"] = str(category)
    if subcategory:
        filters["subcategory"] = str(subcategory)
    if min_price is not None:
        filters["min_price"] = str(min_price)
    if max_price is not None:
        filters["max_price"] = str(max_price)
    if brand:
        filters["brand"] = str(brand)
    if attributes:
        filters["attributes"] = {str(key): str(value) for key, value in attributes.items() if value not in (None, "")}
    if excluded_terms:
        filters["excluded_terms"] = _unique_terms(excluded_terms)
    return filters


def _input_modalities(image_refs: list[str]) -> list[str]:
    modalities = ["text"]
    if image_refs:
        modalities.append("image")
    return modalities


def _valid_embedding_image_refs(image_refs: list[str]) -> list[str]:
    result: list[str] = []
    for value in image_refs:
        text = str(value or "").strip()
        url = local_attachment_data_url_from_url(text) or normalize_external_image_url(text)
        if not url or url in result:
            continue
        if url.startswith(("http://", "https://", "data:image/")):
            result.append(url)
    return result[:3]


def _unique_terms(values: list[Any]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def _unique_product_count(rows: list[dict[str, Any]]) -> int:
    return len({str(row.get("id")) for row in rows if row.get("id") is not None})


async def _validate_embedding_column() -> None:
    settings = get_settings()
    expected = f"{settings.embedding_vector_type}({settings.embedding_dimensions})"
    if expected in _validated_embedding_column_types:
        return

    column_type = await _runtime_override("get_product_chunk_embedding_type", get_product_chunk_embedding_type)()
    if column_type != expected:
        raise HTTPException(
            status_code=503,
            detail={
                "code": "EMBEDDING_DIMENSION_MISMATCH",
                "message": f"Database embedding column is {column_type}, but runtime expects {expected}",
            },
        )
    _validated_embedding_column_types.add(expected)


def clear_embedding_column_validation_cache() -> None:
    _validated_embedding_column_types.clear()


__all__ = [
    name
    for name in globals()
    if (name.startswith("_") and not name.startswith("__")) or name == "clear_embedding_column_validation_cache"
]
