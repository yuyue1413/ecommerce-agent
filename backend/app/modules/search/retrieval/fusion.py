from __future__ import annotations

from decimal import Decimal
import json
from typing import Any


def _merge_vector_recall_rows(
    *,
    chunk_rows: list[dict[str, Any]],
    image_rows: list[dict[str, Any]],
    visual_text_rows: list[dict[str, Any]],
    top_k: int,
    image_intent: str | None,
) -> list[dict[str, Any]]:
    if not image_rows and not visual_text_rows:
        return chunk_rows
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in chunk_rows:
        product_id = str(row.get("id") or "")
        if not product_id:
            continue
        bucket = grouped.setdefault(product_id, {"text_rows": [], "visual_text_rows": [], "image_rows": []})
        bucket["text_rows"].append(row)
    for row in visual_text_rows:
        product_id = str(row.get("id") or "")
        if not product_id:
            continue
        bucket = grouped.setdefault(product_id, {"text_rows": [], "visual_text_rows": [], "image_rows": []})
        bucket["visual_text_rows"].append(row)
    for row in image_rows:
        product_id = str(row.get("id") or "")
        if not product_id:
            continue
        bucket = grouped.setdefault(product_id, {"text_rows": [], "visual_text_rows": [], "image_rows": []})
        bucket["image_rows"].append(_image_row_to_rag_row(row))

    ranked: list[tuple[float, int, str, dict[str, Any]]] = []
    weights = _fusion_weights(image_intent)
    for product_id, bucket in grouped.items():
        chunks = bucket["text_rows"]
        visual_texts = bucket["visual_text_rows"]
        images = bucket["image_rows"]
        text_score = max((_row_score(row) for row in chunks), default=0.0)
        visual_text_score = max((_row_score(row) for row in visual_texts), default=0.0)
        image_score = max((_row_score(row) for row in images), default=0.0)
        source_count = sum(score > 0 for score in [text_score, visual_text_score, image_score])
        weighted_score = (
            text_score * weights["text"] + visual_text_score * weights["visual_text"] + image_score * weights["image"]
        )
        single_source_score = max(text_score * 0.98, visual_text_score * 0.9, image_score * weights["image_only"])
        combined_score = max(weighted_score, single_source_score)
        if source_count >= 2:
            combined_score = min(1.0, combined_score + 0.06 + source_count * 0.02)
        quality_score = _quality_signal_score([*chunks, *visual_texts, *images])
        combined_score = min(1.0, combined_score + quality_score * 0.03)
        best_rank = min(
            [index for index, row in enumerate(chunk_rows) if str(row.get("id")) == product_id]
            + [
                len(chunk_rows) + index
                for index, row in enumerate(visual_text_rows)
                if str(row.get("id")) == product_id
            ]
            + [
                len(chunk_rows) + len(visual_text_rows) + index
                for index, row in enumerate(image_rows)
                if str(row.get("id")) == product_id
            ]
            or [len(chunk_rows) + len(visual_text_rows) + len(image_rows)]
        )
        bucket["fusion"] = [
            {
                "text_score": round(text_score, 4),
                "visual_text_score": round(visual_text_score, 4),
                "image_score": round(image_score, 4),
                "quality_score": round(quality_score, 4),
                "hard_filter_match": True,
                "match_sources": _match_sources(
                    text_score=text_score, visual_text_score=visual_text_score, image_score=image_score
                ),
                "image_intent": image_intent,
                "weights": weights,
            }
        ]
        ranked.append((combined_score, -best_rank, product_id, bucket))

    merged: list[dict[str, Any]] = []
    for combined_score, _, _, bucket in sorted(ranked, reverse=True)[: max(top_k * 4, top_k)]:
        fusion = bucket.get("fusion", [{}])[0]
        product_rows = sorted(
            [*bucket["text_rows"], *bucket["visual_text_rows"], *bucket["image_rows"]],
            key=lambda row: (
                row.get("chunk_type") != "product_image",
                _row_score(row),
            ),
            reverse=True,
        )
        for row in product_rows[:4]:
            merged.append(
                {
                    **row,
                    "combined_score": round(float(combined_score), 4),
                    "score_breakdown": {**(row.get("score_breakdown") or {}), "fusion": fusion},
                    "match_sources": fusion.get("match_sources") or [],
                    "text_score": fusion.get("text_score"),
                    "visual_text_score": fusion.get("visual_text_score"),
                    "image_score": fusion.get("image_score"),
                    "hard_filter_match": fusion.get("hard_filter_match"),
                    "quality_score": fusion.get("quality_score"),
                }
            )
    return merged


def _image_row_to_rag_row(row: dict[str, Any]) -> dict[str, Any]:
    image_url = str(row.get("matched_image_url") or "").strip()
    is_primary = bool(row.get("image_is_primary"))
    model = str(row.get("image_embedding_model") or "").strip()
    parts = ["Product image vector match"]
    if image_url:
        parts.append(f"image_url={image_url}")
    parts.append(f"is_primary={'true' if is_primary else 'false'}")
    if model:
        parts.append(f"embedding_model={model}")
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "price": row["price"],
        "image_url": row.get("image_url") or image_url,
        "brand": row.get("brand"),
        "sub_category": row.get("sub_category"),
        "price_min": row.get("price_min"),
        "price_max": row.get("price_max"),
        "feature_tags": row.get("feature_tags"),
        "risk_groups": row.get("risk_groups"),
        "suitable_groups": row.get("suitable_groups"),
        "recommend_summary": row.get("recommend_summary"),
        "best_sku": row.get("best_sku"),
        "review_summary": row.get("review_summary"),
        "chunk_id": f"image:{row.get('image_id')}",
        "chunk_type": "product_image",
        "content": "; ".join(parts),
        "distance": row.get("distance"),
        "matched_image_url": image_url or None,
        "image_is_primary": is_primary,
        "image_embedding_model": model or None,
        "visual_match": True,
        "recall_source": "image",
    }


def _tag_recall_rows(rows: list[dict[str, Any]], source: str) -> list[dict[str, Any]]:
    return [{**row, "recall_source": source} for row in rows]


def _visual_recall_terms(*, visual_terms: list[str] | None, visual_attributes: dict[str, Any] | None) -> list[str]:
    terms: list[Any] = [*(visual_terms or [])]
    if isinstance(visual_attributes, dict):
        for value in visual_attributes.values():
            if isinstance(value, list):
                terms.extend(value)
            else:
                terms.append(value)
    return _unique_terms(terms)[:16]


def _soft_attribute_terms(soft_attributes: dict[str, Any]) -> list[str]:
    values: list[Any] = []
    skin_type = str(soft_attributes.get("skin_type") or "").strip()
    if skin_type in {"oily", "油皮"}:
        values.extend(["油皮", "控油", "清爽", "清爽不紧绷"])
    for key, value in soft_attributes.items():
        if key == "skin_type":
            continue
        items = value if isinstance(value, list) else [value]
        for item in items:
            text = str(item or "").strip()
            if not text:
                continue
            values.extend(
                {
                    "dropper_bottle": ["滴管瓶", "滴管设计"],
                    "amber_brown": ["琥珀色瓶身", "棕色瓶身"],
                    "gold": ["金色瓶盖"],
                }.get(text, [text])
            )
    return _unique_terms(values)[:24]


def _remove_excluded_terms(values: list[Any], excluded_terms: list[Any] | None) -> list[str]:
    excludes = _unique_terms(excluded_terms or [])
    if not excludes:
        return _unique_terms(values)
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if not text:
            continue
        if any(term and (term in text or text in term) for term in excludes):
            continue
        if text not in result:
            result.append(text)
    return result


def _provider_image_ref_strategy(input_image_refs: list[str], embedding_image_refs: list[str]) -> str:
    if not input_image_refs:
        return "none"
    if embedding_image_refs and all(str(ref).startswith("data:image/") for ref in embedding_image_refs):
        return "data_url"
    if embedding_image_refs:
        return "external_url"
    return "unsupported"


def _visual_embedding_query(query: str, category: str | None, visual_terms: list[str]) -> str:
    if not visual_terms:
        return ""
    return " ".join(_unique_terms([category or "", query or "", *visual_terms])[:24]).strip()


def _normalize_image_intent(value: str | None, *, query: str) -> str | None:
    text = str(value or "").strip()
    if text in {"same_product", "similar_style", "visual_attribute"}:
        return text
    query_text = str(query or "")
    if any(term in query_text for term in ["同款", "一样", "找这款", "找这个"]):
        return "same_product"
    if any(term in query_text for term in ["类似", "相似", "风格", "款式", "搭配"]):
        return "similar_style"
    return None


def _fusion_weights(image_intent: str | None) -> dict[str, float]:
    if image_intent == "same_product":
        return {"text": 0.38, "visual_text": 0.18, "image": 0.48, "image_only": 0.98}
    if image_intent == "similar_style":
        return {"text": 0.44, "visual_text": 0.24, "image": 0.38, "image_only": 0.94}
    if image_intent == "visual_attribute":
        return {"text": 0.5, "visual_text": 0.28, "image": 0.28, "image_only": 0.88}
    return {"text": 0.56, "visual_text": 0.2, "image": 0.3, "image_only": 0.86}


def _match_sources(*, text_score: float, visual_text_score: float, image_score: float) -> list[str]:
    sources: list[str] = []
    if text_score > 0:
        sources.append("text")
    if visual_text_score > 0:
        sources.append("visual_text")
    if image_score > 0:
        sources.append("image")
    return sources


def _filter_same_product_rows(rows: list[dict[str, Any]], *, category: str | None) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for row in rows:
        if category and not _category_matches(row.get("category"), category):
            continue
        sources = {str(item) for item in row.get("match_sources") or []}
        if row.get("image_score") or row.get("visual_text_score") or row.get("visual_match"):
            filtered.append(row)
            continue
        if sources & {
            "image",
            "visual_text",
            "title_visual_terms_match",
            "description_visual_terms_match",
            "same_category_visual_fallback",
            "category_visual_match",
        }:
            filtered.append(row)
    return filtered


def _tag_same_product_catalog_rows(rows: list[dict[str, Any]], *, category: str | None) -> list[dict[str, Any]]:
    if not category:
        return []
    tagged: list[dict[str, Any]] = []
    for row in rows:
        if not _category_matches(row.get("category"), category):
            continue
        sources = _unique_terms(
            [*(row.get("match_sources") or []), "same_category_visual_fallback", "category_visual_match"]
        )
        tagged.append(
            {
                **row,
                "match_sources": sources,
                "recall_source": row.get("recall_source") or "same_category_catalog_fallback",
                "visual_match": True,
            }
        )
    return tagged


def _category_matches(value: Any, expected: str | None) -> bool:
    if not expected:
        return True
    left = str(value or "").strip()
    right = str(expected or "").strip()
    return bool(left and right and (right in left or left in right))


def _quality_signal_score(rows: list[dict[str, Any]]) -> float:
    best = 0.0
    for row in rows:
        review = _jsonish(row.get("review_summary"))
        if isinstance(review, dict):
            rating = _float(review.get("avg_rating"), default=0.0)
            count = _float(review.get("review_count"), default=0.0)
            best = max(best, min(rating / 5, 1.0) * 0.7 + min(count / 100, 1.0) * 0.3)
    return best


def _apply_hybrid_scores(
    rows: list[dict[str, Any]],
    *,
    question_type: str,
    retrieval_focus: list[str],
    effective_search_terms: list[str],
) -> list[dict[str, Any]]:
    weighted: list[dict[str, Any]] = []
    weight_profile = _chunk_weight_profile(question_type)
    for row in rows:
        chunk_type = str(row.get("chunk_type") or "")
        vector_score = _distance_to_score(row.get("distance"))
        chunk_weight = _float(row.get("weight"), default=1.0)
        type_weight = float(weight_profile.get(chunk_type, 1.0))
        metadata_score = _metadata_match_score(
            row,
            retrieval_focus=retrieval_focus,
            effective_search_terms=effective_search_terms,
            question_type=question_type,
        )
        base_score = vector_score if not row.get("catalog_fallback") else max(vector_score, 0.62)
        hybrid_score = min(1.0, base_score * chunk_weight * type_weight + metadata_score)
        weighted.append(
            {
                **row,
                "hybrid_score": round(hybrid_score, 4),
                "score_breakdown": {
                    "vector": round(base_score, 4),
                    "chunk_weight": round(chunk_weight, 4),
                    "type_weight": round(type_weight, 4),
                    "metadata": round(metadata_score, 4),
                },
            }
        )
    return _sort_rows_by_score(weighted)


def _sort_rows_by_score(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return sorted(rows, key=lambda row: (_row_score(row), -_distance(row)), reverse=True)


def _row_score(row: dict[str, Any]) -> float:
    value = row.get("combined_score", row.get("hybrid_score"))
    if value is not None:
        return _float(value)
    return _distance_to_score(row.get("distance"))


def _distance(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 1.0


def _metadata_match_score(
    row: dict[str, Any],
    *,
    retrieval_focus: list[str],
    effective_search_terms: list[str],
    question_type: str,
) -> float:
    metadata = _json_dict(row.get("source_metadata"))
    searchable = " ".join(
        str(value or "")
        for value in [
            row.get("topic"),
            row.get("sentiment"),
            row.get("brand"),
            row.get("category"),
            row.get("sub_category"),
            row.get("recommend_summary"),
            metadata.get("topic"),
            metadata.get("source"),
            " ".join(str(item) for item in metadata.get("feature_tags") or []),
            " ".join(str(item) for item in metadata.get("risk_groups") or []),
            " ".join(str(item) for item in metadata.get("positive_tags") or []),
            " ".join(str(item) for item in metadata.get("negative_tags") or []),
        ]
    )
    score = 0.0
    for term in _unique_terms([*retrieval_focus, *effective_search_terms]):
        if len(term) >= 2 and term in searchable:
            score += 0.025
    chunk_type = str(row.get("chunk_type") or "")
    sentiment = str(row.get("sentiment") or metadata.get("sentiment") or "")
    topic = str(row.get("topic") or metadata.get("topic") or "")
    if question_type == "suitability_risk":
        if chunk_type in {"official_faq", "risk_notice", "review_summary"}:
            score += 0.07
        if chunk_type == "user_review" and sentiment == "negative":
            score += 0.05
        if any(term in topic for term in ["敏感", "风险", "谨慎", "过敏", "闭口"]):
            score += 0.05
    elif question_type == "sku_value":
        if chunk_type in {"sku_guide", "official_faq"}:
            score += 0.08
        if row.get("best_sku"):
            score += 0.04
    elif question_type == "review_feedback":
        if chunk_type in {"review_summary", "user_review"}:
            score += 0.08
    elif question_type == "ingredient_effect":
        if chunk_type in {"official_faq", "marketing_description"}:
            score += 0.06
    elif question_type == "product_intro":
        if chunk_type in {"product_profile", "marketing_description"}:
            score += 0.06
    else:
        if chunk_type in {"product_profile", "review_summary", "marketing_description"}:
            score += 0.05
    return min(score, 0.22)


def _question_type(value: str | None, *, query: str, terms: list[str]) -> str:
    normalized = str(value or "").strip()
    allowed = {
        "recommendation",
        "suitability_risk",
        "sku_value",
        "review_feedback",
        "ingredient_effect",
        "product_intro",
    }
    if normalized in allowed:
        return normalized
    text = " ".join([str(query or ""), *[str(term or "") for term in terms]])
    if any(keyword in text for keyword in ["敏感肌", "闭口", "过敏", "刺痛", "泛红", "能不能用", "适合我吗", "谨慎"]):
        return "suitability_risk"
    if any(keyword in text for keyword in ["规格", "容量", "ml", "毫升", "单位价", "划算", "性价比", "哪个装"]):
        return "sku_value"
    if any(keyword in text for keyword in ["评价", "评论", "反馈", "口碑", "差评", "好评"]):
        return "review_feedback"
    if any(keyword in text for keyword in ["成分", "功效", "作用", "二裂酵母", "透明质酸"]):
        return "ingredient_effect"
    if any(keyword in text for keyword in ["是什么", "介绍一下", "卖点"]):
        return "product_intro"
    return "recommendation"


def _retrieval_focus(question_type: str, values: list[str] | None) -> list[str]:
    defaults = {
        "recommendation": ["卖点", "适合", "推荐", "口碑"],
        "suitability_risk": ["敏感肌", "风险", "谨慎", "刺痛", "泛红", "闭口", "过敏"],
        "sku_value": ["规格", "容量", "单位价", "性价比", "划算", "预算"],
        "review_feedback": ["评价", "评论", "好评", "差评", "口碑", "反馈"],
        "ingredient_effect": ["成分", "功效", "作用", "修护", "保湿"],
        "product_intro": ["商品画像", "卖点", "品牌", "类目", "适合"],
    }
    return _unique_terms([*(values or []), *defaults.get(question_type, [])])[:16]


def _chunk_weight_profile(question_type: str) -> dict[str, float]:
    base = {
        "product_profile": 1.12,
        "marketing_description": 1.0,
        "official_faq": 1.04,
        "sku_guide": 1.02,
        "review_summary": 1.08,
        "risk_notice": 1.02,
        "user_review": 0.92,
        "catalog_fallback": 0.96,
    }
    overrides = {
        "suitability_risk": {
            "official_faq": 1.22,
            "risk_notice": 1.2,
            "review_summary": 1.14,
            "user_review": 1.05,
            "marketing_description": 0.88,
        },
        "sku_value": {
            "sku_guide": 1.25,
            "official_faq": 1.12,
            "product_profile": 0.98,
            "user_review": 0.75,
        },
        "review_feedback": {
            "review_summary": 1.25,
            "user_review": 1.12,
            "official_faq": 0.9,
        },
        "ingredient_effect": {
            "official_faq": 1.22,
            "marketing_description": 1.08,
            "review_summary": 0.9,
        },
        "product_intro": {
            "product_profile": 1.24,
            "marketing_description": 1.12,
            "user_review": 0.78,
        },
    }
    return {**base, **overrides.get(question_type, {})}


def _metadata_filters(*, question_type: str, retrieval_focus: list[str]) -> dict[str, Any]:
    filters: dict[str, Any] = {"question_type": question_type}
    if retrieval_focus:
        filters["retrieval_focus"] = retrieval_focus
    if question_type == "suitability_risk":
        filters["preferred_sentiment"] = ["negative", "mixed"]
        filters["preferred_topics"] = ["敏感肌", "风险", "谨慎"]
    elif question_type == "review_feedback":
        filters["preferred_chunk_types"] = ["review_summary", "user_review"]
    elif question_type == "sku_value":
        filters["preferred_chunk_types"] = ["sku_guide", "official_faq"]
    return filters


def _structured_sku_filters(
    *,
    attributes: dict[str, Any] | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> dict[str, Any]:
    filters: dict[str, Any] = {}
    if attributes:
        filters["attributes"] = {str(key): str(value) for key, value in attributes.items() if value not in (None, "")}
    if min_price is not None:
        filters["min_price"] = str(min_price)
    if max_price is not None:
        filters["max_price"] = str(max_price)
    if filters:
        filters["source"] = "product_skus"
    return filters


def _chunk_type_counts(rows: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for row in rows:
        chunk_type = str(row.get("chunk_type") or "unknown")
        counts[chunk_type] = counts.get(chunk_type, 0) + 1
    return counts


def _hybrid_score_breakdown(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for row in _sort_rows_by_score(rows)[:8]:
        result.append(
            {
                "product_id": row.get("id"),
                "chunk_type": row.get("chunk_type"),
                "score": _row_score(row),
                "breakdown": row.get("score_breakdown") or {},
                "topic": row.get("topic"),
                "sentiment": row.get("sentiment"),
            }
        )
    return result


def _fusion_score_breakdown(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in _sort_rows_by_score(rows):
        product_id = str(row.get("id") or "")
        if not product_id or product_id in seen:
            continue
        seen.add(product_id)
        breakdown = (row.get("score_breakdown") or {}).get("fusion") or {}
        result.append(
            {
                "product_id": product_id,
                "score": _row_score(row),
                "match_sources": row.get("match_sources") or breakdown.get("match_sources") or [],
                "text_score": row.get("text_score") or breakdown.get("text_score"),
                "visual_text_score": row.get("visual_text_score") or breakdown.get("visual_text_score"),
                "image_score": row.get("image_score") or breakdown.get("image_score"),
                "image_intent": breakdown.get("image_intent"),
            }
        )
        if len(result) >= 8:
            break
    return result


def _json_dict(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


def _jsonish(value: Any) -> Any:
    if isinstance(value, str):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value
    return value


def _float(value: Any, *, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _unique_terms(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _distance_to_score(distance: Any) -> float:
    if distance is None:
        return 0.0
    try:
        return max(0.0, 1.0 - float(distance))
    except (TypeError, ValueError):
        return 0.0


__all__ = [name for name in globals() if name.startswith("_") and not name.startswith("__")]
