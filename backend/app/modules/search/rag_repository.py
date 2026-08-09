from decimal import Decimal
import json
import re
from typing import Any

from app.core.config import get_settings
from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError
from app.modules.catalog.product_repository import category_filter_values
from app.modules.search.repositories.chunks import (
    fetch_product_chunks_for_embedding,
    fetch_products_for_chunking,
    get_product_chunk_embedding_type,
    replace_product_chunks,
    update_product_chunk_embeddings,
)
from app.modules.search.repositories.helpers import *  # noqa: F403


async def search_product_chunks(
    *,
    query_embedding: list[float],
    top_k: int,
    product_ids: list[str] | None = None,
    category: str | None = None,
    subcategory: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
    attributes: dict[str, Any] | None = None,
    excluded_terms: list[str] | None = None,
    question_type: str | None = None,
    retrieval_focus: list[str] | None = None,
) -> list[dict[str, Any]]:
    if product_ids == []:
        return []
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    vector_cast = _vector_cast()

    params: list[Any] = [_vector_literal(query_embedding)]
    conditions = ["pc.embedding IS NOT NULL", "pc.is_active = TRUE"]
    min_price_index: int | None = None
    max_price_index: int | None = None

    if product_ids:
        params.append(product_ids)
        conditions.append(f"p.id = ANY(${len(params)}::text[])")
    if category:
        params.append(category_filter_values(category))
        conditions.append(
            f"(p.category = ANY(${len(params)}::text[]) OR COALESCE(p.sub_category, '') = ANY(${len(params)}::text[]))"
        )
    if subcategory:
        params.append(str(subcategory).strip())
        conditions.append(f"COALESCE(p.sub_category, '') = ${len(params)}")
    if min_price is not None:
        params.append(min_price)
        min_price_index = len(params)
        conditions.append(
            f"""
            (
                COALESCE(p.price_max, p.price) >= ${len(params)}
                OR EXISTS (
                    SELECT 1
                    FROM product_skus ps_min
                    WHERE ps_min.product_id = p.id
                      AND ps_min.price >= ${len(params)}
                )
            )
            """
        )
    if max_price is not None:
        params.append(max_price)
        max_price_index = len(params)
        conditions.append(
            f"""
            (
                COALESCE(p.price_min, p.price) <= ${len(params)}
                OR EXISTS (
                    SELECT 1
                    FROM product_skus ps_max
                    WHERE ps_max.product_id = p.id
                      AND ps_max.price <= ${len(params)}
                )
            )
            """
        )
    if brand:
        params.append(str(brand))
        conditions.append(f"p.brand = ${len(params)}")
    for key, value in (attributes or {}).items():
        if not str(key).strip() or value in (None, ""):
            continue
        params.append(str(key).strip())
        key_index = len(params)
        params.append(str(value).strip())
        value_index = len(params)
        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM product_skus ps_attr
                WHERE ps_attr.product_id = p.id
                  AND ps_attr.properties ->> ${key_index} = ${value_index}
            )
            """
        )
    for term in excluded_terms or []:
        params.append(f"%{term}%")
        term_index = len(params)
        conditions.append(
            f"""
            p.name NOT ILIKE ${term_index}
            AND COALESCE(p.description, '') NOT ILIKE ${term_index}
            AND p.category NOT ILIKE ${term_index}
            AND COALESCE(p.sub_category, '') NOT ILIKE ${term_index}
            AND NOT EXISTS (
                SELECT 1
                FROM product_knowledge_chunks excluded_pc
                WHERE excluded_pc.product_id = p.id
                  AND excluded_pc.is_active = TRUE
                  AND excluded_pc.content ILIKE ${term_index}
            )
            AND NOT EXISTS (
                SELECT 1
                FROM product_skus excluded_ps
                WHERE excluded_ps.product_id = p.id
                  AND excluded_ps.properties::text ILIKE ${term_index}
            )
            """
        )

    chunk_limit = max(top_k * 10, 50)
    params.append(chunk_limit)
    limit_index = len(params)
    where_clause = " AND ".join(conditions)
    sku_budget_order = _sku_budget_order(min_price_index=min_price_index, max_price_index=max_price_index)

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            f"""
            SELECT
                p.id,
                p.name,
                p.category,
                p.price,
                p.image_url,
                p.brand,
                COALESCE(p.sub_category, '') AS sub_category,
                p.price_min,
                p.price_max,
                p.feature_tags,
                p.risk_groups,
                p.suitable_groups,
                p.recommend_summary,
                (
                    SELECT jsonb_build_object(
                        'sku_id', ps_best.id,
                        'properties', ps_best.properties,
                        'price', ps_best.price,
                        'capacity_value', ps_best.capacity_value,
                        'capacity_unit', ps_best.capacity_unit,
                        'unit_price', ps_best.unit_price,
                        'sku_positioning', ps_best.sku_positioning,
                        'suitable_scene', ps_best.suitable_scene,
                        'is_best_value', ps_best.is_best_value
                    )
                    FROM product_skus ps_best
                    WHERE ps_best.product_id = p.id
                    ORDER BY {sku_budget_order}, ps_best.is_best_value DESC, ps_best.unit_price ASC NULLS LAST, ps_best.price ASC, ps_best.id ASC
                    LIMIT 1
                ) AS best_sku,
                (
                    SELECT jsonb_build_object(
                        'avg_rating', prs.avg_rating,
                        'review_count', prs.review_count,
                        'positive_summary', prs.positive_summary,
                        'negative_summary', prs.negative_summary,
                        'suitable_summary', prs.suitable_summary,
                        'risk_summary', prs.risk_summary,
                        'positive_tags', prs.positive_tags,
                        'negative_tags', prs.negative_tags,
                        'risk_groups', prs.risk_groups
                    )
                    FROM product_review_summaries prs
                    WHERE prs.product_id = p.id
                    LIMIT 1
                ) AS review_summary,
                pc.id AS chunk_id,
                pc.chunk_type,
                pc.content,
                pc.source_table,
                pc.source_id,
                pc.source_metadata,
                pc.weight,
                pc.topic,
                pc.sentiment,
                pc.rating,
                pc.trust_level,
                (pc.embedding <=> $1::{vector_cast}) AS distance
            FROM product_knowledge_chunks pc
            JOIN products p ON p.id = pc.product_id
            WHERE {where_clause}
            ORDER BY pc.embedding <=> $1::{vector_cast}
            LIMIT ${limit_index}
            """,
            *params,
        )
    return [_record_to_dict(row) for row in rows]


async def search_product_images_by_embedding(
    *,
    query_embedding: list[float],
    top_k: int,
    product_ids: list[str] | None = None,
    category: str | None = None,
    subcategory: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
    attributes: dict[str, Any] | None = None,
    excluded_terms: list[str] | None = None,
) -> list[dict[str, Any]]:
    if product_ids == []:
        return []
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    vector_cast = _vector_cast()

    params: list[Any] = [_vector_literal(query_embedding)]
    conditions = ["pi.embedding IS NOT NULL"]
    min_price_index: int | None = None
    max_price_index: int | None = None

    if product_ids:
        params.append(product_ids)
        conditions.append(f"p.id = ANY(${len(params)}::text[])")
    if category:
        params.append(category_filter_values(category))
        conditions.append(
            f"(p.category = ANY(${len(params)}::text[]) OR COALESCE(p.sub_category, '') = ANY(${len(params)}::text[]))"
        )
    if subcategory:
        params.append(str(subcategory).strip())
        conditions.append(f"COALESCE(p.sub_category, '') = ${len(params)}")
    if min_price is not None:
        params.append(min_price)
        min_price_index = len(params)
        conditions.append(
            f"""
            (
                COALESCE(p.price_max, p.price) >= ${len(params)}
                OR EXISTS (
                    SELECT 1
                    FROM product_skus ps_min
                    WHERE ps_min.product_id = p.id
                      AND ps_min.price >= ${len(params)}
                )
            )
            """
        )
    if max_price is not None:
        params.append(max_price)
        max_price_index = len(params)
        conditions.append(
            f"""
            (
                COALESCE(p.price_min, p.price) <= ${len(params)}
                OR EXISTS (
                    SELECT 1
                    FROM product_skus ps_max
                    WHERE ps_max.product_id = p.id
                      AND ps_max.price <= ${len(params)}
                )
            )
            """
        )
    if brand:
        params.append(str(brand))
        conditions.append(f"p.brand = ${len(params)}")
    for key, value in (attributes or {}).items():
        if not str(key).strip() or value in (None, ""):
            continue
        params.append(str(key).strip())
        key_index = len(params)
        params.append(str(value).strip())
        value_index = len(params)
        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM product_skus ps_attr
                WHERE ps_attr.product_id = p.id
                  AND ps_attr.properties ->> ${key_index} = ${value_index}
            )
            """
        )
    for term in excluded_terms or []:
        text = str(term).strip()
        if not text:
            continue
        params.append(f"%{text}%")
        term_index = len(params)
        conditions.append(
            f"""
            p.name NOT ILIKE ${term_index}
            AND COALESCE(p.description, '') NOT ILIKE ${term_index}
            AND p.category NOT ILIKE ${term_index}
            AND COALESCE(p.sub_category, '') NOT ILIKE ${term_index}
            AND NOT EXISTS (
                SELECT 1
                FROM product_knowledge_chunks excluded_pc
                WHERE excluded_pc.product_id = p.id
                  AND excluded_pc.is_active = TRUE
                  AND excluded_pc.content ILIKE ${term_index}
            )
            AND NOT EXISTS (
                SELECT 1
                FROM product_skus excluded_ps
                WHERE excluded_ps.product_id = p.id
                  AND excluded_ps.properties::text ILIKE ${term_index}
            )
            """
        )

    image_limit = max(top_k * 6, 30)
    params.append(image_limit)
    limit_index = len(params)
    where_clause = " AND ".join(conditions)
    sku_budget_order = _sku_budget_order(min_price_index=min_price_index, max_price_index=max_price_index)

    async with pool.acquire() as connection:
        has_is_primary = await _has_column(connection, table_name="product_images", column_name="is_primary")
        image_is_primary_expr = "COALESCE(pi.is_primary, FALSE)" if has_is_primary else "FALSE"
        image_primary_order = f"{image_is_primary_expr} DESC," if has_is_primary else ""
        rows = await connection.fetch(
            f"""
            SELECT
                p.id,
                p.name,
                p.category,
                p.price,
                p.image_url,
                p.brand,
                COALESCE(p.sub_category, '') AS sub_category,
                p.price_min,
                p.price_max,
                p.feature_tags,
                p.risk_groups,
                p.suitable_groups,
                p.recommend_summary,
                (
                    SELECT jsonb_build_object(
                        'sku_id', ps_best.id,
                        'properties', ps_best.properties,
                        'price', ps_best.price,
                        'capacity_value', ps_best.capacity_value,
                        'capacity_unit', ps_best.capacity_unit,
                        'unit_price', ps_best.unit_price,
                        'sku_positioning', ps_best.sku_positioning,
                        'suitable_scene', ps_best.suitable_scene,
                        'is_best_value', ps_best.is_best_value
                    )
                    FROM product_skus ps_best
                    WHERE ps_best.product_id = p.id
                    ORDER BY {sku_budget_order}, ps_best.is_best_value DESC, ps_best.unit_price ASC NULLS LAST, ps_best.price ASC, ps_best.id ASC
                    LIMIT 1
                ) AS best_sku,
                (
                    SELECT jsonb_build_object(
                        'avg_rating', prs.avg_rating,
                        'review_count', prs.review_count,
                        'positive_summary', prs.positive_summary,
                        'negative_summary', prs.negative_summary,
                        'suitable_summary', prs.suitable_summary,
                        'risk_summary', prs.risk_summary,
                        'positive_tags', prs.positive_tags,
                        'negative_tags', prs.negative_tags,
                        'risk_groups', prs.risk_groups
                    )
                    FROM product_review_summaries prs
                    WHERE prs.product_id = p.id
                    LIMIT 1
                ) AS review_summary,
                pi.id AS image_id,
                pi.image_url AS matched_image_url,
                pi.embedding_model AS image_embedding_model,
                {image_is_primary_expr} AS image_is_primary,
                (pi.embedding <=> $1::{vector_cast}) AS distance
            FROM product_images pi
            JOIN products p ON p.id = pi.product_id
            WHERE {where_clause}
            ORDER BY {image_primary_order} pi.embedding <=> $1::{vector_cast}
            LIMIT ${limit_index}
            """,
            *params,
        )
    return [_record_to_dict(row) for row in rows]


async def product_image_embedding_diagnostics() -> dict[str, Any]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")
    async with pool.acquire() as connection:
        table_exists = await connection.fetchval(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = 'public'
                  AND table_name = 'product_images'
            )
            """
        )
        if not table_exists:
            return {
                "table_exists": False,
                "total": 0,
                "embedding_count": 0,
                "coverage": 0.0,
                "embedding_column_type": None,
                "embedding_dimensions": None,
                "embedding_index_count": 0,
            }
        counts = await connection.fetchrow(
            """
            SELECT
                COUNT(*)::int AS total,
                COUNT(*) FILTER (WHERE embedding IS NOT NULL)::int AS embedding_count
            FROM product_images
            """
        )
        column_type = await connection.fetchval(
            """
            SELECT format_type(a.atttypid, a.atttypmod)
            FROM pg_attribute a
            JOIN pg_class c ON c.oid = a.attrelid
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relname = 'product_images'
              AND a.attname = 'embedding'
              AND NOT a.attisdropped
            """
        )
        index_count = await connection.fetchval(
            """
            SELECT COUNT(*)::int
            FROM pg_indexes
            WHERE schemaname = 'public'
              AND tablename = 'product_images'
              AND indexdef ILIKE '%embedding%'
            """
        )
    total = int((counts or {}).get("total") or 0)
    embedding_count = int((counts or {}).get("embedding_count") or 0)
    return {
        "table_exists": True,
        "total": total,
        "embedding_count": embedding_count,
        "coverage": round(embedding_count / total, 4) if total else 0.0,
        "embedding_column_type": column_type,
        "embedding_dimensions": _embedding_dimensions_from_type(column_type),
        "embedding_index_count": int(index_count or 0),
    }


def _embedding_dimensions_from_type(column_type: Any) -> int | None:
    match = re.search(r"\((\d+)\)", str(column_type or ""))
    return int(match.group(1)) if match else None


async def search_catalog_products(
    *,
    query: str,
    top_k: int,
    product_ids: list[str] | None = None,
    category: str | None = None,
    subcategory: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
    attributes: dict[str, Any] | None = None,
    excluded_terms: list[str] | None = None,
    query_expansion_terms: list[str] | None = None,
    boost_terms: list[str] | None = None,
    question_type: str | None = None,
    retrieval_focus: list[str] | None = None,
    require_text_match: bool = True,
    recall_source: str = "catalog",
    catalog_query_mode: str = "catalog",
    rank_terms: list[str] | None = None,
) -> list[dict[str, Any]]:
    if product_ids == []:
        return []
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    params: list[Any] = []
    conditions: list[str] = []
    min_price_index: int | None = None
    max_price_index: int | None = None
    if product_ids:
        params.append(product_ids)
        conditions.append(f"p.id = ANY(${len(params)}::text[])")
    if category:
        params.append(category_filter_values(category))
        conditions.append(
            f"(p.category = ANY(${len(params)}::text[]) OR COALESCE(p.sub_category, '') = ANY(${len(params)}::text[]))"
        )
    if subcategory:
        params.append(str(subcategory).strip())
        conditions.append(f"COALESCE(p.sub_category, '') = ${len(params)}")
    category_terms = category_filter_values(category) if category else []
    subcategory_terms = [str(subcategory).strip()] if subcategory else []
    query_terms = _unique_texts(
        [*_query_terms(query), *(query_expansion_terms or []), *category_terms, *subcategory_terms]
    )
    if require_text_match and query_terms:
        params.append(_term_patterns(query_terms))
        conditions.append(
            f"""EXISTS (
                SELECT 1
                FROM unnest(${len(params)}::text[]) AS q(term)
                WHERE {_product_text_match("q.term")}
            )"""
        )
    boost_score_expr = "0"
    clean_boost_terms = _unique_texts([*(rank_terms or []), *(boost_terms or []), *query_terms])
    if clean_boost_terms:
        params.append(_term_patterns(clean_boost_terms))
        boost_index = len(params)
        boost_score_expr = f"""(
                    SELECT COUNT(*)
                    FROM unnest(${boost_index}::text[]) AS b(term)
                    WHERE {_product_text_match("b.term")}
                )"""
    if min_price is not None:
        params.append(min_price)
        min_price_index = len(params)
        conditions.append(
            f"""
            (
                COALESCE(p.price_max, p.price) >= ${len(params)}
                OR EXISTS (
                    SELECT 1
                    FROM product_skus ps_min
                    WHERE ps_min.product_id = p.id
                      AND ps_min.price >= ${len(params)}
                )
            )
            """
        )
    if max_price is not None:
        params.append(max_price)
        max_price_index = len(params)
        conditions.append(
            f"""
            (
                COALESCE(p.price_min, p.price) <= ${len(params)}
                OR EXISTS (
                    SELECT 1
                    FROM product_skus ps_max
                    WHERE ps_max.product_id = p.id
                      AND ps_max.price <= ${len(params)}
                )
            )
            """
        )
    if brand:
        params.append(str(brand))
        conditions.append(f"p.brand = ${len(params)}")
    for key, value in (attributes or {}).items():
        if not str(key).strip() or value in (None, ""):
            continue
        params.append(str(key).strip())
        key_index = len(params)
        params.append(str(value).strip())
        value_index = len(params)
        conditions.append(
            f"""
            EXISTS (
                SELECT 1
                FROM product_skus ps_attr
                WHERE ps_attr.product_id = p.id
                  AND ps_attr.properties ->> ${key_index} = ${value_index}
            )
            """
        )
    for term in excluded_terms or []:
        text = str(term).strip()
        if not text:
            continue
        params.append(f"%{text}%")
        term_index = len(params)
        conditions.append(
            f"""
            p.name NOT ILIKE ${term_index}
            AND COALESCE(p.description, '') NOT ILIKE ${term_index}
            AND p.category NOT ILIKE ${term_index}
            AND COALESCE(p.sub_category, '') NOT ILIKE ${term_index}
            AND NOT EXISTS (
                SELECT 1
                FROM product_knowledge_chunks pcx
                WHERE pcx.product_id = p.id
                  AND pcx.is_active = TRUE
                  AND pcx.content ILIKE ${term_index}
            )
            AND NOT EXISTS (
                SELECT 1
                FROM product_skus psx
                WHERE psx.product_id = p.id
                  AND psx.properties::text ILIKE ${term_index}
            )
            """
        )

    params.append(top_k)
    limit_index = len(params)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    sku_budget_order = _sku_budget_order(min_price_index=min_price_index, max_price_index=max_price_index)
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            f"""
            WITH candidate_products AS (
                SELECT
                    p.id,
                    p.name,
                    p.category,
                    p.price,
                    p.image_url,
                    p.brand,
                    p.description,
                    COALESCE(p.sub_category, '') AS sub_category,
                    p.price_min,
                    p.price_max,
                    p.feature_tags,
                    p.risk_groups,
                    p.suitable_groups,
                    p.recommend_summary,
                    p.created_at,
                    {boost_score_expr} AS boost_score
                FROM products p
                {where_clause}
                ORDER BY boost_score DESC, p.created_at ASC, p.id ASC
                LIMIT ${limit_index}
            ),
            chunk_stats AS (
                SELECT
                    pc.product_id,
                    COUNT(*) AS chunk_count,
                    COUNT(*) FILTER (WHERE pc.embedding IS NOT NULL) AS embedding_count
                FROM product_knowledge_chunks pc
                JOIN candidate_products cp ON cp.id = pc.product_id
                WHERE pc.is_active = TRUE
                GROUP BY pc.product_id
            )
            SELECT
                cp.id,
                cp.name,
                cp.category,
                cp.price,
                cp.image_url,
                cp.brand,
                cp.description,
                cp.sub_category,
                cp.price_min,
                cp.price_max,
                cp.feature_tags,
                cp.risk_groups,
                cp.suitable_groups,
                cp.recommend_summary,
                (
                    SELECT jsonb_build_object(
                        'sku_id', ps_best.id,
                        'properties', ps_best.properties,
                        'price', ps_best.price,
                        'capacity_value', ps_best.capacity_value,
                        'capacity_unit', ps_best.capacity_unit,
                        'unit_price', ps_best.unit_price,
                        'sku_positioning', ps_best.sku_positioning,
                        'suitable_scene', ps_best.suitable_scene,
                        'is_best_value', ps_best.is_best_value
                    )
                    FROM product_skus ps_best
                    WHERE ps_best.product_id = cp.id
                    ORDER BY {sku_budget_order}, ps_best.is_best_value DESC, ps_best.unit_price ASC NULLS LAST, ps_best.price ASC, ps_best.id ASC
                    LIMIT 1
                ) AS best_sku,
                (
                    SELECT jsonb_build_object(
                        'avg_rating', prs.avg_rating,
                        'review_count', prs.review_count,
                        'positive_summary', prs.positive_summary,
                        'negative_summary', prs.negative_summary,
                        'suitable_summary', prs.suitable_summary,
                        'risk_summary', prs.risk_summary,
                        'positive_tags', prs.positive_tags,
                        'negative_tags', prs.negative_tags,
                        'risk_groups', prs.risk_groups
                    )
                    FROM product_review_summaries prs
                    WHERE prs.product_id = cp.id
                    LIMIT 1
                ) AS review_summary,
                COALESCE(cs.chunk_count, 0) AS chunk_count,
                COALESCE(cs.embedding_count, 0) AS embedding_count,
                cp.boost_score
            FROM candidate_products cp
            LEFT JOIN chunk_stats cs ON cs.product_id = cp.id
            ORDER BY cp.boost_score DESC, cp.created_at ASC, cp.id ASC
            """,
            *params,
        )
    return [
        _catalog_row_to_search_row(
            row,
            query=query,
            recall_source=recall_source,
            catalog_query_mode=catalog_query_mode,
            catalog_rank_terms=clean_boost_terms,
        )
        for row in rows
    ]


async def prefilter_catalog_product_ids(
    *,
    top_k: int,
    category: str | None = None,
    subcategory: str | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    brand: str | None = None,
    attributes: dict[str, Any] | None = None,
    excluded_terms: list[str] | None = None,
    core_product_terms: list[str] | None = None,
    blocked_product_terms: list[str] | None = None,
) -> list[str]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    params: list[Any] = []
    conditions: list[str] = []
    if category:
        params.append(category_filter_values(category))
        conditions.append(
            f"(p.category = ANY(${len(params)}::text[]) OR COALESCE(p.sub_category, '') = ANY(${len(params)}::text[]))"
        )
    if subcategory:
        params.append(str(subcategory).strip())
        conditions.append(f"COALESCE(p.sub_category, '') = ${len(params)}")
    if core_product_terms:
        params.append(_term_patterns(core_product_terms))
        conditions.append(
            f"""EXISTS (
                SELECT 1
                FROM unnest(${len(params)}::text[]) AS core(term)
                WHERE {_product_identity_match("core.term")}
            )"""
        )
    if min_price is not None:
        params.append(min_price)
        conditions.append(
            f"""(
                COALESCE(p.price_max, p.price) >= ${len(params)}
                OR EXISTS (
                    SELECT 1 FROM product_skus ps_min
                    WHERE ps_min.product_id = p.id AND ps_min.price >= ${len(params)}
                )
            )"""
        )
    if max_price is not None:
        params.append(max_price)
        conditions.append(
            f"""(
                COALESCE(p.price_min, p.price) <= ${len(params)}
                OR EXISTS (
                    SELECT 1 FROM product_skus ps_max
                    WHERE ps_max.product_id = p.id AND ps_max.price <= ${len(params)}
                )
            )"""
        )
    if brand:
        params.append(str(brand))
        conditions.append(f"p.brand = ${len(params)}")
    for key, value in (attributes or {}).items():
        if not str(key).strip() or value in (None, ""):
            continue
        params.append(str(key).strip())
        key_index = len(params)
        params.append(str(value).strip())
        value_index = len(params)
        conditions.append(
            f"""EXISTS (
                SELECT 1 FROM product_skus ps_attr
                WHERE ps_attr.product_id = p.id
                  AND ps_attr.properties ->> ${key_index} = ${value_index}
            )"""
        )
    for term in [*(excluded_terms or []), *(blocked_product_terms or [])]:
        text = str(term).strip()
        if not text:
            continue
        params.append(f"%{text}%")
        conditions.append(f"NOT ({_product_identity_match(f'${len(params)}')})")

    limit = max(1, int(top_k))
    params.append(limit)
    limit_index = len(params)
    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""
    async with pool.acquire() as connection:
        rows = await connection.fetch(
            f"""
            SELECT p.id
            FROM products p
            {where_clause}
            ORDER BY p.created_at ASC, p.id ASC
            LIMIT ${limit_index}
            """,
            *params,
        )
    return [str(row["id"]) for row in rows]


async def insert_rag_retrieval_log(
    *,
    session_id: str | None,
    message_id: str | None,
    query_text: str,
    intent: str,
    constraints: dict[str, Any],
    candidate_product_ids: list[str],
    latency_ms: int | None,
) -> None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO rag_retrieval_logs (
                session_id, message_id, query_text, intent, constraints, candidate_product_ids, latency_ms
            )
            VALUES ($1::uuid, $2::uuid, $3, $4, $5::jsonb, $6::jsonb, $7)
            """,
            session_id,
            message_id,
            query_text,
            intent,
            json.dumps(constraints, ensure_ascii=False, default=str),
            json.dumps(candidate_product_ids, ensure_ascii=False),
            latency_ms,
        )
