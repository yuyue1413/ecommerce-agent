from decimal import Decimal
import asyncio
import logging
import time
from typing import Any

import asyncpg
from fastapi import HTTPException

from app.core.config import get_settings
from app.core.errors import DatabaseUnavailableError
from app.modules.catalog.review_repository import fetch_product_rating_summaries
from app.modules.search.rag_repository import (
    get_product_chunk_embedding_type,
    product_image_embedding_diagnostics,
    prefilter_catalog_product_ids,
    search_catalog_products,
    search_product_chunks,
    search_product_images_by_embedding,
)
from app.modules.search.schemas import RAGSearchResponse
from app.modules.search.embedding_service import EmbeddingUnavailableError, embed_multimodal_query, embed_query
from app.modules.search.retrieval.cache import (
    clear_rag_search_result_cache,
    get_cached_rag_search_response as _get_cached_rag_search_response,
    rag_search_result_cache_key as _rag_search_result_cache_key,
    store_rag_search_response as _store_rag_search_response,
)
from app.modules.search.retrieval.fusion import *  # noqa: F403
from app.modules.search.retrieval.policy import (
    CATALOG_CHANNEL_TIMEOUT_SECONDS,
    RECALL_TIER_ORDER,
    RECALL_TIER_TIMEOUT_SECONDS,
)
from app.modules.search.retrieval.recall import _recall_stage_rows
from app.modules.search.retrieval.response_builder import *  # noqa: F403
from app.modules.search.retrieval.support import *  # noqa: F403
from app.modules.catalog.catalog_taxonomy import (
    blocked_product_type_matches,
    product_type_by_id,
    product_type_matches_text,
    resolve_product_type,
)

logger = logging.getLogger(__name__)


async def search_products(
    *,
    base_url: str,
    query: str,
    top_k: int,
    category: str | None = None,
    subcategory: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
    attributes: dict[str, Any] | None = None,
    excluded_terms: list[str] | None = None,
    query_expansion_terms: list[str] | None = None,
    recall_terms: list[str] | None = None,
    image_refs: list[str] | None = None,
    image_intent: str | None = None,
    visual_terms: list[str] | None = None,
    visual_attributes: dict[str, Any] | None = None,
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
) -> RAGSearchResponse:
    started_at = time.perf_counter()
    metadata: dict[str, Any] = {}
    cache_key = _rag_search_result_cache_key(
        base_url=base_url,
        query=query,
        top_k=top_k,
        category=category,
        subcategory=subcategory,
        min_price=min_price,
        max_price=max_price,
        brand=brand,
        attributes=attributes,
        excluded_terms=excluded_terms,
        query_expansion_terms=query_expansion_terms,
        recall_terms=recall_terms,
        image_refs=image_refs,
        image_intent=image_intent,
        visual_terms=visual_terms,
        visual_attributes=visual_attributes,
        visual_soft_attributes=visual_soft_attributes,
        boost_terms=boost_terms,
        ranking_hints=ranking_hints,
        question_type=question_type,
        retrieval_focus=retrieval_focus,
        core_product_type=core_product_type,
        core_product_aliases=core_product_aliases,
        must_match_product_type=must_match_product_type,
        taxonomy_path=taxonomy_path,
        blocked_product_types=blocked_product_types,
        allowed_product_type_aliases=allowed_product_type_aliases,
        hard_constraints=hard_constraints,
        soft_constraints=soft_constraints,
        negative_constraints=negative_constraints,
        inferred_constraints=inferred_constraints,
        relaxable_constraints=relaxable_constraints,
        non_relaxable_constraints=non_relaxable_constraints,
    )
    if cache_key is not None:
        cached_response = _get_cached_rag_search_response(cache_key, started_at=started_at)
        if cached_response is not None:
            return cached_response

    try:
        await _validate_embedding_column()
        rows, metadata = await _search_with_degradation(
            query=query,
            top_k=top_k,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=excluded_terms,
            query_expansion_terms=query_expansion_terms,
            recall_terms=recall_terms,
            image_refs=image_refs,
            image_intent=image_intent,
            visual_terms=visual_terms,
            visual_attributes=visual_attributes,
            visual_soft_attributes=visual_soft_attributes,
            boost_terms=boost_terms,
            ranking_hints=ranking_hints,
            question_type=question_type,
            retrieval_focus=retrieval_focus,
            core_product_type=core_product_type,
            core_product_aliases=core_product_aliases,
            must_match_product_type=must_match_product_type,
            taxonomy_path=taxonomy_path,
            blocked_product_types=blocked_product_types,
            allowed_product_type_aliases=allowed_product_type_aliases,
            hard_constraints=hard_constraints,
            soft_constraints=soft_constraints,
            negative_constraints=negative_constraints,
            inferred_constraints=inferred_constraints,
            relaxable_constraints=relaxable_constraints,
            non_relaxable_constraints=non_relaxable_constraints,
        )
        items = _group_search_rows(base_url=base_url, rows=rows, top_k=top_k)
        metadata.update(await _apply_rating_summaries(items))
        metadata = _compact_search_metadata(metadata)
        metadata["valid_hits"] = len(items)
        metadata["valid_product_count"] = len(items)
        metadata["candidate_count"] = metadata.get("candidate_count", len(items))
    except EmbeddingUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "EMBEDDING_UNAVAILABLE", "message": str(exc) or "Embedding service is unavailable"},
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"},
        ) from exc
    except asyncpg.PostgresError as exc:
        logger.warning("RAG database query failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail={"code": "RAG_DATABASE_ERROR", "message": str(exc)},
        ) from exc
    except Exception as exc:
        logger.exception("RAG search failed: %s", exc)
        raise HTTPException(
            status_code=503,
            detail={"code": "RAG_SEARCH_FAILED", "message": str(exc)},
        ) from exc

    elapsed_ms = round((time.perf_counter() - started_at) * 1000, 2)
    logger.info(
        "RAG search completed query=%r category=%r min_price=%r max_price=%r brand=%r attributes=%r excluded_terms=%r top_k=%s stage=%r effective_terms=%r hits=%s elapsed_ms=%s",
        query,
        category,
        min_price,
        max_price,
        brand,
        attributes,
        excluded_terms,
        top_k,
        metadata.get("final_stage"),
        metadata.get("search_degradation", {}).get("terms"),
        len(items),
        elapsed_ms,
    )
    metadata["elapsed_ms"] = elapsed_ms
    response = RAGSearchResponse(query=query, top_k=top_k, items=items, metadata=metadata)
    if cache_key is not None:
        response.metadata["rag_result_cache"] = {"status": "stored"}
        _store_rag_search_response(cache_key, response)
    else:
        response.metadata["rag_result_cache"] = {"status": "skipped"}
    return response


def _compact_search_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    final_stage = str(metadata.get("final_stage") or metadata.get("fallback_stage") or "none")
    stage_attempts = [
        _compact_stage_attempt(attempt) for attempt in metadata.get("stage_attempts") or [] if isinstance(attempt, dict)
    ]
    recall_channels = _compact_recall_channels(metadata.get("recall_channels") or {})
    relaxed_constraints = _unique_terms(metadata.get("relaxed_constraints") or [])
    dropped_soft_terms = _unique_terms(metadata.get("dropped_soft_terms") or [])
    degradation = {
        "final_stage": final_stage,
        "fallback_used": bool(metadata.get("fallback_used")),
        "relaxed_constraints": relaxed_constraints,
        "dropped_soft_terms": dropped_soft_terms,
        "price_relaxation_allowed": bool(metadata.get("price_relaxation_allowed")),
        "terms": _unique_terms(
            [
                metadata.get("executed_query") or metadata.get("input_query"),
                *(metadata.get("query_expansion_terms") or []),
                *(metadata.get("effective_search_terms") or []),
            ]
        )[:16],
    }
    return {
        "final_stage": final_stage,
        "fallback_used": bool(metadata.get("fallback_used")),
        "final_hits": int(metadata.get("final_hits") or 0),
        "final_product_count": int(metadata.get("final_product_count") or metadata.get("valid_hits") or 0),
        "valid_hits": int(metadata.get("valid_hits") or 0),
        "invalid_hits": int(metadata.get("invalid_hits") or 0),
        "candidate_count": int(metadata.get("candidate_count") or 0),
        "rag_hits": int(metadata.get("rag_hits") or 0),
        "catalog_hits": int(metadata.get("catalog_hits") or 0),
        "valid_products": _limit_metadata_list(metadata.get("valid_products"), 10),
        "filtered_products": _limit_metadata_list(metadata.get("filtered_products"), 20),
        "invalid_reasons": metadata.get("invalid_reasons") or {},
        "recall_channels": recall_channels,
        "channel_counts": {
            key: value.get("hits", 0) for key, value in recall_channels.items() if isinstance(value, dict)
        },
        "image_vector_recall_enabled": bool(metadata.get("image_vector_recall_enabled")),
        "image_vector_recall_used": bool(metadata.get("image_vector_recall_used")),
        "image_vector_recall_error": metadata.get("image_vector_recall_error"),
        "image_embedding_dimension": metadata.get("image_embedding_dimension"),
        "product_image_embedding_coverage": metadata.get("product_image_embedding_coverage"),
        "product_image_embedding_dimension": metadata.get("product_image_embedding_dimension"),
        "image_recall_raw_hits": int(metadata.get("image_recall_raw_hits") or 0),
        "image_recall_valid_hits": int(metadata.get("image_recall_valid_hits") or 0),
        "visual_text_recall_raw_hits": int(metadata.get("visual_text_recall_raw_hits") or 0),
        "visual_text_recall_valid_hits": int(metadata.get("visual_text_recall_valid_hits") or 0),
        "product_image_embedding_diagnostics": metadata.get("product_image_embedding_diagnostics") or {},
        "execution_policy": metadata.get("execution_policy") or {},
        "global_pre_filter_summary": metadata.get("global_pre_filter_summary") or {},
        "stage_pre_filter_summary": metadata.get("stage_pre_filter_summary")
        or metadata.get("pre_filter_summary")
        or {},
        "pre_filter_summary": metadata.get("pre_filter_summary") or {},
        "rag_timing_summary": metadata.get("rag_timing_summary") or {},
        "stage_timing_summary": metadata.get("stage_timing_summary") or {},
        "tier_parallelism_summary": metadata.get("tier_parallelism_summary") or {},
        "fusion_summary": metadata.get("fusion_summary") or {},
        "skip_reason": metadata.get("skip_reason"),
        "zero_reason": metadata.get("zero_reason") or metadata.get("skip_reason"),
        "zero_scope": metadata.get("zero_scope"),
        "stop_search": bool(metadata.get("stop_search")),
        "channel_timings": metadata.get("channel_timings") or {},
        "stage_attempts": stage_attempts,
        "search_degradation": degradation,
        "score_breakdown": {
            "chunk_type_counts": metadata.get("chunk_type_counts") or {},
            "hybrid": _limit_metadata_list(metadata.get("hybrid_score_breakdown"), 5),
            "fusion": _limit_metadata_list(metadata.get("fusion_score_breakdown"), 5),
        },
        "input": {
            "query": metadata.get("input_query"),
            "category": metadata.get("input_category"),
            "subcategory": metadata.get("input_subcategory"),
        },
        "executed": {
            "query": metadata.get("executed_query"),
            "category": metadata.get("executed_category"),
            "subcategory": metadata.get("executed_subcategory"),
            "embedding_query": metadata.get("embedding_query"),
        },
        "filters": metadata.get("sql_filters") or {},
        "constraints": {
            "hard": metadata.get("hard_constraints") or [],
            "soft": metadata.get("soft_constraints") or [],
            "negative": metadata.get("negative_constraints") or [],
            "inferred": metadata.get("inferred_constraints") or [],
            "relaxable": metadata.get("relaxable_constraints") or [],
            "non_relaxable": metadata.get("non_relaxable_constraints") or [],
        },
        "product_validation": metadata.get("product_validation") or {},
        "core_product_type": metadata.get("core_product_type"),
        "core_product_aliases": metadata.get("core_product_aliases") or [],
        "must_match_product_type": bool(metadata.get("must_match_product_type")),
        "taxonomy_path": metadata.get("taxonomy_path") or [],
        "blocked_product_types": metadata.get("blocked_product_types") or [],
        "allowed_product_type_aliases": metadata.get("allowed_product_type_aliases") or [],
        "price_relaxation_allowed": bool(metadata.get("price_relaxation_allowed")),
        "rating_summary_status": metadata.get("rating_summary_status"),
        "rating_summary_product_count": metadata.get("rating_summary_product_count"),
        "rating_summary_applied_count": metadata.get("rating_summary_applied_count"),
    }


def _compact_stage_attempt(attempt: dict[str, Any]) -> dict[str, Any]:
    recall_channels = _compact_recall_channels(attempt.get("recall_channels") or {})
    return {
        "stage": attempt.get("stage"),
        "query": attempt.get("query") or attempt.get("executed_query"),
        "category": attempt.get("category"),
        "subcategory": attempt.get("subcategory"),
        "final_hits": int(attempt.get("final_hits") or 0),
        "valid_hits": int(attempt.get("valid_hits") or 0),
        "invalid_hits": int(attempt.get("invalid_hits") or 0),
        "rag_hits": int(attempt.get("rag_hits") or 0),
        "catalog_hits": int(attempt.get("catalog_hits") or 0),
        "valid_products": _limit_metadata_list(attempt.get("valid_products"), 5),
        "filtered_products": _limit_metadata_list(attempt.get("filtered_products"), 10),
        "invalid_reasons": attempt.get("invalid_reasons") or {},
        "relaxed_constraints": attempt.get("relaxed_constraints") or [],
        "dropped_soft_terms": attempt.get("dropped_soft_terms") or [],
        "recall_channels": recall_channels,
        "channel_counts": {
            key: value.get("hits", 0) for key, value in recall_channels.items() if isinstance(value, dict)
        },
        "executed_tiers": attempt.get("executed_tiers") or [],
        "skipped_tiers": attempt.get("skipped_tiers") or [],
        "early_stop_reason": attempt.get("early_stop_reason"),
        "tier_attempts": _limit_metadata_list(attempt.get("tier_attempts"), 8),
        "skip_reason": attempt.get("skip_reason"),
        "zero_reason": attempt.get("zero_reason") or attempt.get("skip_reason"),
        "zero_scope": attempt.get("zero_scope"),
        "stage_pre_filter_summary": attempt.get("stage_pre_filter_summary") or attempt.get("pre_filter_summary") or {},
        "pre_filter_summary": attempt.get("pre_filter_summary") or {},
        "stage_timing_summary": attempt.get("stage_timing_summary") or {},
        "tier_parallelism_summary": attempt.get("tier_parallelism_summary") or {},
        "fusion_summary": attempt.get("fusion_summary") or {},
        "channel_timings": attempt.get("channel_timings") or {},
        "product_validation": attempt.get("product_validation") or {},
        "image_vector_recall_enabled": bool(attempt.get("image_vector_recall_enabled")),
        "image_vector_recall_used": bool(attempt.get("image_vector_recall_used")),
        "image_vector_recall_error": attempt.get("image_vector_recall_error"),
        "image_embedding_dimension": attempt.get("image_embedding_dimension"),
        "product_image_embedding_coverage": attempt.get("product_image_embedding_coverage"),
        "product_image_embedding_dimension": attempt.get("product_image_embedding_dimension"),
        "image_recall_raw_hits": int(attempt.get("image_recall_raw_hits") or 0),
        "image_recall_valid_hits": int(attempt.get("image_recall_valid_hits") or 0),
        "visual_text_recall_raw_hits": int(attempt.get("visual_text_recall_raw_hits") or 0),
        "visual_text_recall_valid_hits": int(attempt.get("visual_text_recall_valid_hits") or 0),
    }


def _compact_recall_channels(channels: dict[str, Any]) -> dict[str, Any]:
    compact: dict[str, Any] = {}
    seen_products: set[tuple[str, ...]] = set()
    for name, value in channels.items():
        if not isinstance(value, dict):
            continue
        products = tuple(str(item) for item in (value.get("top_products") or [])[:3])
        payload = {"hits": int(value.get("hits") or 0)}
        for detail_key in ("method", "fields", "terms", "query", "rank_terms"):
            detail_value = value.get(detail_key)
            if detail_value not in (None, "", [], {}):
                payload[detail_key] = detail_value[:12] if isinstance(detail_value, list) else detail_value
        if value.get("filters"):
            payload["filters"] = value.get("filters")
        if products and products not in seen_products:
            payload["top_products"] = list(products)
            seen_products.add(products)
        compact[str(name)] = payload
    return compact


def _limit_metadata_list(value: Any, limit: int) -> list[Any]:
    return value[:limit] if isinstance(value, list) else []


async def _image_recall_diagnostics_metadata(*, embedding_image_refs: list[str]) -> dict[str, Any]:
    if not embedding_image_refs:
        return {}
    settings = get_settings()
    try:
        diagnostics = await asyncio.wait_for(
            product_image_embedding_diagnostics(),
            timeout=float(getattr(settings, "agent_catalog_precheck_timeout_seconds", 0.8)),
        )
    except Exception as exc:  # noqa: BLE001 - diagnostics should never block recall.
        return {
            "product_image_embedding_diagnostics": {"error": f"{exc.__class__.__name__}: {str(exc)[:160]}"},
        }

    embedding_count = int(diagnostics.get("embedding_count") or 0)
    product_dimension = diagnostics.get("embedding_dimensions")
    expected_dimension = int(getattr(settings, "embedding_dimensions", 0) or 0)
    error = None
    if not diagnostics.get("table_exists"):
        error = "product_images_table_missing"
    elif embedding_count <= 0:
        error = "product_image_embedding_missing"
    elif product_dimension is not None and expected_dimension and int(product_dimension) != expected_dimension:
        error = "product_image_embedding_dimension_mismatch"
    return {
        "product_image_embedding_diagnostics": diagnostics,
        "product_image_embedding_coverage": diagnostics.get("coverage"),
        "product_image_embedding_dimension": product_dimension,
        **({"image_vector_recall_error": error} if error else {}),
    }


async def _search_with_degradation(
    *,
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
    visual_soft_attributes: dict[str, Any] | None,
    boost_terms: list[str] | None,
    ranking_hints: list[str] | None,
    question_type: str | None,
    retrieval_focus: list[str] | None,
    core_product_type: str | None,
    core_product_aliases: list[str] | None,
    must_match_product_type: bool,
    taxonomy_path: list[str] | None,
    blocked_product_types: list[str] | None,
    allowed_product_type_aliases: list[str] | None,
    hard_constraints: list[str] | None,
    soft_constraints: list[str] | None,
    negative_constraints: list[str] | None,
    inferred_constraints: list[str] | None,
    relaxable_constraints: list[str] | None,
    non_relaxable_constraints: list[str] | None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    search_started = time.perf_counter()
    agent_expansion_terms = _unique_terms(query_expansion_terms or [])
    agent_recall_terms = _unique_terms(recall_terms or [])
    hard_constraint_terms = _unique_terms(hard_constraints or [])
    soft_constraint_terms = _unique_terms(soft_constraints or [])
    negative_constraint_terms = _unique_terms(
        [*(negative_constraints or []), *[f"exclude:{term}" for term in (excluded_terms or [])]]
    )
    inferred_constraint_terms = _unique_terms(inferred_constraints or [])
    relaxable_constraint_terms = _unique_terms(relaxable_constraints or [])
    non_relaxable_constraint_terms = _unique_terms(non_relaxable_constraints or [])
    product_type_spec = _product_type_spec(
        core_product_type=core_product_type,
        core_product_aliases=core_product_aliases,
        must_match_product_type=must_match_product_type,
        taxonomy_path=taxonomy_path,
        blocked_product_types=blocked_product_types,
        allowed_product_type_aliases=allowed_product_type_aliases,
        query=query,
        category=category,
        subcategory=subcategory,
        recall_terms=recall_terms,
    )
    input_image_refs = _unique_terms(image_refs or [])[:3]
    embedding_image_refs = _valid_embedding_image_refs(input_image_refs)
    combined_visual_attributes = {
        **(visual_attributes or {}),
        **(visual_soft_attributes or {}),
    }
    visual_recall_terms = _visual_recall_terms(visual_terms=visual_terms, visual_attributes=combined_visual_attributes)
    effective_image_intent = _normalize_image_intent(image_intent, query=query)
    same_product_search = effective_image_intent == "same_product"
    embedding_status: dict[str, Any] = {
        "image_embedding_used": False,
        "image_embedding_fallback": bool(input_image_refs and not embedding_image_refs),
        "image_embedding_error": "unsupported_image_ref" if input_image_refs and not embedding_image_refs else None,
        "image_embedding_strategy": "none",
    }
    all_boost_terms = _unique_terms([*(boost_terms or []), *(ranking_hints or [])])
    effective_question_type = _question_type(
        question_type,
        query=query,
        terms=[*(query_expansion_terms or []), *all_boost_terms],
    )
    effective_retrieval_focus = _retrieval_focus(effective_question_type, retrieval_focus)
    chunk_weight_profile = _chunk_weight_profile(effective_question_type)
    stages = _build_degradation_stages(
        query=query,
        category=category,
        subcategory=subcategory,
        min_price=min_price,
        max_price=max_price,
        excluded_terms=excluded_terms,
        query_expansion_terms=agent_expansion_terms,
        recall_terms=agent_recall_terms,
        all_boost_terms=all_boost_terms,
    )
    if same_product_search:
        # Same-product search should avoid category-only catalog fallback when no
        # visual taxonomy is known, but image vector recall must still run.
        stages = [stage for stage in stages if stage.get("category") or not stage.get("catalog_only")]
    product_validation_spec = _product_validation_spec(product_type_spec)

    attempts: list[dict[str, Any]] = []
    last_rows: list[dict[str, Any]] = []
    best_rows: list[dict[str, Any]] = []
    best_metadata: dict[str, Any] | None = None
    best_valid_hits = 0
    required_count = _required_valid_hits(top_k)
    embedding_cache: dict[str, list[float]] = {}
    last_metadata: dict[str, Any] = {
        "final_stage": "none",
        "fallback_used": False,
        "rag_hits": 0,
        "chunk_rag_hits": 0,
        "text_rag_hits": 0,
        "visual_text_rag_hits": 0,
        "image_rag_hits": 0,
        "merged_vector_hits": 0,
        "catalog_hits": 0,
        "final_hits": 0,
        "input_query": str(query or "").strip(),
        "input_category": category,
        "input_subcategory": subcategory,
        "input_modalities": _input_modalities(input_image_refs),
        "image_ref_count": len(input_image_refs),
        "effective_image_ref_count": len(embedding_image_refs),
        "image_vector_recall_enabled": bool(embedding_image_refs),
        "image_vector_recall_used": False,
        "image_vector_recall_error": None,
        "image_embedding_dimension": None,
        "product_image_embedding_coverage": None,
        "product_image_embedding_dimension": None,
        "image_recall_raw_hits": 0,
        "image_recall_valid_hits": 0,
        "visual_text_recall_raw_hits": 0,
        "visual_text_recall_valid_hits": 0,
        "image_embedding_used": False,
        "image_embedding_fallback": embedding_status["image_embedding_fallback"],
        "image_embedding_error": embedding_status["image_embedding_error"],
        "image_embedding_strategy": embedding_status["image_embedding_strategy"],
        "executed_query": "",
        "embedding_query": "",
        "visual_embedding_query": "",
        "user_query": str(query or "").strip(),
        "rewrite_query": str(query or "").strip(),
        "query_expansion_terms": agent_expansion_terms,
        "recall_terms_input": agent_recall_terms,
        "visual_terms": visual_recall_terms,
        "visual_attributes": visual_attributes or {},
        "visual_soft_attributes": visual_soft_attributes or {},
        "hard_attributes": attributes or {},
        "provider_image_ref_strategy": _provider_image_ref_strategy(input_image_refs, embedding_image_refs),
        "image_intent": effective_image_intent,
        "boost_terms": all_boost_terms,
        "hard_constraints": hard_constraint_terms,
        "soft_constraints": soft_constraint_terms,
        "negative_constraints": negative_constraint_terms,
        "inferred_constraints": inferred_constraint_terms,
        "relaxable_constraints": relaxable_constraint_terms,
        "non_relaxable_constraints": non_relaxable_constraint_terms,
        "core_product_type": product_type_spec.get("core_product_type"),
        "core_product_aliases": product_type_spec.get("core_product_aliases") or [],
        "must_match_product_type": bool(product_type_spec.get("must_match_product_type")),
        "taxonomy_path": product_type_spec.get("taxonomy_path") or [],
        "blocked_product_types": product_type_spec.get("blocked_product_types") or [],
        "allowed_product_type_aliases": product_type_spec.get("allowed_product_type_aliases") or [],
        "price_relaxation_allowed": False,
        "question_type": effective_question_type,
        "retrieval_focus": effective_retrieval_focus,
        "chunk_weight_profile": chunk_weight_profile,
        "chunk_type_counts": {},
        "metadata_filters": _metadata_filters(
            question_type=effective_question_type,
            retrieval_focus=effective_retrieval_focus,
        ),
        "structured_sku_filters": _structured_sku_filters(
            attributes=attributes, min_price=min_price, max_price=max_price
        ),
        "hybrid_score_breakdown": [],
        "fusion_score_breakdown": [],
        "effective_search_terms": _effective_search_terms(
            query=query,
            category=category,
            subcategory=subcategory,
            recall_terms=agent_recall_terms,
            query_expansion_terms=agent_expansion_terms,
            boost_terms=all_boost_terms,
        ),
        "recall_terms": _effective_search_terms(
            query=query,
            category=category,
            subcategory=subcategory,
            recall_terms=agent_recall_terms,
            query_expansion_terms=agent_expansion_terms,
            boost_terms=all_boost_terms,
        ),
        "sql_filters": _sql_filters(
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=excluded_terms or [],
        ),
        "fallback_stage": "none",
        "candidate_count": 0,
        "final_product_count": 0,
        "valid_hits": 0,
        "invalid_hits": 0,
        "valid_products": [],
        "filtered_products": [],
        "invalid_reasons": {},
        "relaxed_constraints": [],
        "relaxed_fields": [],
        "dropped_soft_terms": [],
        "stage_attempts": attempts,
        "global_pre_filter_summary": {},
        "stage_pre_filter_summary": {},
        "rag_timing_summary": {},
        "zero_reason": None,
        "zero_scope": None,
        "stop_search": False,
        "index_gap": False,
        "execution_policy": {
            "required_count": required_count,
            "executed_tiers": [],
            "skipped_tiers": [],
            "early_stop_reason": None,
        },
        "channel_timings": {},
    }

    global_pre_filter_context = await _build_global_pre_filter_context(
        top_k=top_k,
        category=category,
        min_price=min_price,
        max_price=max_price,
        brand=brand,
        attributes=attributes,
        excluded_terms=excluded_terms or [],
        negative_constraints=negative_constraint_terms,
        product_validation_spec=product_validation_spec,
    )
    global_pre_filter_summary = global_pre_filter_context.get("summary") or {}
    last_metadata.update(
        {
            "global_pre_filter_summary": global_pre_filter_summary,
            "zero_reason": global_pre_filter_summary.get("zero_reason"),
            "zero_scope": global_pre_filter_summary.get("zero_scope"),
            "stop_search": bool(global_pre_filter_summary.get("stop_search")),
        }
    )
    if embedding_image_refs:
        last_metadata.update(await _image_recall_diagnostics_metadata(embedding_image_refs=embedding_image_refs))
    if global_pre_filter_summary.get("stop_search"):
        last_metadata.update(
            {
                "final_stage": "global_pre_filter",
                "fallback_stage": "global_pre_filter",
                "fallback_used": False,
                "execution_policy": {
                    "required_count": required_count,
                    "executed_tiers": [],
                    "skipped_tiers": ["all:global_pre_filter_stop"],
                    "early_stop_reason": global_pre_filter_summary.get("zero_reason") or "global_pre_filter_stop",
                },
                "rag_timing_summary": _rag_timing_summary(
                    global_pre_filter_summary=global_pre_filter_summary,
                    stage_attempts=attempts,
                    started_at=search_started,
                ),
            }
        )
        return [], last_metadata

    for stage in stages:
        stage_name = stage["name"]
        stage_excluded_terms = stage["excluded_terms"]
        stage_boost_terms = _remove_excluded_terms(stage["boost_terms"], stage_excluded_terms)
        dropped_terms = stage["dropped_soft_terms"]
        stage_query = _stage_query(stage["query"])
        expanded_terms = _effective_query_expansion_terms(
            query=stage_query,
            query_expansion_terms=stage["query_expansion_terms"],
        )
        expanded_terms = _remove_excluded_terms(expanded_terms, stage_excluded_terms)
        stage_category = stage["category"]
        stage_subcategory = stage.get("subcategory")
        stage_min_price = stage["min_price"]
        stage_max_price = stage["max_price"]
        stage_recall_terms = _unique_terms(stage.get("recall_terms") or [])
        stage_catalog_only = bool(stage.get("catalog_only"))
        embedding_expansion_terms = _embedding_expansion_terms(
            stage_name=stage_name,
            expanded_terms=expanded_terms,
            visual_recall_terms=visual_recall_terms,
            same_product_search=same_product_search,
        )
        embedding_boost_terms = _embedding_boost_terms(stage_name=stage_name, stage_boost_terms=stage_boost_terms)
        effective_search_terms = _effective_search_terms(
            query=stage_query,
            category=stage_category,
            subcategory=stage_subcategory,
            recall_terms=stage_recall_terms,
            query_expansion_terms=_unique_terms(
                [*expanded_terms, *(visual_recall_terms if same_product_search else [])]
            ),
            boost_terms=stage_boost_terms,
        )
        embedding_query = _embedding_query(
            stage_query,
            stage_category,
            stage_subcategory,
            stage_recall_terms,
            embedding_expansion_terms,
            embedding_boost_terms,
            image_intent=effective_image_intent,
            visual_terms=visual_recall_terms,
        )
        recall_terms = effective_search_terms
        sql_filters = _sql_filters(
            category=stage_category,
            subcategory=stage_subcategory,
            min_price=stage_min_price,
            max_price=stage_max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=stage_excluded_terms,
        )
        pre_filter_context = await _build_stage_pre_filter_context(
            stage_name=stage_name,
            top_k=top_k,
            category=stage_category,
            subcategory=stage_subcategory,
            min_price=stage_min_price,
            max_price=stage_max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=stage_excluded_terms,
            product_validation_spec=product_validation_spec,
        )
        recall_result = await _execute_stage_tiers(
            stage_name=stage_name,
            stage_catalog_only=stage_catalog_only,
            pre_filter_context=pre_filter_context,
            stage_query=stage_query,
            stage_category=stage_category,
            stage_subcategory=stage_subcategory,
            stage_min_price=stage_min_price,
            stage_max_price=stage_max_price,
            stage_excluded_terms=stage_excluded_terms,
            stage_recall_terms=stage_recall_terms,
            expanded_terms=expanded_terms,
            stage_boost_terms=stage_boost_terms,
            embedding_query=embedding_query,
            visual_embedding_query=_visual_embedding_query(stage_query, stage_category, visual_recall_terms),
            embedding_cache=embedding_cache,
            embedding_status=embedding_status,
            embedding_image_refs=embedding_image_refs,
            top_k=top_k,
            brand=brand,
            attributes=attributes,
            effective_question_type=effective_question_type,
            retrieval_focus=retrieval_focus or [],
            effective_retrieval_focus=effective_retrieval_focus,
            effective_search_terms=effective_search_terms,
            visual_recall_terms=visual_recall_terms,
            same_product_search=same_product_search,
            effective_image_intent=effective_image_intent,
            hard_constraint_terms=hard_constraint_terms,
            soft_constraint_terms=soft_constraint_terms,
            negative_constraint_terms=negative_constraint_terms,
            non_relaxable_constraint_terms=non_relaxable_constraint_terms,
            product_validation_spec=product_validation_spec,
        )
        chunk_rows = recall_result["chunk_rows"]
        visual_text_rows = recall_result["visual_text_rows"]
        image_rows = recall_result["image_rows"]
        image_recall_error = recall_result.get("image_recall_error")
        visual_embedding_query = recall_result["visual_embedding_query"]
        rag_rows = recall_result["rag_rows"]
        catalog_rows = recall_result["catalog_rows"]
        combined_rows = recall_result["combined_rows"]
        validation = recall_result["validation"]
        valid_rows = validation["valid_rows"]
        valid_hits = _unique_product_count(valid_rows)
        combined_hits = _unique_product_count(combined_rows)
        chunk_hits = _unique_product_count(chunk_rows)
        text_hits = chunk_hits
        visual_text_hits = _unique_product_count(visual_text_rows)
        image_hits = _unique_product_count(image_rows)
        rag_hits = _unique_product_count(rag_rows)
        effective_image_recall_error = image_recall_error or last_metadata.get("image_vector_recall_error")
        channel_timings = recall_result.get("channel_timings") or {}
        _annotate_channel_validation_counts(
            channel_timings,
            rag_rows,
            product_type_spec=product_validation_spec,
            min_price=stage_min_price,
            max_price=stage_max_price,
            negative_constraints=negative_constraint_terms,
            non_relaxable_constraints=non_relaxable_constraint_terms,
        )
        attempt = {
            "stage": stage_name,
            "query": stage_query,
            "category": stage_category,
            "subcategory": stage_subcategory,
            "embedding_query": embedding_query,
            "visual_embedding_query": visual_embedding_query,
            "effective_search_terms": effective_search_terms,
            "sql_filters": sql_filters,
            "rag_hits": rag_hits,
            "chunk_rag_hits": chunk_hits,
            "text_rag_hits": text_hits,
            "visual_text_rag_hits": visual_text_hits,
            "image_rag_hits": image_hits,
            "merged_vector_hits": rag_hits,
            "image_vector_recall_enabled": bool(embedding_image_refs),
            "image_vector_recall_used": bool(embedding_image_refs),
            "image_vector_recall_error": effective_image_recall_error,
            "image_embedding_dimension": embedding_status.get("image_embedding_dimension"),
            "product_image_embedding_coverage": last_metadata.get("product_image_embedding_coverage"),
            "product_image_embedding_dimension": last_metadata.get("product_image_embedding_dimension"),
            "image_recall_raw_hits": image_hits,
            "image_recall_valid_hits": _channel_valid_hits(channel_timings, "image"),
            "visual_text_recall_raw_hits": visual_text_hits,
            "visual_text_recall_valid_hits": _channel_valid_hits(channel_timings, "visual_text"),
            "parallel_recall_enabled": _parallel_recall_enabled(),
            "parallel_recall_timeout": bool(recall_result.get("parallel_recall_timeout")),
            "parallel_recall_errors": recall_result.get("parallel_recall_errors") or {},
            "channel_timings": channel_timings,
            "executed_tiers": recall_result.get("executed_tiers") or [],
            "skipped_tiers": recall_result.get("skipped_tiers") or [],
            "early_stop_reason": recall_result.get("early_stop_reason"),
            "tier_attempts": recall_result.get("tier_attempts") or [],
            "skip_reason": recall_result.get("skip_reason"),
            "zero_reason": recall_result.get("zero_reason") or recall_result.get("skip_reason"),
            "zero_scope": recall_result.get("zero_scope"),
            "stage_pre_filter_summary": recall_result.get("stage_pre_filter_summary")
            or recall_result.get("pre_filter_summary")
            or {},
            "pre_filter_summary": recall_result.get("pre_filter_summary") or {},
            "stage_timing_summary": recall_result.get("stage_timing_summary") or {},
            "tier_parallelism_summary": recall_result.get("tier_parallelism_summary") or {},
            "catalog_hits": 0,
            "candidate_count": rag_hits,
            "fallback_used": False,
            "dropped_soft_terms": dropped_terms,
            "relaxed_constraints": stage["relaxed_constraints"],
            "relaxed_fields": stage["relaxed_constraints"],
            "query_expansion_terms": expanded_terms,
            "visual_terms": visual_recall_terms,
            "visual_attributes": visual_attributes or {},
            "visual_soft_attributes": visual_soft_attributes or {},
            "image_intent": effective_image_intent,
            "recall_terms": recall_terms,
            "image_ref_count": len(input_image_refs),
            "effective_image_ref_count": len(embedding_image_refs),
            "question_type": effective_question_type,
            "retrieval_focus": effective_retrieval_focus,
            "chunk_weight_profile": chunk_weight_profile,
            "chunk_type_counts": _chunk_type_counts(rag_rows),
            "metadata_filters": _metadata_filters(
                question_type=effective_question_type,
                retrieval_focus=effective_retrieval_focus,
            ),
            "structured_sku_filters": _structured_sku_filters(
                attributes=attributes,
                min_price=stage_min_price,
                max_price=stage_max_price,
            ),
            "hybrid_score_breakdown": _hybrid_score_breakdown(rag_rows),
            "fusion_score_breakdown": _fusion_score_breakdown(rag_rows),
        }
        catalog_hits = _unique_product_count(catalog_rows)
        recall_channels = _recall_channel_summary(
            chunk_rows=chunk_rows,
            visual_text_rows=visual_text_rows,
            image_rows=image_rows,
            catalog_rows=catalog_rows,
            sql_filters=sql_filters,
            query=stage_query,
            category=stage_category,
            subcategory=stage_subcategory,
            embedding_query=embedding_query,
            visual_embedding_query=visual_embedding_query,
            recall_terms=stage_recall_terms,
            query_expansion_terms=expanded_terms,
            boost_terms=stage_boost_terms,
            effective_search_terms=effective_search_terms,
            visual_terms=visual_recall_terms,
            image_refs=embedding_image_refs,
            hard_constraints=hard_constraint_terms,
            soft_constraints=soft_constraint_terms,
            negative_constraints=negative_constraint_terms,
            attributes=attributes or {},
            retrieval_focus=effective_retrieval_focus,
            catalog_only=stage_catalog_only,
        )
        attempt.update(
            {
                "catalog_hits": catalog_hits,
                "candidate_count": combined_hits,
                "final_hits": combined_hits,
                "valid_hits": valid_hits,
                "invalid_hits": validation["invalid_hits"],
                "invalid_reasons": validation["invalid_reasons"],
                "valid_products": validation["valid_products"],
                "filtered_products": validation["filtered_products"],
                "fallback_used": valid_hits > 0 and stage_name != "strict",
                "index_gap": any(bool(row.get("index_gap")) for row in catalog_rows),
                "catalog_query_mode": "same_category_catalog" if stage_catalog_only else "multi_channel_catalog",
                "catalog_filters": sql_filters,
                "catalog_rank_terms": effective_search_terms,
                "recall_channels": recall_channels,
                "channel_timings": channel_timings,
                "executed_tiers": recall_result.get("executed_tiers") or [],
                "skipped_tiers": recall_result.get("skipped_tiers") or [],
                "early_stop_reason": recall_result.get("early_stop_reason"),
                "tier_attempts": recall_result.get("tier_attempts") or [],
                "skip_reason": recall_result.get("skip_reason"),
                "zero_reason": recall_result.get("zero_reason") or recall_result.get("skip_reason"),
                "zero_scope": recall_result.get("zero_scope"),
                "stage_pre_filter_summary": recall_result.get("stage_pre_filter_summary")
                or recall_result.get("pre_filter_summary")
                or {},
                "pre_filter_summary": recall_result.get("pre_filter_summary") or {},
                "stage_timing_summary": recall_result.get("stage_timing_summary") or {},
                "tier_parallelism_summary": recall_result.get("tier_parallelism_summary") or {},
                "product_validation": validation["summary"],
                "fusion_summary": _fusion_summary(combined_rows, valid_rows),
                "price_relaxation_allowed": bool(stage.get("price_relaxation_allowed")),
                "chunk_type_counts": _chunk_type_counts(combined_rows),
                "hybrid_score_breakdown": _hybrid_score_breakdown(combined_rows),
                "fusion_score_breakdown": _fusion_score_breakdown(combined_rows),
            }
        )
        attempts.append(attempt)
        last_rows = valid_rows

        current_metadata = {
            **last_metadata,
            "final_stage": stage_name,
            "fallback_stage": stage_name,
            "fallback_used": stage_name != "strict",
            "rag_hits": rag_hits,
            "chunk_rag_hits": chunk_hits,
            "text_rag_hits": text_hits,
            "visual_text_rag_hits": visual_text_hits,
            "image_rag_hits": image_hits,
            "merged_vector_hits": rag_hits,
            "image_vector_recall_enabled": bool(embedding_image_refs),
            "image_vector_recall_used": bool(embedding_image_refs),
            "image_vector_recall_error": effective_image_recall_error,
            "image_embedding_dimension": embedding_status.get("image_embedding_dimension"),
            "product_image_embedding_coverage": last_metadata.get("product_image_embedding_coverage"),
            "product_image_embedding_dimension": last_metadata.get("product_image_embedding_dimension"),
            "image_recall_raw_hits": image_hits,
            "image_recall_valid_hits": attempt["image_recall_valid_hits"],
            "visual_text_recall_raw_hits": visual_text_hits,
            "visual_text_recall_valid_hits": attempt["visual_text_recall_valid_hits"],
            "parallel_recall_enabled": _parallel_recall_enabled(),
            "parallel_recall_timeout": bool(recall_result.get("parallel_recall_timeout")),
            "parallel_recall_errors": recall_result.get("parallel_recall_errors") or {},
            "channel_timings": channel_timings,
            "execution_policy": {
                "required_count": required_count,
                "executed_tiers": recall_result.get("executed_tiers") or [],
                "skipped_tiers": recall_result.get("skipped_tiers") or [],
                "early_stop_reason": recall_result.get("early_stop_reason"),
            },
            "stage_pre_filter_summary": recall_result.get("stage_pre_filter_summary")
            or recall_result.get("pre_filter_summary")
            or {},
            "pre_filter_summary": recall_result.get("pre_filter_summary") or {},
            "stage_timing_summary": recall_result.get("stage_timing_summary") or {},
            "tier_parallelism_summary": recall_result.get("tier_parallelism_summary") or {},
            "skip_reason": recall_result.get("skip_reason"),
            "zero_reason": recall_result.get("zero_reason") or recall_result.get("skip_reason"),
            "zero_scope": recall_result.get("zero_scope"),
            "catalog_hits": catalog_hits,
            "final_hits": combined_hits,
            "valid_hits": valid_hits,
            "invalid_hits": validation["invalid_hits"],
            "invalid_reasons": validation["invalid_reasons"],
            "valid_products": validation["valid_products"],
            "filtered_products": validation["filtered_products"],
            "candidate_count": combined_hits,
            "dropped_soft_terms": dropped_terms,
            "relaxed_constraints": stage["relaxed_constraints"],
            "relaxed_fields": stage["relaxed_constraints"],
            "query_expansion_terms": expanded_terms,
            "recall_terms": recall_terms,
            "effective_search_terms": effective_search_terms,
            "sql_filters": sql_filters,
            "executed_query": stage_query,
            "embedding_query": embedding_query,
            "visual_embedding_query": visual_embedding_query,
            "executed_category": stage_category,
            "executed_subcategory": stage_subcategory,
            "image_embedding_used": embedding_status["image_embedding_used"],
            "image_embedding_fallback": embedding_status["image_embedding_fallback"],
            "image_embedding_error": embedding_status["image_embedding_error"],
            "image_embedding_strategy": embedding_status["image_embedding_strategy"],
            "visual_terms": visual_recall_terms,
            "visual_attributes": visual_attributes or {},
            "visual_soft_attributes": visual_soft_attributes or {},
            "image_intent": effective_image_intent,
            "question_type": effective_question_type,
            "retrieval_focus": effective_retrieval_focus,
            "chunk_weight_profile": chunk_weight_profile,
            "recall_channels": recall_channels,
            "catalog_query_mode": attempt["catalog_query_mode"],
            "catalog_filters": sql_filters,
            "catalog_rank_terms": effective_search_terms,
            "product_validation": validation["summary"],
            "fusion_summary": _fusion_summary(combined_rows, valid_rows),
            "price_relaxation_allowed": bool(stage.get("price_relaxation_allowed")),
            "hard_constraints": hard_constraint_terms,
            "soft_constraints": soft_constraint_terms,
            "negative_constraints": negative_constraint_terms,
            "inferred_constraints": inferred_constraint_terms,
            "relaxable_constraints": relaxable_constraint_terms,
            "non_relaxable_constraints": non_relaxable_constraint_terms,
            "core_product_type": product_validation_spec.get("core_product_type"),
            "core_product_aliases": product_validation_spec.get("core_product_aliases") or [],
            "must_match_product_type": bool(product_validation_spec.get("must_match_product_type")),
            "taxonomy_path": product_validation_spec.get("taxonomy_path") or [],
            "blocked_product_types": product_validation_spec.get("blocked_product_types") or [],
            "allowed_product_type_aliases": product_validation_spec.get("allowed_product_type_aliases") or [],
            "chunk_type_counts": _chunk_type_counts(combined_rows),
            "metadata_filters": _metadata_filters(
                question_type=effective_question_type,
                retrieval_focus=effective_retrieval_focus,
            ),
            "structured_sku_filters": _structured_sku_filters(
                attributes=attributes,
                min_price=stage_min_price,
                max_price=stage_max_price,
            ),
            "hybrid_score_breakdown": _hybrid_score_breakdown(combined_rows),
            "fusion_score_breakdown": _fusion_score_breakdown(combined_rows),
        }
        current_metadata["rag_timing_summary"] = _rag_timing_summary(
            global_pre_filter_summary=global_pre_filter_summary,
            stage_attempts=attempts,
            started_at=search_started,
        )

        if valid_hits > 0:
            return valid_rows, current_metadata
        if valid_hits > best_valid_hits:
            best_rows = valid_rows
            best_metadata = current_metadata
            best_valid_hits = valid_hits
        if valid_hits >= required_count:
            return valid_rows, current_metadata

        last_metadata = {
            **last_metadata,
            "final_stage": stage_name,
            "fallback_stage": stage_name,
            "fallback_used": combined_hits > 0 or stage_name != "strict",
            "rag_hits": rag_hits,
            "chunk_rag_hits": chunk_hits,
            "text_rag_hits": text_hits,
            "visual_text_rag_hits": visual_text_hits,
            "image_rag_hits": image_hits,
            "merged_vector_hits": rag_hits,
            "image_vector_recall_enabled": bool(embedding_image_refs),
            "image_vector_recall_used": bool(embedding_image_refs),
            "image_vector_recall_error": effective_image_recall_error,
            "image_embedding_dimension": embedding_status.get("image_embedding_dimension"),
            "product_image_embedding_coverage": last_metadata.get("product_image_embedding_coverage"),
            "product_image_embedding_dimension": last_metadata.get("product_image_embedding_dimension"),
            "image_recall_raw_hits": image_hits,
            "image_recall_valid_hits": attempt["image_recall_valid_hits"],
            "visual_text_recall_raw_hits": visual_text_hits,
            "visual_text_recall_valid_hits": attempt["visual_text_recall_valid_hits"],
            "parallel_recall_enabled": _parallel_recall_enabled(),
            "parallel_recall_timeout": bool(recall_result.get("parallel_recall_timeout")),
            "parallel_recall_errors": recall_result.get("parallel_recall_errors") or {},
            "channel_timings": channel_timings,
            "execution_policy": {
                "required_count": required_count,
                "executed_tiers": recall_result.get("executed_tiers") or [],
                "skipped_tiers": recall_result.get("skipped_tiers") or [],
                "early_stop_reason": recall_result.get("early_stop_reason"),
            },
            "stage_pre_filter_summary": recall_result.get("stage_pre_filter_summary")
            or recall_result.get("pre_filter_summary")
            or {},
            "pre_filter_summary": recall_result.get("pre_filter_summary") or {},
            "stage_timing_summary": recall_result.get("stage_timing_summary") or {},
            "tier_parallelism_summary": recall_result.get("tier_parallelism_summary") or {},
            "skip_reason": recall_result.get("skip_reason"),
            "zero_reason": recall_result.get("zero_reason") or recall_result.get("skip_reason"),
            "zero_scope": recall_result.get("zero_scope"),
            "catalog_hits": catalog_hits,
            "final_hits": combined_hits,
            "valid_hits": valid_hits,
            "invalid_hits": validation["invalid_hits"],
            "invalid_reasons": validation["invalid_reasons"],
            "valid_products": validation["valid_products"],
            "filtered_products": validation["filtered_products"],
            "candidate_count": combined_hits,
            "dropped_soft_terms": dropped_terms,
            "index_gap": any(bool(row.get("index_gap")) for row in catalog_rows),
            "relaxed_constraints": stage["relaxed_constraints"],
            "relaxed_fields": stage["relaxed_constraints"],
            "query_expansion_terms": expanded_terms,
            "visual_terms": visual_recall_terms,
            "visual_attributes": visual_attributes or {},
            "visual_soft_attributes": visual_soft_attributes or {},
            "image_intent": effective_image_intent,
            "recall_terms": recall_terms,
            "effective_search_terms": effective_search_terms,
            "sql_filters": sql_filters,
            "executed_query": stage_query,
            "embedding_query": embedding_query,
            "visual_embedding_query": visual_embedding_query,
            "executed_category": stage_category,
            "executed_subcategory": stage_subcategory,
            "image_embedding_used": embedding_status["image_embedding_used"],
            "image_embedding_fallback": embedding_status["image_embedding_fallback"],
            "image_embedding_error": embedding_status["image_embedding_error"],
            "image_embedding_strategy": embedding_status["image_embedding_strategy"],
            "recall_channels": recall_channels,
            "catalog_query_mode": attempt["catalog_query_mode"],
            "catalog_filters": sql_filters,
            "catalog_rank_terms": effective_search_terms,
            "product_validation": validation["summary"],
            "fusion_summary": _fusion_summary(combined_rows, valid_rows),
            "price_relaxation_allowed": bool(stage.get("price_relaxation_allowed")),
            "hard_constraints": hard_constraint_terms,
            "soft_constraints": soft_constraint_terms,
            "negative_constraints": negative_constraint_terms,
            "inferred_constraints": inferred_constraint_terms,
            "relaxable_constraints": relaxable_constraint_terms,
            "non_relaxable_constraints": non_relaxable_constraint_terms,
            "core_product_type": product_validation_spec.get("core_product_type"),
            "core_product_aliases": product_validation_spec.get("core_product_aliases") or [],
            "must_match_product_type": bool(product_validation_spec.get("must_match_product_type")),
            "taxonomy_path": product_validation_spec.get("taxonomy_path") or [],
            "blocked_product_types": product_validation_spec.get("blocked_product_types") or [],
            "allowed_product_type_aliases": product_validation_spec.get("allowed_product_type_aliases") or [],
            "question_type": effective_question_type,
            "retrieval_focus": effective_retrieval_focus,
            "chunk_weight_profile": chunk_weight_profile,
            "chunk_type_counts": _chunk_type_counts(combined_rows),
            "metadata_filters": _metadata_filters(
                question_type=effective_question_type,
                retrieval_focus=effective_retrieval_focus,
            ),
            "structured_sku_filters": _structured_sku_filters(
                attributes=attributes,
                min_price=stage_min_price,
                max_price=stage_max_price,
            ),
            "hybrid_score_breakdown": _hybrid_score_breakdown(combined_rows),
            "fusion_score_breakdown": _fusion_score_breakdown(combined_rows),
        }
        last_metadata["rag_timing_summary"] = _rag_timing_summary(
            global_pre_filter_summary=global_pre_filter_summary,
            stage_attempts=attempts,
            started_at=search_started,
        )

    if best_metadata is not None:
        best_metadata["rag_timing_summary"] = _rag_timing_summary(
            global_pre_filter_summary=global_pre_filter_summary,
            stage_attempts=attempts,
            started_at=search_started,
        )
        return best_rows, best_metadata
    last_metadata["rag_timing_summary"] = _rag_timing_summary(
        global_pre_filter_summary=global_pre_filter_summary,
        stage_attempts=attempts,
        started_at=search_started,
    )
    return last_rows, last_metadata


async def _execute_stage_tiers(
    *,
    stage_name: str,
    stage_catalog_only: bool,
    pre_filter_context: dict[str, Any],
    stage_query: str,
    stage_category: str | None,
    stage_subcategory: str | None,
    stage_min_price: Decimal | None,
    stage_max_price: Decimal | None,
    stage_excluded_terms: list[str],
    stage_recall_terms: list[str],
    expanded_terms: list[str],
    stage_boost_terms: list[str],
    embedding_query: str,
    visual_embedding_query: str,
    embedding_cache: dict[str, list[float]],
    embedding_status: dict[str, Any],
    embedding_image_refs: list[str],
    top_k: int,
    brand: str | None,
    attributes: dict[str, Any] | None,
    effective_question_type: str,
    retrieval_focus: list[str],
    effective_retrieval_focus: list[str],
    effective_search_terms: list[str],
    visual_recall_terms: list[str],
    same_product_search: bool,
    effective_image_intent: str | None,
    hard_constraint_terms: list[str],
    soft_constraint_terms: list[str],
    negative_constraint_terms: list[str],
    non_relaxable_constraint_terms: list[str],
    product_validation_spec: dict[str, Any],
) -> dict[str, Any]:
    stage_started = time.perf_counter()
    required_count = _required_valid_hits(top_k)
    channel_top_k = _channel_top_k(top_k, required_count)
    chunk_rows: list[dict[str, Any]] = []
    visual_text_rows: list[dict[str, Any]] = []
    image_rows: list[dict[str, Any]] = []
    catalog_rows: list[dict[str, Any]] = []
    tier_attempts: list[dict[str, Any]] = []
    executed_tiers: list[str] = []
    skipped_tiers: list[str] = []
    channel_timings: dict[str, Any] = {}
    parallel_errors: dict[str, Any] = {}
    parallel_timeout = False
    image_recall_error = None
    early_stop_reason = None
    validation = _validate_product_rows(
        [],
        product_type_spec=product_validation_spec,
        min_price=stage_min_price,
        max_price=stage_max_price,
        negative_constraints=negative_constraint_terms,
        non_relaxable_constraints=non_relaxable_constraint_terms,
    )
    rag_rows: list[dict[str, Any]] = []
    combined_rows: list[dict[str, Any]] = []
    enhanced_needed = bool(visual_recall_terms or embedding_image_refs)
    pre_filter_summary = pre_filter_context.get("summary") or {}
    pre_filter_product_ids = pre_filter_context.get("product_ids")
    skip_reason = pre_filter_context.get("skip_reason")
    zero_reason = pre_filter_context.get("zero_reason") or skip_reason
    zero_scope = pre_filter_context.get("zero_scope")
    fusion_elapsed_ms = 0.0

    if skip_reason:
        return {
            "chunk_rows": [],
            "visual_text_rows": [],
            "image_rows": [],
            "catalog_rows": [],
            "rag_rows": [],
            "combined_rows": [],
            "validation": validation,
            "visual_embedding_query": "",
            "image_recall_error": None,
            "parallel_recall_timeout": False,
            "parallel_recall_errors": {},
            "channel_timings": {},
            "executed_tiers": [],
            "skipped_tiers": [f"fast:{skip_reason}", f"semantic:{skip_reason}", f"enhanced:{skip_reason}"],
            "early_stop_reason": None,
            "tier_attempts": [],
            "skip_reason": skip_reason,
            "zero_reason": zero_reason,
            "zero_scope": zero_scope,
            "stage_pre_filter_summary": pre_filter_summary,
            "pre_filter_summary": pre_filter_summary,
            "stage_timing_summary": _stage_timing_summary(
                pre_filter_summary=pre_filter_summary,
                tier_attempts=[],
                started_at=stage_started,
                fusion_elapsed_ms=0.0,
            ),
            "tier_parallelism_summary": {
                "skipped": {
                    "skip_reason": skip_reason,
                    "tier_elapsed_ms": 0,
                    "sum_channel_elapsed_ms": 0,
                    "max_channel_elapsed_ms": 0,
                    "parallelism_ratio": 0,
                    "timeout_channels": [],
                }
            },
        }

    for tier in RECALL_TIER_ORDER:
        if stage_catalog_only and tier != "fast":
            skipped_tiers.append(f"{tier}:catalog_only_stage")
            continue
        if tier == "enhanced" and not enhanced_needed:
            skipped_tiers.append("enhanced:no_visual_input")
            continue
        tier_started = time.perf_counter()
        tier_chunk_rows: list[dict[str, Any]] = []
        tier_visual_rows: list[dict[str, Any]] = []
        tier_image_rows: list[dict[str, Any]] = []
        tier_catalog_rows: list[dict[str, Any]] = []
        executed_tiers.append(tier)

        if tier == "fast":
            catalog_result = await _recall_catalog_channels(
                query=stage_query,
                top_k=channel_top_k,
                product_ids=pre_filter_product_ids,
                category=stage_category,
                subcategory=stage_subcategory,
                min_price=stage_min_price,
                max_price=stage_max_price,
                brand=brand,
                attributes=attributes,
                excluded_terms=stage_excluded_terms,
                recall_terms=stage_recall_terms,
                query_expansion_terms=expanded_terms,
                boost_terms=stage_boost_terms,
                hard_constraints=hard_constraint_terms,
                soft_constraints=soft_constraint_terms,
                negative_constraints=negative_constraint_terms,
                retrieval_focus=effective_retrieval_focus,
                question_type=effective_question_type,
                catalog_only=stage_catalog_only,
                effective_search_terms=effective_search_terms,
                tier=tier,
            )
            tier_catalog_rows = catalog_result["rows"]
            channel_timings.update(catalog_result.get("channel_timings") or {})
            parallel_errors.update(catalog_result.get("channel_errors") or {})
        elif tier == "semantic":
            tasks: list[Any] = [
                _recall_stage_rows(
                    embedding_query=embedding_query,
                    visual_embedding_query="",
                    embedding_cache=embedding_cache,
                    embedding_status=embedding_status,
                    image_refs=[],
                    top_k=channel_top_k,
                    product_ids=pre_filter_product_ids,
                    category=stage_category,
                    subcategory=stage_subcategory,
                    min_price=stage_min_price,
                    max_price=stage_max_price,
                    brand=brand,
                    attributes=attributes,
                    excluded_terms=stage_excluded_terms,
                    question_type=effective_question_type,
                    retrieval_focus=retrieval_focus,
                    effective_retrieval_focus=effective_retrieval_focus,
                    effective_search_terms=effective_search_terms,
                    visual_recall_terms=[],
                    include_text=True,
                    include_visual_text=False,
                    include_image=False,
                    timeout_seconds=RECALL_TIER_TIMEOUT_SECONDS["semantic"],
                    tier=tier,
                )
            ]
            if expanded_terms:
                tasks.append(
                    _recall_catalog_channels(
                        query=stage_query,
                        top_k=channel_top_k,
                        product_ids=pre_filter_product_ids,
                        category=stage_category,
                        subcategory=stage_subcategory,
                        min_price=stage_min_price,
                        max_price=stage_max_price,
                        brand=brand,
                        attributes=attributes,
                        excluded_terms=stage_excluded_terms,
                        recall_terms=stage_recall_terms,
                        query_expansion_terms=expanded_terms,
                        boost_terms=stage_boost_terms,
                        hard_constraints=hard_constraint_terms,
                        soft_constraints=soft_constraint_terms,
                        negative_constraints=negative_constraint_terms,
                        retrieval_focus=effective_retrieval_focus,
                        question_type=effective_question_type,
                        catalog_only=False,
                        effective_search_terms=effective_search_terms,
                        tier=tier,
                    )
                )
            semantic_results = await asyncio.gather(*tasks)
            dense_result = semantic_results[0]
            tier_chunk_rows = dense_result.get("chunk_rows") or []
            channel_timings.update(dense_result.get("channel_timings") or {})
            parallel_errors.update(dense_result.get("parallel_recall_errors") or {})
            parallel_timeout = parallel_timeout or bool(dense_result.get("parallel_recall_timeout"))
            if len(semantic_results) > 1:
                expansion_result = semantic_results[1]
                tier_catalog_rows = expansion_result.get("rows") or []
                channel_timings.update(expansion_result.get("channel_timings") or {})
                parallel_errors.update(expansion_result.get("channel_errors") or {})
        elif tier == "enhanced":
            enhanced_result = await _recall_stage_rows(
                embedding_query=embedding_query,
                visual_embedding_query=visual_embedding_query,
                embedding_cache=embedding_cache,
                embedding_status=embedding_status,
                image_refs=embedding_image_refs,
                top_k=channel_top_k,
                product_ids=pre_filter_product_ids,
                category=stage_category,
                subcategory=stage_subcategory,
                min_price=stage_min_price,
                max_price=stage_max_price,
                brand=brand,
                attributes=attributes,
                excluded_terms=stage_excluded_terms,
                question_type=effective_question_type,
                retrieval_focus=retrieval_focus,
                effective_retrieval_focus=effective_retrieval_focus,
                effective_search_terms=effective_search_terms,
                visual_recall_terms=visual_recall_terms,
                include_text=False,
                include_visual_text=True,
                include_image=True,
                timeout_seconds=RECALL_TIER_TIMEOUT_SECONDS["enhanced"],
                tier=tier,
            )
            tier_visual_rows = enhanced_result.get("visual_text_rows") or []
            tier_image_rows = enhanced_result.get("image_rows") or []
            image_recall_error = enhanced_result.get("image_recall_error")
            channel_timings.update(enhanced_result.get("channel_timings") or {})
            parallel_errors.update(enhanced_result.get("parallel_recall_errors") or {})
            parallel_timeout = parallel_timeout or bool(enhanced_result.get("parallel_recall_timeout"))

        tier_new_rows = [*tier_chunk_rows, *tier_visual_rows, *tier_image_rows, *tier_catalog_rows]
        chunk_rows = _sort_rows_by_score([*chunk_rows, *tier_chunk_rows])
        visual_text_rows = _sort_rows_by_score([*visual_text_rows, *tier_visual_rows])
        image_rows = _sort_rows_by_score([*image_rows, *tier_image_rows])
        tier_catalog_rows = _apply_hybrid_scores(
            tier_catalog_rows,
            question_type=effective_question_type,
            retrieval_focus=effective_retrieval_focus,
            effective_search_terms=effective_search_terms,
        )
        if same_product_search:
            tier_catalog_rows = _tag_same_product_catalog_rows(tier_catalog_rows, category=stage_category)
        catalog_rows = _sort_rows_by_score([*catalog_rows, *tier_catalog_rows])

        fusion_started = time.perf_counter()
        rag_rows = _merge_vector_recall_rows(
            chunk_rows=chunk_rows,
            image_rows=image_rows,
            visual_text_rows=visual_text_rows,
            top_k=top_k,
            image_intent=effective_image_intent,
        )
        if same_product_search:
            rag_rows = _filter_same_product_rows(rag_rows, category=stage_category)
        rag_rows = _sort_rows_by_score(rag_rows)
        combined_rows = _sort_rows_by_score([*rag_rows, *catalog_rows])
        validation = _validate_product_rows(
            combined_rows,
            product_type_spec=product_validation_spec,
            min_price=stage_min_price,
            max_price=stage_max_price,
            negative_constraints=negative_constraint_terms,
            non_relaxable_constraints=non_relaxable_constraint_terms,
        )
        fusion_elapsed_ms += round((time.perf_counter() - fusion_started) * 1000, 2)
        valid_hits = _unique_product_count(validation["valid_rows"])
        tier_attempts.append(
            {
                "tier": tier,
                "elapsed_ms": round((time.perf_counter() - tier_started) * 1000, 2),
                "final_hits": _unique_product_count(combined_rows),
                "valid_hits": valid_hits,
                "invalid_hits": validation["invalid_hits"],
                "channel_hits": {
                    "dense_primary_recall": _unique_product_count(tier_chunk_rows),
                    "visual_text_recall": _unique_product_count(tier_visual_rows),
                    "image_recall": _unique_product_count(tier_image_rows),
                    "catalog_recall": _unique_product_count(tier_catalog_rows),
                },
                "invalid_reasons": validation["invalid_reasons"],
            }
        )
        _annotate_channel_validation_counts(
            channel_timings,
            tier_new_rows,
            product_type_spec=product_validation_spec,
            min_price=stage_min_price,
            max_price=stage_max_price,
            negative_constraints=negative_constraint_terms,
            non_relaxable_constraints=non_relaxable_constraint_terms,
        )
        should_wait_for_enhanced = enhanced_needed and tier != "enhanced"
        if valid_hits >= required_count and not should_wait_for_enhanced:
            early_stop_reason = f"valid_hits>={required_count}"
            skipped_tiers.extend(
                f"{item}:early_stop"
                for item in RECALL_TIER_ORDER
                if item not in executed_tiers and item not in skipped_tiers
            )
            break
        if (
            tier == "fast"
            and not should_wait_for_enhanced
            and valid_hits <= 0
            and validation["invalid_reasons"].get("core_product_type_mismatch")
        ):
            skip_reason = "all_fast_hits_invalid_by_core_type"
            skipped_tiers.extend(
                f"{item}:{skip_reason}"
                for item in RECALL_TIER_ORDER
                if item not in executed_tiers and item not in skipped_tiers
            )
            break

    return {
        "chunk_rows": chunk_rows,
        "visual_text_rows": visual_text_rows,
        "image_rows": image_rows,
        "catalog_rows": catalog_rows,
        "rag_rows": rag_rows,
        "combined_rows": combined_rows,
        "validation": validation,
        "visual_embedding_query": visual_embedding_query if "enhanced" in executed_tiers else "",
        "image_recall_error": image_recall_error,
        "parallel_recall_timeout": parallel_timeout,
        "parallel_recall_errors": parallel_errors,
        "channel_timings": channel_timings,
        "executed_tiers": executed_tiers,
        "skipped_tiers": skipped_tiers,
        "early_stop_reason": early_stop_reason,
        "tier_attempts": tier_attempts,
        "skip_reason": skip_reason,
        "zero_reason": zero_reason,
        "zero_scope": zero_scope,
        "stage_pre_filter_summary": pre_filter_summary,
        "pre_filter_summary": pre_filter_summary,
        "stage_timing_summary": _stage_timing_summary(
            pre_filter_summary=pre_filter_summary,
            tier_attempts=tier_attempts,
            started_at=stage_started,
            fusion_elapsed_ms=fusion_elapsed_ms,
        ),
        "tier_parallelism_summary": _tier_parallelism_summary(channel_timings, tier_attempts),
    }


def _product_type_spec(
    *,
    core_product_type: str | None,
    core_product_aliases: list[str] | None,
    must_match_product_type: bool,
    taxonomy_path: list[str] | None,
    blocked_product_types: list[str] | None,
    allowed_product_type_aliases: list[str] | None,
    query: str,
    category: str | None,
    subcategory: str | None,
    recall_terms: list[str] | None,
) -> dict[str, Any]:
    configured = product_type_by_id(core_product_type)
    inferred = configured or resolve_product_type(query, category, subcategory, recall_terms or [])
    aliases = _unique_terms([*(core_product_aliases or []), *(inferred.get("core_product_aliases") or [])])
    taxonomy_path_value = _unique_terms([*(taxonomy_path or []), *(inferred.get("taxonomy_path") or [])])
    blocked = _unique_terms([*(blocked_product_types or []), *(inferred.get("blocked_product_types") or [])])
    allowed = _unique_terms(
        [*(allowed_product_type_aliases or []), *(inferred.get("allowed_product_type_aliases") or aliases)]
    )
    product_type = str(core_product_type or inferred.get("core_product_type") or "").strip() or None
    return {
        "active": bool(product_type or aliases or taxonomy_path_value),
        "core_product_type": product_type,
        "core_product_aliases": aliases,
        "must_match_product_type": bool(must_match_product_type or product_type),
        "taxonomy_path": taxonomy_path_value,
        "blocked_product_types": blocked,
        "allowed_product_type_aliases": allowed or aliases,
    }


def _product_validation_spec(product_type_spec: dict[str, Any]) -> dict[str, Any]:
    return {
        "active": bool(product_type_spec.get("active")),
        "core_product_type": product_type_spec.get("core_product_type"),
        "core_product_aliases": product_type_spec.get("core_product_aliases") or [],
        "must_match_product_type": bool(product_type_spec.get("must_match_product_type")),
        "taxonomy_path": product_type_spec.get("taxonomy_path") or [],
        "blocked_product_types": product_type_spec.get("blocked_product_types") or [],
        "allowed_product_type_aliases": product_type_spec.get("allowed_product_type_aliases") or [],
    }


async def _build_global_pre_filter_context(
    *,
    top_k: int,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    negative_constraints: list[str],
    product_validation_spec: dict[str, Any],
) -> dict[str, Any]:
    started = time.perf_counter()
    core_terms, blocked_terms, applied_core = _pre_filter_product_terms(product_validation_spec)
    candidate_limit = max(top_k * 30, 100)
    prefilter = _runtime_override("prefilter_catalog_product_ids", prefilter_catalog_product_ids)
    try:
        product_ids = await prefilter(
            top_k=candidate_limit,
            category=category,
            subcategory=None,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=excluded_terms,
            core_product_terms=core_terms if applied_core else [],
            blocked_product_terms=blocked_terms,
        )
        pre_filter_error = None
    except Exception as exc:  # noqa: BLE001 - prefilter is an optimization; recall can continue without it.
        product_ids = None
        pre_filter_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    zero_reason = None
    zero_scope = None
    stop_search = False
    if product_ids == []:
        zero_reason = _global_zero_reason(
            applied_core=applied_core,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            excluded_terms=excluded_terms,
            negative_constraints=negative_constraints,
        )
        zero_scope = "non_relaxable"
        stop_search = True
    filters = {
        "category": category,
        "min_price": _optional_number(min_price),
        "max_price": _optional_number(max_price),
        "brand": brand,
        "excluded_terms": excluded_terms,
        "negative_constraints": negative_constraints,
        "core_product_terms": core_terms if applied_core else [],
        "blocked_product_terms": blocked_terms,
    }
    summary = {
        "scope": "global",
        "elapsed_ms": elapsed_ms,
        "candidate_count": len(product_ids or []),
        "candidate_limit": candidate_limit,
        "filters": {key: value for key, value in filters.items() if value not in (None, "", [], {})},
        "zero_reason": zero_reason,
        "zero_scope": zero_scope,
        "stop_search": stop_search,
        "applied_core_product_type": applied_core,
        "core_product_type": product_validation_spec.get("core_product_type"),
        "error": pre_filter_error,
    }
    return {
        "product_ids": product_ids,
        "stop_search": stop_search,
        "zero_reason": zero_reason,
        "zero_scope": zero_scope,
        "summary": summary,
    }


async def _build_stage_pre_filter_context(
    *,
    stage_name: str,
    top_k: int,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    product_validation_spec: dict[str, Any],
) -> dict[str, Any]:
    started = time.perf_counter()
    core_terms, blocked_terms, applied_core = _pre_filter_product_terms(product_validation_spec)
    candidate_limit = max(top_k * 20, 60)
    prefilter = _runtime_override("prefilter_catalog_product_ids", prefilter_catalog_product_ids)
    try:
        product_ids = await prefilter(
            top_k=candidate_limit,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=excluded_terms,
            core_product_terms=core_terms if applied_core else [],
            blocked_product_terms=blocked_terms,
        )
        pre_filter_error = None
    except Exception as exc:  # noqa: BLE001 - prefilter is an optimization; recall can continue without it.
        product_ids = None
        pre_filter_error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    zero_reason = None
    zero_scope = None
    if product_ids == []:
        if applied_core:
            zero_reason = "core_product_type_no_candidate" if not subcategory else "subcategory_no_candidate"
        elif subcategory:
            zero_reason = "subcategory_no_candidate"
        elif category or min_price is not None or max_price is not None or brand:
            zero_reason = "structured_filter_no_candidate"
        else:
            zero_reason = "stage_pre_filter_no_candidate"
        zero_scope = (
            "relaxable"
            if zero_reason in {"subcategory_no_candidate", "soft_preference_no_candidate", "expansion_no_candidate"}
            else "non_relaxable"
        )
    filters = {
        "category": category,
        "subcategory": subcategory,
        "min_price": _optional_number(min_price),
        "max_price": _optional_number(max_price),
        "brand": brand,
        "excluded_terms": excluded_terms,
        "core_product_terms": core_terms if applied_core else [],
        "blocked_product_terms": blocked_terms,
    }
    return {
        "product_ids": product_ids,
        "skip_reason": zero_reason,
        "zero_reason": zero_reason,
        "zero_scope": zero_scope,
        "summary": {
            "scope": "stage",
            "stage": stage_name,
            "elapsed_ms": elapsed_ms,
            "candidate_count": len(product_ids or []),
            "candidate_limit": candidate_limit,
            "filters": {key: value for key, value in filters.items() if value not in (None, "", [], {})},
            "empty_reason": zero_reason,
            "zero_reason": zero_reason,
            "zero_scope": zero_scope,
            "stop_search": False,
            "applied_core_product_type": applied_core,
            "core_product_type": product_validation_spec.get("core_product_type"),
            "error": pre_filter_error,
        },
    }


def _pre_filter_product_terms(product_validation_spec: dict[str, Any]) -> tuple[list[str], list[str], bool]:
    core_terms = _unique_terms(
        [
            *(product_validation_spec.get("allowed_product_type_aliases") or []),
            *(product_validation_spec.get("core_product_aliases") or []),
            product_validation_spec.get("core_product_type"),
            *((product_validation_spec.get("taxonomy_path") or [])[-1:]),
        ]
    )
    blocked_terms = _unique_terms(product_validation_spec.get("blocked_product_types") or [])
    return core_terms, blocked_terms, bool(product_validation_spec.get("must_match_product_type") and core_terms)


def _global_zero_reason(
    *,
    applied_core: bool,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    excluded_terms: list[str],
    negative_constraints: list[str],
) -> str:
    if brand:
        return "brand_no_candidate"
    if min_price is not None or max_price is not None:
        return "price_no_candidate"
    if excluded_terms or negative_constraints:
        return "explicit_negative_filtered_all"
    if applied_core:
        return "core_product_type_no_candidate"
    return "non_relaxable_no_candidate"


def _stage_timing_summary(
    *,
    pre_filter_summary: dict[str, Any],
    tier_attempts: list[dict[str, Any]],
    started_at: float,
    fusion_elapsed_ms: float,
) -> dict[str, Any]:
    tier_ms = {
        str(item.get("tier")): float(item.get("elapsed_ms") or 0) for item in tier_attempts if isinstance(item, dict)
    }
    return {
        "pre_filter_ms": float(pre_filter_summary.get("elapsed_ms") or 0),
        "fast_ms": round(tier_ms.get("fast", 0.0), 2),
        "semantic_ms": round(tier_ms.get("semantic", 0.0), 2),
        "enhanced_ms": round(tier_ms.get("enhanced", 0.0), 2),
        "fusion_ms": round(fusion_elapsed_ms, 2),
        "ranking_ms": None,
        "total_stage_ms": round((time.perf_counter() - started_at) * 1000, 2),
    }


def _rag_timing_summary(
    *,
    global_pre_filter_summary: dict[str, Any],
    stage_attempts: list[dict[str, Any]],
    started_at: float,
) -> dict[str, Any]:
    stage_summaries = [
        attempt.get("stage_timing_summary") or {} for attempt in stage_attempts if isinstance(attempt, dict)
    ]
    stage_total_ms = sum(float(item.get("total_stage_ms") or 0) for item in stage_summaries)
    recall_total_ms = sum(
        float(item.get("fast_ms") or 0) + float(item.get("semantic_ms") or 0) + float(item.get("enhanced_ms") or 0)
        for item in stage_summaries
    )
    fusion_total_ms = sum(float(item.get("fusion_ms") or 0) for item in stage_summaries)
    return {
        "total_rag_ms": round((time.perf_counter() - started_at) * 1000, 2),
        "global_pre_filter_ms": float(global_pre_filter_summary.get("elapsed_ms") or 0),
        "stage_total_ms": round(stage_total_ms, 2),
        "recall_total_ms": round(recall_total_ms, 2),
        "fusion_total_ms": round(fusion_total_ms, 2),
    }


def _tier_parallelism_summary(channel_timings: dict[str, Any], tier_attempts: list[dict[str, Any]]) -> dict[str, Any]:
    by_tier: dict[str, list[dict[str, Any]]] = {}
    for timing in channel_timings.values():
        if isinstance(timing, dict):
            by_tier.setdefault(str(timing.get("tier") or "unknown"), []).append(timing)
    tier_elapsed = {
        str(item.get("tier")): float(item.get("elapsed_ms") or 0) for item in tier_attempts if isinstance(item, dict)
    }
    result: dict[str, Any] = {}
    for tier, timings in by_tier.items():
        elapsed_values = [float(item.get("elapsed_ms") or 0) for item in timings]
        max_elapsed = max(elapsed_values or [0.0])
        sum_elapsed = sum(elapsed_values)
        result[tier] = {
            "tier_elapsed_ms": round(tier_elapsed.get(tier, max_elapsed), 2),
            "sum_channel_elapsed_ms": round(sum_elapsed, 2),
            "max_channel_elapsed_ms": round(max_elapsed, 2),
            "parallelism_ratio": round(sum_elapsed / max_elapsed, 2) if max_elapsed > 0 else 0,
            "timeout_channels": [
                name
                for name, item in channel_timings.items()
                if isinstance(item, dict) and item.get("tier") == tier and item.get("timeout")
            ],
        }
    return result


def _fusion_summary(rows: list[dict[str, Any]], valid_rows: list[dict[str, Any]]) -> dict[str, Any]:
    product_sources: dict[str, list[str]] = {}
    for row in rows:
        product_id = str(row.get("id") or "").strip()
        if not product_id:
            continue
        product_sources.setdefault(product_id, [])
        product_sources[product_id] = _unique_terms([*product_sources[product_id], *_row_recall_sources([row])])
    unique_products = len(product_sources)
    return {
        "input_rows": len(rows),
        "unique_products": unique_products,
        "duplicate_rows_removed": max(0, len(rows) - unique_products),
        "valid_products": _unique_product_count(valid_rows),
        "sources_by_product": dict(list(product_sources.items())[:8]),
    }


def _required_valid_hits(top_k: int) -> int:
    if top_k <= 1:
        return 1
    return max(1, min(3, top_k // 2))


def _channel_top_k(top_k: int, required_count: int) -> int:
    return max(1, min(top_k, max(required_count * 2, 6)))


def _embedding_expansion_terms(
    *,
    stage_name: str,
    expanded_terms: list[str],
    visual_recall_terms: list[str],
    same_product_search: bool,
) -> list[str]:
    terms: list[Any] = []
    if stage_name in {"expansion", "same_category_catalog", "drop_subcategory"}:
        terms.extend(expanded_terms)
    if same_product_search:
        terms.extend(visual_recall_terms)
    return _unique_terms(terms)


def _embedding_boost_terms(*, stage_name: str, stage_boost_terms: list[str]) -> list[str]:
    return _unique_terms(stage_boost_terms) if stage_name == "strict" else []


def _channel_valid_hits(channel_timings: dict[str, Any], channel_name: str) -> int:
    timing = channel_timings.get(channel_name)
    if not isinstance(timing, dict):
        return 0
    return int(timing.get("valid_hits") or 0)


def _annotate_channel_validation_counts(
    channel_timings: dict[str, Any],
    rows: list[dict[str, Any]],
    *,
    product_type_spec: dict[str, Any],
    min_price: Decimal | None,
    max_price: Decimal | None,
    negative_constraints: list[str],
    non_relaxable_constraints: list[str],
) -> None:
    if not channel_timings or not rows:
        return
    for channel_name, timing in channel_timings.items():
        if not isinstance(timing, dict):
            continue
        channel_rows = [row for row in rows if channel_name in _row_recall_sources([row])]
        if not channel_rows:
            continue
        validation = _validate_product_rows(
            channel_rows,
            product_type_spec=product_type_spec,
            min_price=min_price,
            max_price=max_price,
            negative_constraints=negative_constraints,
            non_relaxable_constraints=non_relaxable_constraints,
        )
        timing["valid_hits"] = validation["valid_hits"]
        timing["invalid_hits"] = validation["invalid_hits"]
        if validation["invalid_reasons"]:
            timing["invalid_reasons"] = validation["invalid_reasons"]


def _validate_product_rows(
    rows: list[dict[str, Any]],
    *,
    product_type_spec: dict[str, Any],
    min_price: Decimal | None,
    max_price: Decimal | None,
    negative_constraints: list[str],
    non_relaxable_constraints: list[str],
) -> dict[str, Any]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        product_id = str(row.get("id") or "").strip()
        if product_id:
            grouped.setdefault(product_id, []).append(row)

    valid_ids: set[str] = set()
    filtered_products: list[dict[str, Any]] = []
    valid_products: list[dict[str, Any]] = []
    invalid_reasons: dict[str, int] = {}
    for product_id, product_rows in grouped.items():
        row = product_rows[0]
        verdict = _validate_product_candidate(
            product_rows,
            product_type_spec=product_type_spec,
            min_price=min_price,
            max_price=max_price,
            negative_constraints=negative_constraints,
        )
        payload = {
            "product_id": product_id,
            "name": row.get("name"),
            "category": row.get("category"),
            "subcategory": row.get("sub_category"),
            "price": _optional_number(row.get("price")),
            "recall_sources": _row_recall_sources(product_rows),
            "matched_constraints": verdict["matched_constraints"],
            "missed_constraints": verdict["missed_constraints"],
        }
        if verdict["valid"]:
            valid_ids.add(product_id)
            valid_products.append({**payload, "kept_reasons": verdict["kept_reasons"]})
        else:
            reasons = verdict["invalid_reasons"]
            for reason in reasons:
                invalid_reasons[reason] = invalid_reasons.get(reason, 0) + 1
            filtered_products.append({**payload, "invalid_reasons": reasons})

    valid_rows = [row for row in rows if str(row.get("id") or "").strip() in valid_ids]
    return {
        "valid_rows": valid_rows,
        "valid_hits": len(valid_ids),
        "invalid_hits": len(filtered_products),
        "valid_products": valid_products[:10],
        "filtered_products": filtered_products[:20],
        "invalid_reasons": invalid_reasons,
        "summary": {
            "valid_hits": len(valid_ids),
            "invalid_hits": len(filtered_products),
            "invalid_reasons": invalid_reasons,
            "non_relaxable_constraints": non_relaxable_constraints,
        },
    }


def _validate_product_candidate(
    rows: list[dict[str, Any]],
    *,
    product_type_spec: dict[str, Any],
    min_price: Decimal | None,
    max_price: Decimal | None,
    negative_constraints: list[str],
) -> dict[str, Any]:
    row = rows[0]
    text = " ".join(_row_searchable_text(item) for item in rows)
    identity_text = " ".join(_row_product_identity_text(item) for item in rows)
    invalid_reasons: list[str] = []
    matched_constraints: list[str] = []
    missed_constraints: list[str] = []
    kept_reasons: list[str] = []

    if product_type_spec.get("must_match_product_type"):
        if product_type_matches_text(product_type_spec, identity_text):
            matched_constraints.append("core_product_type")
            kept_reasons.append("核心商品类型匹配")
        else:
            invalid_reasons.append("core_product_type_mismatch")
            missed_constraints.append("core_product_type")
    blocked = blocked_product_type_matches(product_type_spec, identity_text)
    if blocked:
        invalid_reasons.append("blocked_product_type")
        missed_constraints.append("blocked_product_type:" + ",".join(blocked[:3]))

    price = _decimal_or_none(row.get("price"))
    if min_price is not None and (price is None or price < min_price):
        invalid_reasons.append("min_price_violation")
        missed_constraints.append("min_price")
    elif min_price is not None:
        matched_constraints.append("min_price")
    if max_price is not None and (price is None or price > max_price):
        invalid_reasons.append("max_price_violation")
        missed_constraints.append("max_price")
    elif max_price is not None:
        matched_constraints.append("max_price")

    violated_negative = [term for term in _negative_terms(negative_constraints) if _negative_term_violates(text, term)]
    if violated_negative:
        invalid_reasons.append("explicit_negative_constraint")
        missed_constraints.extend(f"negative:{term}" for term in violated_negative[:3])
    elif negative_constraints:
        matched_constraints.append("negative_constraints")

    if not invalid_reasons:
        kept_reasons.append("未违反硬约束或显式负向约束")
    return {
        "valid": not invalid_reasons,
        "invalid_reasons": invalid_reasons,
        "matched_constraints": _unique_terms(matched_constraints),
        "missed_constraints": _unique_terms(missed_constraints),
        "kept_reasons": _unique_terms(kept_reasons),
    }


def _row_recall_sources(rows: list[dict[str, Any]]) -> list[str]:
    values: list[Any] = []
    for row in rows:
        values.append(row.get("recall_source"))
        values.extend(row.get("match_sources") or [])
    return _unique_terms(values)


def _negative_terms(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        if text.startswith("exclude:"):
            text = text.removeprefix("exclude:")
        text = text.replace("不含", "").replace("不要", "").replace("无", "")
        if text and text not in result:
            result.append(text)
    return result


def _negative_term_violates(text: str, term: str) -> bool:
    if term not in text:
        return False
    safe_phrases = [
        f"不含{term}",
        f"不{term}",
        f"不是{term}",
        f"无{term}",
        f"未添加{term}",
        f"不添加{term}",
        f"不含有{term}",
        f"0{term}",
        f"零{term}",
    ]
    return not any(phrase in text for phrase in safe_phrases)


def _optional_number(value: Any) -> float | None:
    number = _decimal_or_none(value)
    return float(number) if number is not None else None


def _decimal_or_none(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _row_searchable_text(row: dict[str, Any]) -> str:
    values: list[Any] = [
        row.get("name"),
        row.get("category"),
        row.get("sub_category"),
        row.get("brand"),
        row.get("topic"),
        row.get("recommend_summary"),
        row.get("feature_tags"),
        row.get("risk_groups"),
        row.get("suitable_groups"),
        row.get("review_summary"),
        row.get("best_sku"),
    ]
    if not row.get("catalog_fallback"):
        values.append(row.get("content"))
    parts: list[str] = []
    for value in values:
        if value is None:
            continue
        if isinstance(value, (list, tuple, set)):
            parts.extend(str(item or "") for item in value)
        elif isinstance(value, dict):
            parts.extend(str(item or "") for item in value.values())
        else:
            parts.append(str(value))
    return " ".join(parts)


def _row_product_identity_text(row: dict[str, Any]) -> str:
    values: list[Any] = [
        row.get("name"),
        row.get("category"),
        row.get("sub_category"),
        row.get("brand"),
        row.get("feature_tags"),
        row.get("best_sku"),
    ]
    parts: list[str] = []
    for value in values:
        if value is None:
            continue
        if isinstance(value, (list, tuple, set)):
            parts.extend(str(item or "") for item in value)
        elif isinstance(value, dict):
            parts.extend(str(item or "") for item in value.values())
        else:
            parts.append(str(value))
    return " ".join(parts)


async def _recall_catalog_channels(
    *,
    query: str,
    top_k: int,
    product_ids: list[str] | None,
    category: str | None,
    subcategory: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    brand: str | None,
    attributes: dict[str, Any] | None,
    excluded_terms: list[str],
    recall_terms: list[str],
    query_expansion_terms: list[str],
    boost_terms: list[str],
    hard_constraints: list[str],
    soft_constraints: list[str],
    negative_constraints: list[str],
    retrieval_focus: list[str],
    question_type: str,
    catalog_only: bool,
    effective_search_terms: list[str],
    tier: str,
) -> dict[str, Any]:
    channels: list[dict[str, Any]] = []
    primary_terms = _unique_terms([query, *recall_terms, *boost_terms])
    attribute_terms = _constraint_recall_terms(
        hard_constraints=hard_constraints,
        soft_constraints=soft_constraints,
        negative_constraints=negative_constraints,
        attributes=attributes or {},
        retrieval_focus=retrieval_focus,
    )
    if catalog_only:
        channels.append(
            {
                "source": "catalog_same_category_recall",
                "query": query,
                "terms": [],
                "rank_terms": effective_search_terms,
                "require_text_match": False,
                "top_k": top_k,
            }
        )
    else:
        channels.extend(
            [
                {
                    "source": "bm25_keyword_recall",
                    "query": query,
                    "terms": primary_terms,
                    "rank_terms": _unique_terms([*primary_terms, *effective_search_terms]),
                    "require_text_match": True,
                    "top_k": top_k,
                },
                {
                    "source": "exact_title_tag_recall",
                    "query": query,
                    "terms": _unique_terms([subcategory or "", category or "", *recall_terms]),
                    "rank_terms": primary_terms,
                    "require_text_match": True,
                    "top_k": top_k,
                },
            ]
        )
        if attribute_terms:
            channels.append(
                {
                    "source": "attribute_recall",
                    "query": query,
                    "terms": attribute_terms,
                    "rank_terms": _unique_terms([*attribute_terms, *primary_terms]),
                    "require_text_match": True,
                    "top_k": top_k,
                }
            )
        if query_expansion_terms:
            channels.append(
                {
                    "source": "expansion_recall",
                    "query": query,
                    "terms": query_expansion_terms,
                    "rank_terms": _unique_terms([*query_expansion_terms, *primary_terms]),
                    "require_text_match": True,
                    "top_k": top_k,
                }
            )
    if tier == "fast":
        channels = [channel for channel in channels if channel["source"] != "expansion_recall"]
    elif tier == "semantic":
        channels = [channel for channel in channels if channel["source"] == "expansion_recall"]
    else:
        channels = []

    rows: list[dict[str, Any]] = []
    seen_signatures: set[tuple[str, str]] = set()
    tasks: dict[str, asyncio.Task] = {}
    for channel in channels:
        terms = _unique_terms(channel["terms"])
        if channel["require_text_match"] and not terms:
            continue
        source = str(channel["source"])
        tasks[source] = asyncio.create_task(
            _run_catalog_channel(
                channel=channel,
                terms=terms,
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
        )
    if not tasks:
        return {"rows": [], "channel_timings": {}, "channel_errors": {}}

    done, pending = await asyncio.wait(tasks.values(), timeout=CATALOG_CHANNEL_TIMEOUT_SECONDS)
    task_names = {task: name for name, task in tasks.items()}
    channel_timings: dict[str, Any] = {}
    channel_errors: dict[str, Any] = {}
    for task in pending:
        task.cancel()
        name = task_names[task]
        channel_errors[name] = "channel_timeout"
        channel_timings[name] = {
            "tier": tier,
            "elapsed_ms": round(CATALOG_CHANNEL_TIMEOUT_SECONDS * 1000, 2),
            "timeout": True,
            "error": "channel_timeout",
            "hits": 0,
        }
    for task in done:
        name = task_names[task]
        result = task.result()
        channel_timings[name] = {
            "tier": tier,
            "elapsed_ms": result["elapsed_ms"],
            "timeout": False,
            "error": result["error"],
            "hits": _unique_product_count(result["rows"]),
        }
        if result["error"]:
            channel_errors[name] = result["error"]
            continue
        for row in result["rows"]:
            signature = (str(row.get("id") or ""), str(row.get("recall_source") or name))
            if signature in seen_signatures:
                continue
            seen_signatures.add(signature)
            rows.append(row)
    return {"rows": rows, "channel_timings": channel_timings, "channel_errors": channel_errors}


async def _run_catalog_channel(
    *,
    channel: dict[str, Any],
    terms: list[str],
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
) -> dict[str, Any]:
    started = time.perf_counter()
    try:
        rows = await search_catalog_products(
            query=channel["query"],
            top_k=int(channel["top_k"]),
            product_ids=product_ids,
            category=category,
            subcategory=subcategory,
            min_price=min_price,
            max_price=max_price,
            brand=brand,
            attributes=attributes,
            excluded_terms=excluded_terms,
            query_expansion_terms=terms,
            boost_terms=_unique_terms(channel["rank_terms"]),
            question_type=question_type,
            retrieval_focus=retrieval_focus,
            require_text_match=bool(channel["require_text_match"]),
            recall_source=str(channel["source"]),
            catalog_query_mode=str(channel["source"]),
            rank_terms=_unique_terms(channel["rank_terms"]),
        )
        error = None
    except Exception as exc:  # noqa: BLE001 - catalog channels degrade independently.
        rows = []
        error = f"{exc.__class__.__name__}: {str(exc)[:160]}"
    return {
        "rows": rows,
        "error": error,
        "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def _constraint_recall_terms(
    *,
    hard_constraints: list[str],
    soft_constraints: list[str],
    negative_constraints: list[str],
    attributes: dict[str, Any],
    retrieval_focus: list[str],
) -> list[str]:
    values: list[Any] = [*hard_constraints, *soft_constraints, *retrieval_focus]
    values.extend(attributes.keys())
    values.extend(attributes.values())
    cleaned: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        for prefix in ("category:", "subcategory:", "brand:", "exclude:", "min_price=", "max_price="):
            if text.startswith(prefix):
                text = text.removeprefix(prefix)
        if text and text not in negative_constraints:
            cleaned.append(text)
    return _unique_terms(cleaned)[:16]


def _recall_channel_summary(
    *,
    chunk_rows: list[dict[str, Any]],
    visual_text_rows: list[dict[str, Any]],
    image_rows: list[dict[str, Any]],
    catalog_rows: list[dict[str, Any]],
    sql_filters: dict[str, Any],
    query: str,
    category: str | None,
    subcategory: str | None,
    embedding_query: str,
    visual_embedding_query: str,
    recall_terms: list[str],
    query_expansion_terms: list[str],
    boost_terms: list[str],
    effective_search_terms: list[str],
    visual_terms: list[str],
    image_refs: list[str],
    hard_constraints: list[str],
    soft_constraints: list[str],
    negative_constraints: list[str],
    attributes: dict[str, Any],
    retrieval_focus: list[str],
    catalog_only: bool,
) -> dict[str, Any]:
    primary_terms = _unique_terms([query, *recall_terms, *boost_terms])
    exact_terms = _unique_terms([subcategory or "", category or "", *recall_terms])
    attribute_terms = _constraint_recall_terms(
        hard_constraints=hard_constraints,
        soft_constraints=soft_constraints,
        negative_constraints=negative_constraints,
        attributes=attributes,
        retrieval_focus=retrieval_focus,
    )
    summary: dict[str, Any] = {
        "dense_primary_recall": {
            "hits": _unique_product_count(chunk_rows),
            "method": "向量召回，在 product_chunks 上用 embedding_query 做语义相似度检索",
            "fields": ["query", "category", "subcategory", "recall_terms", "boost_terms"],
            "query": embedding_query,
            "terms": effective_search_terms,
            "top_products": [str(row.get("name") or "") for row in chunk_rows[:5]],
        },
        "visual_text_recall": {
            "hits": _unique_product_count(visual_text_rows),
            "method": "视觉文本向量召回，用图片理解出的视觉词在文本 chunk 中找相近商品",
            "fields": ["visual_terms", "visual_attributes", "category", "subcategory"],
            "query": visual_embedding_query,
            "terms": visual_terms,
            "top_products": [str(row.get("name") or "") for row in visual_text_rows[:5]],
        },
        "image_recall": {
            "hits": _unique_product_count(image_rows),
            "method": "图片向量召回，用图片 embedding 在 product_images 中找视觉相似商品",
            "fields": ["image_refs"],
            "terms": [f"image_refs:{len(image_refs)}"] if image_refs else [],
            "top_products": [str(row.get("name") or "") for row in image_rows[:5]],
        },
        "bm25_keyword_recall": {
            "hits": 0,
            "method": "关键词召回，在标题/描述/标签/口碑摘要/chunk 文本上做关键词匹配",
            "fields": ["title", "description", "tags", "review_summary", "chunk_content"],
            "terms": primary_terms,
        },
        "exact_title_tag_recall": {
            "hits": 0,
            "method": "精确标题/标签召回，用类目词、细类词、商品名词和标签做精确或近精确匹配",
            "fields": ["title", "category", "subcategory", "tags"],
            "terms": exact_terms,
        },
        "attribute_recall": {
            "hits": 0,
            "method": "属性召回，用硬约束、软偏好、属性和 retrieval_focus 中的属性词匹配商品标签/摘要",
            "fields": ["feature_tags", "suitable_groups", "risk_groups", "review_summary", "attributes"],
            "terms": attribute_terms,
        },
        "expansion_recall": {
            "hits": 0,
            "method": "扩展词低权重召回，只使用 UnifiedPlanning 给出的 query_expansion_terms",
            "fields": ["query_expansion_terms"],
            "terms": query_expansion_terms,
        },
        "catalog_same_category_recall": {
            "hits": 0,
            "method": "同类目 catalog 兜底，RAG 召回为空时按类目/价格/排除词取同类商品并只排序不跨类目",
            "fields": ["category", "subcategory", "min_price", "max_price", "excluded_terms"],
            "terms": effective_search_terms if catalog_only else [],
        },
    }
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in catalog_rows:
        source = str(row.get("recall_source") or "catalog")
        grouped.setdefault(source, []).append(row)
    for source, rows in grouped.items():
        summary.setdefault(source, {})
        summary[source].update(
            {
                "hits": _unique_product_count(rows),
                "top_products": [str(row.get("name") or "") for row in rows[:5]],
            }
        )
    return summary
