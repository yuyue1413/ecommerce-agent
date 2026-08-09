from __future__ import annotations

import asyncio
import logging
import sys
import time
from typing import Any

from app.core.config import get_settings
from app.modules.catalog.product_schemas import ProductSummary
from app.modules.catalog.product_service import product_image_url
from app.modules.catalog.review_repository import fetch_product_rating_summaries
from app.modules.search.rag_fusion import _distance_to_score, _float, _json_dict, _jsonish, _row_score
from app.modules.search.schemas import RAGEvidence, RAGSearchItem

logger = logging.getLogger(__name__)
def _group_search_rows(*, base_url: str, rows: list[dict[str, Any]], top_k: int) -> list[RAGSearchItem]:
    grouped: dict[str, RAGSearchItem] = {}
    for row in rows:
        product_id = row["id"]
        score = _row_score(row)
        evidence_score = _distance_to_score(row.get("distance"))
        source_metadata = {
            **_json_dict(row.get("source_metadata")),
            **_row_match_metadata(row),
        }
        evidence = RAGEvidence(
            chunk_type=str(row.get("chunk_type") or "unknown"),
            content=str(row.get("content") or ""),
            score=evidence_score,
            chunk_id=str(row.get("chunk_id")) if row.get("chunk_id") is not None else None,
            source_table=row.get("source_table"),
            source_id=row.get("source_id"),
            topic=row.get("topic") or source_metadata.get("topic"),
            sentiment=row.get("sentiment") or source_metadata.get("sentiment"),
            rating=_float(row.get("rating"), default=0.0) if row.get("rating") is not None else None,
            trust_level=row.get("trust_level") or source_metadata.get("trust_level"),
            metadata=source_metadata,
        )
        if product_id not in grouped:
            grouped[product_id] = RAGSearchItem(
                product=ProductSummary(
                    id=product_id,
                    name=row["name"],
                    category=row["category"],
                    price=float(row["price"]),
                    image_url=product_image_url(base_url, row),
                ),
                score=score,
                evidence=[evidence],
                metadata=_item_metadata(row),
            )
        elif len(grouped[product_id].evidence) < 3:
            grouped[product_id].evidence.append(evidence)
            grouped[product_id].metadata = _merge_item_metadata(grouped[product_id].metadata, row)

    items = list(grouped.values())
    items.sort(key=lambda item: item.score, reverse=True)
    return items[:top_k]


def _item_metadata(row: dict[str, Any]) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "brand": row.get("brand"),
        "sub_category": row.get("sub_category"),
        "price_min": _optional_float(row.get("price_min")),
        "price_max": _optional_float(row.get("price_max")),
        "feature_tags": _jsonish(row.get("feature_tags")) or [],
        "risk_groups": _jsonish(row.get("risk_groups")) or [],
        "suitable_groups": _jsonish(row.get("suitable_groups")) or [],
        "recommend_summary": row.get("recommend_summary"),
        "best_sku": _jsonish(row.get("best_sku")),
        "review_summary": _jsonish(row.get("review_summary")),
        "score_breakdown": row.get("score_breakdown") or {},
        "match_sources": row.get("match_sources") or [],
        "text_score": row.get("text_score"),
        "visual_text_score": row.get("visual_text_score"),
        "image_score": row.get("image_score"),
        "hard_filter_match": row.get("hard_filter_match"),
        "quality_score": row.get("quality_score"),
        "recall_source": row.get("recall_source"),
    }
    return {key: value for key, value in metadata.items() if value not in (None, "", [])}


def _merge_item_metadata(existing: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    merged = dict(existing or {})
    for key, value in _item_metadata(row).items():
        merged.setdefault(key, value)
    return merged


def _optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    return _float(value)


def _row_match_metadata(row: dict[str, Any]) -> dict[str, Any]:
    metadata = {
        "recall_source": row.get("recall_source"),
        "match_sources": row.get("match_sources") or [],
        "text_score": row.get("text_score"),
        "visual_text_score": row.get("visual_text_score"),
        "image_score": row.get("image_score"),
        "hard_filter_match": row.get("hard_filter_match"),
        "quality_score": row.get("quality_score"),
        "matched_image_url": row.get("matched_image_url"),
        "image_is_primary": row.get("image_is_primary"),
        "visual_match": row.get("visual_match"),
    }
    return {key: value for key, value in metadata.items() if value not in (None, "", [])}


async def _apply_rating_summaries(items: list[RAGSearchItem]) -> dict[str, Any]:
    started_at = time.perf_counter()
    product_ids = [item.product.id for item in items]
    settings = get_settings()
    timeout_seconds = float(settings.rag_rating_summary_timeout_seconds)
    metadata: dict[str, Any] = {
        "rating_summary_status": "skipped",
        "rating_summary_product_count": len(product_ids),
        "rating_summary_applied_count": 0,
        "rating_summary_timeout_seconds": timeout_seconds,
    }
    if not product_ids:
        metadata["rating_summary_elapsed_ms"] = _elapsed_ms(started_at)
        return metadata

    try:
        fetch_ratings = _runtime_override("fetch_product_rating_summaries", fetch_product_rating_summaries)
        rating_map = await _await_without_cancelling_on_timeout(
            fetch_ratings(product_ids=product_ids, user_id=None),
            timeout_seconds=timeout_seconds,
        )
    except TimeoutError:
        logger.warning(
            "Product rating summary fetch timed out product_count=%s timeout_seconds=%s",
            len(product_ids),
            timeout_seconds,
        )
        metadata["rating_summary_status"] = "timeout"
        metadata["rating_summary_elapsed_ms"] = _elapsed_ms(started_at)
        return metadata
    except Exception as exc:  # noqa: BLE001 - ratings should not block product recall
        logger.warning("Product rating summary fetch failed; continuing without ratings: %s", exc)
        metadata["rating_summary_status"] = "failed"
        metadata["rating_summary_error_code"] = exc.__class__.__name__
        metadata["rating_summary_elapsed_ms"] = _elapsed_ms(started_at)
        return metadata

    applied_count = 0
    for item in items:
        rating = rating_map.get(item.product.id) or {}
        if rating:
            applied_count += 1
        item.product.average_rating = rating.get("average_rating")
        item.product.review_count = int(rating.get("review_count") or 0)
        item.product.my_rating = rating.get("my_rating")

    metadata["rating_summary_status"] = "applied"
    metadata["rating_summary_applied_count"] = applied_count
    metadata["rating_summary_elapsed_ms"] = _elapsed_ms(started_at)
    return metadata


async def _await_without_cancelling_on_timeout(coro, *, timeout_seconds: float):
    task = asyncio.create_task(coro)
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout=timeout_seconds)
    except TimeoutError:
        task.add_done_callback(_consume_task_exception)
        raise
    except asyncio.CancelledError:
        task.cancel()
        task.add_done_callback(_consume_task_exception)
        raise


def _consume_task_exception(task: asyncio.Task) -> None:
    try:
        task.exception()
    except asyncio.CancelledError:
        return
    except Exception:
        return


def _elapsed_ms(started_at: float) -> float:
    return round((time.perf_counter() - started_at) * 1000, 2)


def _distance_to_score(distance: Any) -> float:
    if distance is None:
        return 0.0
    score = 1.0 - float(distance)
    return round(max(0.0, min(1.0, score)), 4)

def _runtime_override(name: str, fallback: Any) -> Any:
    service_module = sys.modules.get("app.modules.search.rag_service")
    if service_module is None:
        return fallback
    return getattr(service_module, name, fallback)


__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]
