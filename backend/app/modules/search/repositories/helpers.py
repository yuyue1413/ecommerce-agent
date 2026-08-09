from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from app.core.config import get_settings


def _record_to_dict(row: Any) -> dict[str, Any]:
    return dict(row)


def _product_text_match(pattern_expr: str) -> str:
    return f"""
                   p.name ILIKE {pattern_expr}
                   OR COALESCE(p.description, '') ILIKE {pattern_expr}
                   OR p.category ILIKE {pattern_expr}
                   OR COALESCE(p.sub_category, '') ILIKE {pattern_expr}
                   OR EXISTS (
                       SELECT 1
                       FROM product_knowledge_chunks pcm
                       WHERE pcm.product_id = p.id
                         AND pcm.is_active = TRUE
                         AND (
                            pcm.content ILIKE {pattern_expr}
                            OR COALESCE(pcm.topic, '') ILIKE {pattern_expr}
                            OR COALESCE(pcm.sentiment, '') ILIKE {pattern_expr}
                            OR COALESCE(pcm.brand, '') ILIKE {pattern_expr}
                            OR COALESCE(pcm.category, '') ILIKE {pattern_expr}
                            OR COALESCE(pcm.sub_category, '') ILIKE {pattern_expr}
                            OR COALESCE(pcm.source_metadata::text, '') ILIKE {pattern_expr}
                         )
                   )
                   OR EXISTS (
                       SELECT 1
                       FROM product_skus psm
                       WHERE psm.product_id = p.id
                         AND psm.properties::text ILIKE {pattern_expr}
                   )
            """.strip()


def _product_identity_match(pattern_expr: str) -> str:
    return f"""
                   p.name ILIKE {pattern_expr}
                   OR p.category ILIKE {pattern_expr}
                   OR COALESCE(p.sub_category, '') ILIKE {pattern_expr}
                   OR COALESCE(p.brand, '') ILIKE {pattern_expr}
                   OR COALESCE(p.feature_tags::text, '') ILIKE {pattern_expr}
                   OR COALESCE(p.suitable_groups::text, '') ILIKE {pattern_expr}
                   OR COALESCE(p.recommend_summary, '') ILIKE {pattern_expr}
            """.strip()


def _sku_budget_order(*, min_price_index: int | None, max_price_index: int | None) -> str:
    parts: list[str] = []
    if min_price_index is not None:
        parts.append(f"ps_best.price >= ${min_price_index}")
    if max_price_index is not None:
        parts.append(f"ps_best.price <= ${max_price_index}")
    if not parts:
        return "0::int"
    return f"CASE WHEN {' AND '.join(parts)} THEN 0 ELSE 1 END"


def _query_terms(query: str) -> list[str]:
    raw_terms = re.split(r"[\s,，、;；|]+", str(query or "").strip())
    terms: list[str] = []
    for term in raw_terms:
        text = term.strip()
        if len(text) < 2 or text in terms:
            continue
        terms.append(text)
    return terms[:12]


async def _has_column(connection: Any, *, table_name: str, column_name: str) -> bool:
    value = await connection.fetchval(
        """
        SELECT EXISTS (
            SELECT 1
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = $1
              AND column_name = $2
        )
        """,
        table_name,
        column_name,
    )
    return bool(value)


def _term_patterns(terms: list[str]) -> list[str]:
    return [f"%{term}%" for term in _unique_texts(terms)]


def _unique_texts(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if len(text) < 2 or text in result:
            continue
        result.append(text)
    return result[:16]


def _catalog_row_to_search_row(
    row: Any,
    *,
    query: str,
    recall_source: str = "catalog",
    catalog_query_mode: str = "catalog",
    catalog_rank_terms: list[str] | None = None,
) -> dict[str, Any]:
    data = dict(row)
    chunk_count = int(data.get("chunk_count") or 0)
    embedding_count = int(data.get("embedding_count") or 0)
    content_parts = [
        f"商品标题：{data.get('name') or ''}",
        f"类目：{data.get('category') or ''}",
        f"细分类目：{data.get('sub_category') or '未提供'}",
        f"价格：{data.get('price') if data.get('price') is not None else '未提供'}",
    ]
    description = str(data.get("description") or "").strip()
    if description:
        content_parts.append(f"描述：{description[:240]}")
    review_summary = _json_value(data.get("review_summary"))
    if isinstance(review_summary, dict):
        positive = str(review_summary.get("positive_summary") or "").strip()
        negative = str(review_summary.get("negative_summary") or "").strip()
        if positive:
            content_parts.append(f"好评摘要：{positive[:120]}")
        if negative:
            content_parts.append(f"谨慎点：{negative[:120]}")
    best_sku = _json_value(data.get("best_sku"))
    if isinstance(best_sku, dict) and best_sku.get("price") is not None:
        content_parts.append(f"规格参考：{_sku_label(best_sku)}")
    content_parts.append(f"检索词：{query}")
    return {
        "id": data["id"],
        "name": data["name"],
        "category": data["category"],
        "price": data["price"],
        "image_url": data.get("image_url"),
        "brand": data.get("brand"),
        "sub_category": data.get("sub_category"),
        "price_min": data.get("price_min"),
        "price_max": data.get("price_max"),
        "feature_tags": _json_value(data.get("feature_tags")),
        "risk_groups": _json_value(data.get("risk_groups")),
        "suitable_groups": _json_value(data.get("suitable_groups")),
        "recommend_summary": data.get("recommend_summary"),
        "best_sku": best_sku,
        "review_summary": review_summary,
        "chunk_id": None,
        "chunk_type": "catalog_fallback",
        "content": "；".join(content_parts),
        "distance": 0.35,
        "catalog_fallback": True,
        "recall_source": recall_source,
        "match_sources": [recall_source],
        "catalog_query_mode": catalog_query_mode,
        "catalog_rank_terms": catalog_rank_terms or [],
        "index_gap": chunk_count == 0 or embedding_count == 0,
        "chunk_count": chunk_count,
        "embedding_count": embedding_count,
    }


def _json_value(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _sku_label(sku: dict[str, Any]) -> str:
    properties = _json_value(sku.get("properties"))
    prop_text = ""
    if isinstance(properties, dict):
        prop_text = " ".join(str(value) for value in properties.values() if value)
    price = sku.get("price")
    unit_price = sku.get("unit_price")
    positioning = str(sku.get("sku_positioning") or "").strip()
    parts = [part for part in [prop_text, f"{price}元" if price is not None else "", positioning] if part]
    if unit_price is not None:
        parts.append(f"单位价{unit_price}")
    return "，".join(parts)


def _content_hash(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def _vector_literal(values: list[float]) -> str:
    return "[" + ",".join(str(float(value)) for value in values) + "]"


def _vector_cast() -> str:
    vector_type = get_settings().embedding_vector_type.lower()
    if vector_type not in {"halfvec", "vector"}:
        raise ValueError(f"Unsupported embedding vector type: {vector_type}")
    return vector_type


def _vector_opclass() -> str:
    vector_type = _vector_cast()
    if vector_type == "vector":
        return "vector_cosine_ops"
    return "halfvec_cosine_ops"


__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]
