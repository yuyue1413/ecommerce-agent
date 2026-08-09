from __future__ import annotations

from typing import Any

from app.agent.services.context.profile_conflict import find_profile_conflicts
from app.modules.catalog.catalog_taxonomy import constraint_terms, product_type_matches_text


def rerank_search_items(
    *,
    items: list[Any],
    search_rewrite: dict[str, Any],
    effective_constraints: dict[str, Any],
    recommendation_signals: dict[str, Any] | None,
    limit: int = 5,
) -> list[dict[str, Any]]:
    terms = [
        term
        for term in search_rewrite.get("user_need_terms") or effective_constraints.get("user_need_terms") or []
        if _is_strict_term(str(term))
    ]
    candidates = items
    if terms and _terms_look_real(terms):
        filtered = [item for item in items if _item_matches_any_term(item, terms)]
        candidates = filtered or items

    scored_all = [
        _ranked_item(
            item=item,
            index=index,
            search_rewrite=search_rewrite,
            effective_constraints=effective_constraints,
            recommendation_signals=recommendation_signals or {},
        )
        for index, item in enumerate(candidates)
    ]
    if _same_product_intent(search_rewrite, effective_constraints):
        scored_all = [
            item
            for item in scored_all
            if _same_product_candidate_allowed(
                item,
                category=effective_constraints.get("category") or search_rewrite.get("category"),
            )
        ]
    scored = [
        item for item in scored_all if not item.get("excluded_by_profile") and not item.get("excluded_by_constraints")
    ]
    scored.sort(key=lambda item: item["rank_score"], reverse=True)
    return scored[:limit]


def build_no_result_from_search(
    *,
    effective_constraints: dict[str, Any],
    search_rewrite: dict[str, Any],
    hit_count: int,
    filtered_hit_count: int,
    search_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    category = effective_constraints.get("category") or search_rewrite.get("category") or "商品"
    attempted_relaxations = _attempted_relaxations(search_metadata or {})
    failed_constraints: list[str] = []
    if hit_count > 0 and filtered_hit_count <= 0:
        failed_constraints.append("relevance")
    if effective_constraints.get("max_price") is not None:
        failed_constraints.append("budget_max")
    if effective_constraints.get("brand"):
        failed_constraints.append("brand")
    if effective_constraints.get("excluded_terms"):
        failed_constraints.append("excluded_terms")
    if not failed_constraints:
        failed_constraints.append("query_or_category")
    return {
        "status": "no_result",
        "category": category,
        "candidate_count": 0,
        "failed_constraints": failed_constraints,
        "suggested_relaxations": _suggest_relaxations(
            effective_constraints,
            attempted_relaxations,
            price_relaxation_allowed=bool((search_metadata or {}).get("price_relaxation_allowed")),
        ),
        "attempted_relaxations": sorted(attempted_relaxations),
        "relaxations_exhausted": bool({"min_price", "max_price", "excluded_terms"} & attempted_relaxations)
        and int((search_metadata or {}).get("valid_hits") or (search_metadata or {}).get("final_hits") or 0) <= 0,
    }


def _ranked_item(
    *,
    item: Any,
    index: int,
    search_rewrite: dict[str, Any],
    effective_constraints: dict[str, Any],
    recommendation_signals: dict[str, Any],
) -> dict[str, Any]:
    product = getattr(item, "product", None)
    evidence = getattr(item, "evidence", []) or []
    vector_score = float(getattr(item, "score", 0) or 0)
    hard_score = _hard_constraint_score(product, effective_constraints)
    core_product_type_score = _core_product_type_score(product, evidence, effective_constraints)
    taxonomy_path_score = _taxonomy_path_score(product, evidence, effective_constraints)
    soft_score = _soft_preference_score(product, evidence, search_rewrite, recommendation_signals)
    evidence_score = _evidence_type_score(evidence, search_rewrite)
    visual_score = _visual_match_score(getattr(item, "metadata", {}) or {}, search_rewrite)
    negative_score = _negative_constraint_score(product, evidence, effective_constraints, search_rewrite)
    attribute_score = _attribute_score(product, evidence, effective_constraints, search_rewrite)
    risk_penalty = _risk_penalty(product, evidence, effective_constraints, search_rewrite)
    profile_conflicts = find_profile_conflicts(
        product=product,
        evidence=evidence,
        recommendation_signals=recommendation_signals,
        analysis={
            "search_rewrite": search_rewrite,
            "effective_constraints": effective_constraints,
            "category": effective_constraints.get("category"),
            "query": effective_constraints.get("query"),
        },
    )
    quality_score = _quality_score(product)
    price_score = _price_fit_score(product, effective_constraints)
    profile_penalty = 1000.0 if profile_conflicts else 0.0
    hard_violation = _hard_constraint_violation(product, effective_constraints)
    constraint_penalty = 1000.0 if hard_violation or negative_score <= -1000 else 0.0
    semantic_score = round(vector_score * 60, 4)
    rank_score = (
        semantic_score
        + core_product_type_score
        + hard_score
        + taxonomy_path_score
        + soft_score
        + negative_score
        + attribute_score
        + evidence_score
        + visual_score
        + quality_score
        + price_score
        - risk_penalty
        - profile_penalty
        - constraint_penalty
        - index * 0.01
    )
    final_score = round(rank_score, 4)
    return {
        "product": _product_payload(product),
        "metadata": getattr(item, "metadata", {}) or {},
        "score": vector_score,
        "rank_score": final_score,
        "score_breakdown": {
            "core_product_type_score": core_product_type_score,
            "hard_constraint_score": hard_score,
            "soft_constraint_score": soft_score,
            "negative_constraint_score": negative_score,
            "taxonomy_path_score": taxonomy_path_score,
            "semantic_score": semantic_score,
            "attribute_score": attribute_score,
            "evidence_score": evidence_score + visual_score,
            "quality_score": quality_score + price_score,
            "risk_penalty": -risk_penalty,
            "final_score": final_score,
            "vector": semantic_score,
            "hard_constraints": hard_score,
            "soft_preferences": soft_score,
            "negative_constraints": negative_score,
            "attributes": attribute_score,
            "evidence_type": evidence_score,
            "visual_match": visual_score,
            "profile_penalty": -profile_penalty,
            "constraint_penalty": -constraint_penalty,
            "quality": quality_score,
            "price_fit": price_score,
        },
        "profile_conflicts": profile_conflicts,
        "excluded_by_profile": bool(profile_conflicts),
        "excluded_by_constraints": bool(hard_violation or negative_score <= -1000),
        "constraint_violations": hard_violation,
        "reason_evidence": _reason_evidence(product, evidence, search_rewrite),
        "evidence": [_evidence_payload(piece) for piece in evidence[:3]],
    }


def _hard_constraint_score(product: Any, constraints: dict[str, Any]) -> float:
    score = 0.0
    price = _number_or_none(getattr(product, "price", None))
    min_price = _number_or_none(constraints.get("min_price"))
    max_price = _number_or_none(constraints.get("max_price"))
    if min_price is None or (price is not None and price >= min_price):
        score += 4
    if max_price is None or (price is not None and price <= max_price):
        score += 4
    category = str(constraints.get("category") or "").strip()
    product_category = str(getattr(product, "category", "") or "")
    if category and category in product_category:
        score += 4
    return score


def _core_product_type_score(product: Any, evidence: list[Any], constraints: dict[str, Any]) -> float:
    core_type = str(constraints.get("core_product_type") or "").strip()
    if not core_type:
        return 0.0
    product_type = {
        "core_product_type": core_type,
        "core_product_aliases": constraints.get("core_product_aliases") or [],
        "taxonomy_path": constraints.get("taxonomy_path") or [],
        "allowed_product_type_aliases": constraints.get("allowed_product_type_aliases") or [],
    }
    return 12.0 if product_type_matches_text(product_type, _item_text(product, evidence)) else -1000.0


def _taxonomy_path_score(product: Any, evidence: list[Any], constraints: dict[str, Any]) -> float:
    text = _item_text(product, evidence)
    matched = [term for term in constraints.get("taxonomy_path") or [] if str(term or "").strip() and str(term) in text]
    return min(len(set(matched)) * 3.0, 6.0)


def _soft_preference_score(
    product: Any,
    evidence: list[Any],
    search_rewrite: dict[str, Any],
    recommendation_signals: dict[str, Any],
) -> float:
    text = _item_text(product, evidence)
    terms: list[str] = []
    terms.extend(str(term) for term in search_rewrite.get("boost_terms") or [])
    for signal in recommendation_signals.values():
        if isinstance(signal, dict):
            terms.extend(str(term) for term in signal.get("query_boost_terms") or [])
    matched = [term for term in terms if term and term in text]
    return min(len(set(matched)) * 2.0, 8.0)


def _quality_score(product: Any) -> float:
    rating = _number_or_none(getattr(product, "average_rating", None))
    reviews = _number_or_none(getattr(product, "review_count", None)) or 0
    score = 0.0
    if rating is not None:
        score += min(rating, 5) * 1.5
    score += min(reviews / 100, 4)
    return round(score, 4)


def _evidence_type_score(evidence: list[Any], search_rewrite: dict[str, Any]) -> float:
    question_type = str(search_rewrite.get("question_type") or "recommendation")
    preferred = {
        "recommendation": {"product_profile": 4.0, "review_summary": 3.0, "marketing_description": 2.0},
        "suitability_risk": {"official_faq": 4.0, "risk_notice": 4.0, "review_summary": 3.0, "user_review": 2.0},
        "sku_value": {"sku_guide": 5.0, "official_faq": 2.0},
        "review_feedback": {"review_summary": 5.0, "user_review": 3.0},
        "ingredient_effect": {"official_faq": 5.0, "marketing_description": 2.0},
        "product_intro": {"product_profile": 5.0, "marketing_description": 2.0},
    }.get(question_type, {})
    score = 0.0
    for piece in evidence[:3]:
        chunk_type = str(getattr(piece, "chunk_type", "") or "")
        score += preferred.get(chunk_type, 0.0)
        sentiment = str(getattr(piece, "sentiment", "") or "")
        topic = str(getattr(piece, "topic", "") or "")
        if question_type == "suitability_risk" and sentiment == "negative":
            score += 1.0
        if question_type == "suitability_risk" and any(term in topic for term in ["敏感", "风险", "谨慎"]):
            score += 1.0
    return round(min(score, 8.0), 4)


def _visual_match_score(metadata: dict[str, Any], search_rewrite: dict[str, Any]) -> float:
    if not isinstance(metadata, dict):
        return 0.0
    image_score = _number_or_none(metadata.get("image_score")) or 0.0
    visual_text_score = _number_or_none(metadata.get("visual_text_score")) or 0.0
    sources = set(str(item) for item in metadata.get("match_sources") or [])
    image_intent = str(search_rewrite.get("image_intent") or "")
    if not sources:
        return 0.0
    if image_intent == "same_product":
        score = image_score * 5.0 + visual_text_score * 2.0
        if sources & {"same_category_visual_fallback", "category_visual_match"}:
            score += 1.0
    elif image_intent == "similar_style":
        score = image_score * 3.5 + visual_text_score * 2.5
    else:
        score = image_score * 2.0 + visual_text_score * 1.5
    if {"image", "visual_text"} <= sources:
        score += 1.0
    return round(min(score, 7.0), 4)


def _same_product_intent(search_rewrite: dict[str, Any], effective_constraints: dict[str, Any]) -> bool:
    return (
        str(search_rewrite.get("image_intent") or effective_constraints.get("image_intent") or "").strip()
        == "same_product"
    )


def _same_product_candidate_allowed(item: dict[str, Any], *, category: Any) -> bool:
    product = item.get("product") or {}
    if category and not _category_matches(product.get("category"), category):
        return False
    breakdown = item.get("score_breakdown") or {}
    visual_match = _number_or_none(breakdown.get("visual_match")) or 0.0
    evidence_type = _number_or_none(breakdown.get("evidence_type")) or 0.0
    metadata = item.get("metadata") or {}
    sources = {str(value) for value in metadata.get("match_sources") or []}
    has_source_evidence = bool(
        sources
        & {
            "image",
            "visual_text",
            "title_visual_terms_match",
            "description_visual_terms_match",
            "same_category_visual_fallback",
            "category_visual_match",
        }
    )
    return visual_match > 0 or evidence_type > 0 or has_source_evidence


def _category_matches(value: Any, expected: Any) -> bool:
    left = str(value or "").strip()
    right = str(expected or "").strip()
    return bool(left and right and (right in left or left in right))


def _price_fit_score(product: Any, constraints: dict[str, Any]) -> float:
    price = _number_or_none(getattr(product, "price", None))
    max_price = _number_or_none(constraints.get("max_price"))
    if price is None or max_price is None or max_price <= 0:
        return 0.0
    if price <= max_price:
        return round(max(0.0, (max_price - price) / max_price) * 4, 4)
    return -8.0


def _hard_constraint_violation(product: Any, constraints: dict[str, Any]) -> list[str]:
    violations: list[str] = []
    price = _number_or_none(getattr(product, "price", None))
    min_price = _number_or_none(constraints.get("min_price"))
    max_price = _number_or_none(constraints.get("max_price"))
    if min_price is not None and (price is None or price < min_price):
        violations.append("min_price")
    if max_price is not None and (price is None or price > max_price):
        violations.append("max_price")
    category = str(constraints.get("category") or "").strip()
    product_category = str(getattr(product, "category", "") or "")
    if category and category not in product_category:
        violations.append("category")
    if constraints.get("must_match_product_type") and _core_product_type_score(product, [], constraints) <= -1000:
        violations.append("core_product_type")
    return violations


def _negative_constraint_score(
    product: Any,
    evidence: list[Any],
    constraints: dict[str, Any],
    search_rewrite: dict[str, Any],
) -> float:
    text = _item_text(product, evidence)
    terms = _negative_terms(constraints, search_rewrite)
    if not terms:
        return 0.0
    matched = [term for term in terms if term and _negative_term_violates(text, term)]
    if matched:
        return -1000.0
    return 4.0


def _attribute_score(
    product: Any,
    evidence: list[Any],
    constraints: dict[str, Any],
    search_rewrite: dict[str, Any],
) -> float:
    text = _item_text(product, evidence)
    terms: list[Any] = []
    terms.extend((constraints.get("attributes") or {}).keys())
    terms.extend((constraints.get("attributes") or {}).values())
    terms.extend(constraints.get("retrieval_focus") or [])
    terms.extend(search_rewrite.get("retrieval_focus") or [])
    terms.extend(search_rewrite.get("recall_terms") or [])
    matched = {str(term) for term in terms if str(term or "").strip() and str(term) in text}
    return round(min(len(matched) * 1.5, 8.0), 4)


def _risk_penalty(
    product: Any,
    evidence: list[Any],
    constraints: dict[str, Any],
    search_rewrite: dict[str, Any],
) -> float:
    text = _item_text(product, evidence)
    need_text = " ".join(
        str(value or "")
        for value in [
            constraints.get("query"),
            search_rewrite.get("search_query"),
            " ".join(constraints.get("preferences") or []),
            " ".join(search_rewrite.get("boost_terms") or []),
        ]
    )
    sensitive = any(term in need_text for term in constraint_terms("sensitive_need_terms"))
    if not sensitive:
        return 0.0
    risk_terms = constraint_terms("skin_risk_terms")
    matched = [term for term in risk_terms if term in text]
    return round(min(len(set(matched)) * 4.0, 16.0), 4)


def _negative_terms(constraints: dict[str, Any], search_rewrite: dict[str, Any]) -> list[str]:
    raw_terms: list[Any] = []
    raw_terms.extend(constraints.get("excluded_terms") or [])
    raw_terms.extend(search_rewrite.get("excluded_terms") or [])
    raw_terms.extend(constraints.get("negative_constraints") or [])
    raw_terms.extend(search_rewrite.get("negative_constraints") or [])
    result: list[str] = []
    for value in raw_terms:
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
        f"不显{term}",
        f"无{term}",
        f"未添加{term}",
        f"不添加{term}",
        f"不含有{term}",
        f"0{term}",
        f"零{term}",
    ]
    return not any(phrase in text for phrase in safe_phrases)


def _reason_evidence(product: Any, evidence: list[Any], search_rewrite: dict[str, Any]) -> list[str]:
    parts: list[str] = []
    name = str(getattr(product, "name", "") or "").strip()
    category = str(getattr(product, "category", "") or "").strip()
    price = getattr(product, "price", None)
    if name:
        parts.append(f"商品标题：{name}")
    if category:
        parts.append(f"类目：{category}")
    if price is not None:
        parts.append(f"价格：{price}")
    query = str(search_rewrite.get("search_query") or "").strip()
    if query:
        parts.append(f"匹配需求：{query}")
    for piece in evidence[:2]:
        content = str(getattr(piece, "content", "") or "").strip()
        if content:
            parts.append(content[:120])
    return parts[:5]


def _product_payload(product: Any) -> dict[str, Any]:
    if product is None:
        return {}
    if hasattr(product, "model_dump"):
        return product.model_dump(mode="json")
    return {
        "id": getattr(product, "id", None),
        "name": getattr(product, "name", None),
        "category": getattr(product, "category", None),
        "price": getattr(product, "price", None),
        "image_url": getattr(product, "image_url", None),
        "average_rating": getattr(product, "average_rating", None),
        "review_count": getattr(product, "review_count", 0),
        "my_rating": getattr(product, "my_rating", None),
    }


def _evidence_payload(piece: Any) -> dict[str, Any]:
    if hasattr(piece, "model_dump"):
        return piece.model_dump(mode="json")
    return {
        "chunk_type": getattr(piece, "chunk_type", None),
        "content": getattr(piece, "content", None),
        "score": getattr(piece, "score", None),
        "chunk_id": getattr(piece, "chunk_id", None),
        "source_table": getattr(piece, "source_table", None),
        "source_id": getattr(piece, "source_id", None),
        "topic": getattr(piece, "topic", None),
        "sentiment": getattr(piece, "sentiment", None),
        "rating": getattr(piece, "rating", None),
        "trust_level": getattr(piece, "trust_level", None),
        "metadata": getattr(piece, "metadata", None) or {},
    }


def _item_matches_any_term(item: Any, terms: list[str]) -> bool:
    return any(
        term in _item_text(getattr(item, "product", None), getattr(item, "evidence", []) or []) for term in terms
    )


def _item_text(product: Any, evidence: list[Any]) -> str:
    return " ".join(
        [
            str(getattr(product, "name", "") or ""),
            str(getattr(product, "category", "") or ""),
            " ".join(str(getattr(piece, "content", "") or "") for piece in evidence[:3]),
        ]
    )


def _is_strict_term(term: str) -> bool:
    if not term or len(term) < 2:
        return False
    if term in {"衣服", "服装", "穿搭", "护肤", "商品", "产品"}:
        return False
    return any("\u4e00" <= char <= "\u9fff" for char in term)


def _terms_look_real(terms: list[str]) -> bool:
    marker_chars = set("衣裤裙衫袖鞋帽包肤脸面奶霜水乳机耳电脑洗护防晒精华手机数码")
    return any(any(char in marker_chars for char in term) for term in terms)


def _suggest_relaxations(
    constraints: dict[str, Any],
    attempted_relaxations: set[str] | None = None,
    *,
    price_relaxation_allowed: bool = False,
) -> list[dict[str, Any]]:
    suggestions: list[dict[str, Any]] = []
    attempted = attempted_relaxations or set()
    max_price = _number_or_none(constraints.get("max_price"))
    if price_relaxation_allowed and max_price is not None and not ({"min_price", "max_price"} & attempted):
        suggestions.append({"label": f"放宽到 {max_price * 1.5:.0f} 元以内", "filter": {"price_max": max_price * 1.5}})
        suggestions.append({"label": "暂不限制预算", "filter": {"price_max": None}})
    if constraints.get("brand"):
        suggestions.append({"label": "暂不限制品牌", "filter": {"brand": None}})
    if constraints.get("excluded_terms") and "excluded_terms" not in attempted:
        suggestions.append({"label": "先不排除部分条件", "filter": {"excluded_terms": []}})
    return suggestions[:3]


def _attempted_relaxations(search_metadata: dict[str, Any]) -> set[str]:
    attempted: set[str] = set()
    degradation = (
        search_metadata.get("search_degradation") if isinstance(search_metadata.get("search_degradation"), dict) else {}
    )
    for key in degradation.get("relaxed_constraints") or []:
        attempted.add(str(key))
    for key in search_metadata.get("relaxed_constraints") or []:
        attempted.add(str(key))
    for attempt in search_metadata.get("stage_attempts") or []:
        if not isinstance(attempt, dict):
            continue
        for key in attempt.get("relaxed_constraints") or []:
            attempted.add(str(key))
    return attempted


def _number_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
