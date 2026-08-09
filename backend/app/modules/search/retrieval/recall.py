from __future__ import annotations

from decimal import Decimal
import asyncio
import logging
from time import perf_counter
from typing import Any

import asyncpg

from app.core.config import get_settings
from app.modules.search.embedding_service import EmbeddingUnavailableError
from app.modules.search.retrieval.fusion import _apply_hybrid_scores, _tag_recall_rows, _unique_terms
from app.modules.search.rag_repository import search_product_chunks, search_product_images_by_embedding
from app.modules.search.retrieval.support import (
    _embed_image_query_cached,
    _embed_query_cached,
    _pick,
    _runtime_override,
    _unique_product_count,
)

logger = logging.getLogger(__name__)


def _settings() -> Any:
    return _runtime_override("get_settings", get_settings)()


async def _recall_stage_rows(
    *,
    embedding_query: str,
    visual_embedding_query: str,
    embedding_cache: dict[str, list[float]],
    embedding_status: dict[str, Any],
    image_refs: list[str],
    top_k: int,
    product_ids: list[str] | None = None,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    question_type: str,
    retrieval_focus: list[str],
    effective_retrieval_focus: list[str],
    effective_search_terms: list[str],
    visual_recall_terms: list[str],
    include_text: bool = True,
    include_visual_text: bool = True,
    include_image: bool = True,
    timeout_seconds: float | None = None,
    tier: str = "semantic",
) -> dict[str, Any]:
    settings = _settings()
    if not getattr(settings, "rag_parallel_recall_enabled", True):
        return await _recall_stage_rows_sequential(
            embedding_query=embedding_query,
            visual_embedding_query=visual_embedding_query,
            embedding_cache=embedding_cache,
            embedding_status=embedding_status,
            image_refs=image_refs,
            top_k=top_k,
            product_ids=product_ids,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=excluded_terms,
            question_type=question_type,
            retrieval_focus=retrieval_focus,
            effective_retrieval_focus=effective_retrieval_focus,
            effective_search_terms=effective_search_terms,
            visual_recall_terms=visual_recall_terms,
            include_text=include_text,
            include_visual_text=include_visual_text,
            include_image=include_image,
            tier=tier,
        )

    tasks: dict[str, asyncio.Task] = {}
    if include_text:
        tasks["text"] = asyncio.create_task(
            _timed_channel(
                "text",
                _recall_text_rows(
                    embedding_query=embedding_query,
                    embedding_cache=embedding_cache,
                    embedding_status=embedding_status,
                    top_k=top_k,
                    product_ids=product_ids,
                    category=category,
                    subcategory=subcategory,
                    min_price=min_price,
                    max_price=max_price,
                    brand=brand,
                    attributes=attributes,
                    excluded_terms=excluded_terms,
                    question_type=question_type,
                    retrieval_focus=retrieval_focus,
                    effective_retrieval_focus=effective_retrieval_focus,
                    effective_search_terms=effective_search_terms,
                ),
            )
        )
    if include_visual_text and visual_embedding_query:
        tasks["visual_text"] = asyncio.create_task(
            _timed_channel(
                "visual_text",
                _recall_visual_text_rows(
                    visual_embedding_query=visual_embedding_query,
                    embedding_cache=embedding_cache,
                    embedding_status=embedding_status,
                    top_k=top_k,
                    product_ids=product_ids,
                    category=category,
                    subcategory=subcategory,
                    min_price=min_price,
                    max_price=max_price,
                    brand=brand,
                    attributes=attributes,
                    excluded_terms=excluded_terms,
                    question_type=question_type,
                    retrieval_focus=retrieval_focus,
                    effective_retrieval_focus=effective_retrieval_focus,
                    effective_search_terms=effective_search_terms,
                    visual_recall_terms=visual_recall_terms,
                ),
            )
        )
    if include_image and image_refs:
        tasks["image"] = asyncio.create_task(
            _timed_channel(
                "image",
                _recall_image_rows(
                    embedding_query=embedding_query,
                    embedding_cache=embedding_cache,
                    embedding_status=embedding_status,
                    image_refs=image_refs,
                    top_k=top_k,
                    product_ids=product_ids,
                    category=category,
                    subcategory=subcategory,
                    min_price=min_price,
                    max_price=max_price,
                    brand=brand,
                    attributes=attributes,
                    excluded_terms=excluded_terms,
                ),
            )
        )

    if not tasks:
        return {
            "chunk_rows": [],
            "visual_text_rows": [],
            "image_rows": [],
            "visual_embedding_query": visual_embedding_query,
            "image_recall_error": None,
            "parallel_recall_timeout": False,
            "parallel_recall_errors": {},
            "channel_timings": {},
        }

    effective_timeout = float(
        timeout_seconds if timeout_seconds is not None else getattr(settings, "rag_stage_timeout_seconds", 1.2)
    )
    task_names = {task: name for name, task in tasks.items()}
    done, pending = await asyncio.wait(tasks.values(), timeout=effective_timeout)
    for task in pending:
        task.cancel()
    if pending:
        logger.warning(
            "RAG %s recall tier timed out timeout_seconds=%s pending=%s",
            tier,
            effective_timeout,
            [task_names[task] for task in pending],
        )

    result: dict[str, Any] = {
        "chunk_rows": [],
        "visual_text_rows": [],
        "image_rows": [],
        "visual_embedding_query": visual_embedding_query,
        "parallel_recall_timeout": bool(pending),
        "parallel_recall_errors": {},
        "channel_timings": {},
    }
    for task in pending:
        name = task_names[task]
        result["parallel_recall_errors"][name] = "channel_timeout"
        result["channel_timings"][name] = {
            "tier": tier,
            "elapsed_ms": round(effective_timeout * 1000, 2),
            "timeout": True,
            "error": "channel_timeout",
            "hits": 0,
        }
        if name == "image":
            result["image_recall_error"] = "channel_timeout"
    for task in done:
        name = task_names[task]
        value = task.result()
        result["channel_timings"][name] = {
            "tier": tier,
            "elapsed_ms": value["elapsed_ms"],
            "timeout": False,
            "error": value["error_text"],
            "hits": _unique_product_count(value["rows"]),
        }
        if value["error"] is not None:
            if name == "text" and isinstance(value["error"], EmbeddingUnavailableError):
                raise value["error"]
            error = f"{value['error'].__class__.__name__}: {str(value['error'])[:160]}"
            result["parallel_recall_errors"][name] = error
            if name == "image":
                result["image_recall_error"] = error
            logger.warning("RAG %s recall failed; continuing with other branches: %s", name, value["error"])
            continue
        if name == "text":
            result["chunk_rows"] = value["rows"]
        elif name == "visual_text":
            result["visual_text_rows"] = value["rows"]
        elif name == "image":
            result["image_rows"] = value["rows"]
    return result


async def _recall_stage_rows_sequential(**kwargs) -> dict[str, Any]:
    text_rows = []
    if kwargs.get("include_text", True):
        text_rows = await _recall_text_rows(**_pick(kwargs, _TEXT_RECALL_KEYS))
    visual_embedding_query = kwargs["visual_embedding_query"]
    visual_rows = []
    if kwargs.get("include_visual_text", True) and visual_embedding_query:
        visual_rows = await _recall_visual_text_rows(**_pick(kwargs, _VISUAL_TEXT_RECALL_KEYS))
    image_rows = []
    image_error = None
    if kwargs.get("include_image", True) and kwargs["image_refs"]:
        try:
            image_rows = await _recall_image_rows(**_pick(kwargs, _IMAGE_RECALL_KEYS))
        except asyncpg.PostgresError as exc:
            image_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
            logger.warning("Product image vector recall failed; continuing with chunk recall: %s", exc)
    return {
        "chunk_rows": text_rows,
        "visual_text_rows": visual_rows,
        "image_rows": image_rows,
        "visual_embedding_query": visual_embedding_query,
        "image_recall_error": image_error,
        "parallel_recall_timeout": False,
        "parallel_recall_errors": {},
        "channel_timings": {
            "text": {
                "tier": kwargs.get("tier", "semantic"),
                "hits": _unique_product_count(text_rows),
                "timeout": False,
                "error": None,
            },
            "visual_text": {
                "tier": kwargs.get("tier", "enhanced"),
                "hits": _unique_product_count(visual_rows),
                "timeout": False,
                "error": None,
            },
            "image": {
                "tier": kwargs.get("tier", "enhanced"),
                "hits": _unique_product_count(image_rows),
                "timeout": False,
                "error": image_error,
            },
        },
    }


async def _timed_channel(name: str, awaitable) -> dict[str, Any]:
    started = perf_counter()
    try:
        rows = await awaitable
        error = None
    except Exception as exc:  # noqa: BLE001 - caller decides whether error is fatal.
        rows = []
        error = exc
    return {
        "name": name,
        "rows": rows,
        "error": error,
        "error_text": None if error is None else f"{error.__class__.__name__}: {str(error)[:160]}",
        "elapsed_ms": round((perf_counter() - started) * 1000, 2),
    }


async def _recall_text_rows(
    *,
    embedding_query: str,
    embedding_cache: dict[str, list[float]],
    embedding_status: dict[str, Any],
    top_k: int,
    product_ids: list[str] | None,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    question_type: str,
    retrieval_focus: list[str],
    effective_retrieval_focus: list[str],
    effective_search_terms: list[str],
) -> list[dict[str, Any]]:
    query_embedding = await _embed_query_cached(embedding_query, embedding_cache, status=embedding_status)
    rows = await _runtime_override("search_product_chunks", search_product_chunks)(
        query_embedding=query_embedding,
        top_k=top_k,
        product_ids=product_ids,
        category=category,
        subcategory=subcategory,
        min_price=min_price,
        max_price=max_price,
        brand=brand,
        attributes=attributes,
        excluded_terms=excluded_terms,
        question_type=question_type,
        retrieval_focus=retrieval_focus,
    )
    rows = _tag_recall_rows(rows, "text")
    return _apply_hybrid_scores(
        rows,
        question_type=question_type,
        retrieval_focus=effective_retrieval_focus,
        effective_search_terms=effective_search_terms,
    )


async def _recall_visual_text_rows(
    *,
    visual_embedding_query: str,
    embedding_cache: dict[str, list[float]],
    embedding_status: dict[str, Any],
    top_k: int,
    product_ids: list[str] | None,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    question_type: str,
    retrieval_focus: list[str],
    effective_retrieval_focus: list[str],
    effective_search_terms: list[str],
    visual_recall_terms: list[str],
) -> list[dict[str, Any]]:
    query_embedding = await _embed_query_cached(visual_embedding_query, embedding_cache, status=embedding_status)
    rows = await _runtime_override("search_product_chunks", search_product_chunks)(
        query_embedding=query_embedding,
        top_k=top_k,
        product_ids=product_ids,
        category=category,
        subcategory=subcategory,
        min_price=min_price,
        max_price=max_price,
        brand=brand,
        attributes=attributes,
        excluded_terms=excluded_terms,
        question_type=question_type,
        retrieval_focus=_unique_terms([*retrieval_focus, *visual_recall_terms])[:16],
    )
    rows = _tag_recall_rows(rows, "visual_text")
    return _apply_hybrid_scores(
        rows,
        question_type=question_type,
        retrieval_focus=_unique_terms([*effective_retrieval_focus, *visual_recall_terms])[:16],
        effective_search_terms=_unique_terms([*effective_search_terms, *visual_recall_terms])[:32],
    )


async def _recall_image_rows(
    *,
    embedding_query: str,
    embedding_cache: dict[str, list[float]],
    embedding_status: dict[str, Any],
    image_refs: list[str],
    top_k: int,
    product_ids: list[str] | None,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
) -> list[dict[str, Any]]:
    query_embedding = await _embed_image_query_cached(
        embedding_query,
        embedding_cache,
        image_refs=image_refs,
        status=embedding_status,
    )
    return await _runtime_override("search_product_images_by_embedding", search_product_images_by_embedding)(
        query_embedding=query_embedding,
        top_k=top_k,
        product_ids=product_ids,
        category=category,
        subcategory=subcategory,
        min_price=min_price,
        max_price=max_price,
        brand=brand,
        attributes=attributes,
        excluded_terms=excluded_terms,
    )


_TEXT_RECALL_KEYS = {
    "embedding_query",
    "embedding_cache",
    "embedding_status",
    "top_k",
    "product_ids",
    "category",
    "subcategory",
    "min_price",
    "max_price",
    "brand",
    "attributes",
    "excluded_terms",
    "question_type",
    "retrieval_focus",
    "effective_retrieval_focus",
    "effective_search_terms",
}
_VISUAL_TEXT_RECALL_KEYS = {
    "visual_embedding_query",
    "embedding_cache",
    "embedding_status",
    "top_k",
    "product_ids",
    "category",
    "subcategory",
    "min_price",
    "max_price",
    "brand",
    "attributes",
    "excluded_terms",
    "question_type",
    "retrieval_focus",
    "effective_retrieval_focus",
    "effective_search_terms",
    "visual_recall_terms",
}
_IMAGE_RECALL_KEYS = {
    "embedding_query",
    "embedding_cache",
    "embedding_status",
    "image_refs",
    "top_k",
    "product_ids",
    "category",
    "subcategory",
    "min_price",
    "max_price",
    "brand",
    "attributes",
    "excluded_terms",
}
