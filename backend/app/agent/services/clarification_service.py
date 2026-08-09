from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


DIRECT_RECOMMEND_MAX_CANDIDATES = 24


class ClarificationOption(BaseModel):
    id: str
    label: str
    value: str | None = None
    custom: bool = False
    option_id: str | None = None
    filter: dict[str, Any] = Field(default_factory=dict)
    candidate_count: int | None = None


class ClarificationGroup(BaseModel):
    id: str
    title: str
    options: list[ClarificationOption] = Field(default_factory=list)


class ChoiceClarification(BaseModel):
    question: str
    options: list[str] = Field(default_factory=list)
    groups: list[ClarificationGroup] = Field(default_factory=list)
    allow_custom: bool = True
    action: str = "clarify"
    candidate_count: int | None = None
    no_result: dict[str, Any] | None = None
    facet_source: str = "fallback"

    @property
    def legacy_options(self) -> list[str]:
        if self.options:
            return self.options
        flattened: list[str] = []
        for group in self.groups:
            flattened.extend(option.label for option in group.options if not option.custom)
        return flattened[:5]


async def assess_catalog_clarification(message: str, analysis: dict | None = None) -> ChoiceClarification:
    """Decide whether to clarify, recommend directly, or return no-result relaxations."""

    analysis = analysis or {}
    facets = await _load_facets(message=message, analysis=analysis)
    if not facets:
        wants_clarify = (
            analysis.get("intent") == "clarify"
            or bool(analysis.get("clarification_groups"))
            or analysis.get("llm_enough_to_recommend") is False
        )
        if wants_clarify:
            return build_choice_clarification(message=message, analysis=analysis, max_groups=1)
        return ChoiceClarification(
            action="direct", question="", groups=[], allow_custom=False, facet_source="unavailable"
        )

    candidate_count = int(facets.get("candidate_count") or 0)
    if candidate_count <= 0 and not _has_hard_constraints(analysis):
        return ChoiceClarification(
            action="direct",
            question="",
            groups=[],
            allow_custom=False,
            candidate_count=0,
            facet_source="catalog_precheck_zero_direct",
        )

    if candidate_count <= 0:
        return ChoiceClarification(
            action="no_result",
            question="",
            groups=[],
            allow_custom=False,
            candidate_count=0,
            no_result=_build_no_result(message=message, analysis=analysis, facets=facets),
            facet_source="catalog",
        )

    if _should_direct_recommend(analysis=analysis, candidate_count=candidate_count):
        return ChoiceClarification(
            action="direct",
            question="",
            groups=[],
            allow_custom=False,
            candidate_count=candidate_count,
            facet_source="catalog",
        )

    clarification = _from_facets(message=message, analysis=analysis, facets=facets)
    if clarification is None:
        return ChoiceClarification(
            action="direct",
            question="",
            groups=[],
            allow_custom=False,
            candidate_count=candidate_count,
            facet_source="catalog",
        )
    return clarification


async def build_catalog_aware_clarification(message: str, analysis: dict | None = None) -> ChoiceClarification:
    return await assess_catalog_clarification(message=message, analysis=analysis)


def build_choice_clarification(
    message: str,
    analysis: dict | None = None,
    *,
    max_groups: int | None = None,
) -> ChoiceClarification:
    analysis = analysis or {}
    dynamic = _from_analysis(analysis, max_groups=max_groups)
    if dynamic is not None:
        return dynamic
    return _generic_fallback(message=message, analysis=analysis)


def combine_clarification_answer(answer: dict[str, Any] | None) -> str:
    if not answer:
        return ""
    selected_values: list[str] = []
    for item in answer.get("answers") or []:
        if not isinstance(item, dict):
            continue
        value = str(item.get("value") or item.get("custom_value") or "").strip()
        if not value:
            filter_data = item.get("filter") if isinstance(item.get("filter"), dict) else {}
            value = _filter_summary(filter_data)
        if value:
            selected_values.append(value)
    return "; ".join(selected_values)


def extract_clarification_filters(answer: dict[str, Any] | None) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    if not answer:
        return merged
    for item in answer.get("answers") or []:
        if not isinstance(item, dict):
            continue
        filter_data = item.get("filter")
        if not isinstance(filter_data, dict):
            continue
        for key, value in filter_data.items():
            if value is not None and value != "":
                merged[key] = value
    return merged


async def _load_facets(*, message: str, analysis: dict[str, Any]) -> dict[str, Any] | None:
    try:
        from app.modules.catalog.product_repository import fetch_product_facets

        rewrite = analysis.get("search_rewrite") if isinstance(analysis.get("search_rewrite"), dict) else {}
        effective = (
            analysis.get("effective_constraints") if isinstance(analysis.get("effective_constraints"), dict) else {}
        )
        query = str(
            effective.get("query")
            or rewrite.get("search_query")
            or analysis.get("query")
            or analysis.get("category")
            or _extract_category_hint(message)
            or message
        ).strip()
        return await fetch_product_facets(
            query=query or message,
            category=effective.get("category") or rewrite.get("category") or analysis.get("category"),
            min_price=_decimal_or_none(
                effective.get("min_price")
                if effective.get("min_price") is not None
                else analysis.get("min_price")
                if analysis.get("min_price") is not None
                else rewrite.get("min_price")
            ),
            max_price=_decimal_or_none(
                effective.get("max_price")
                if effective.get("max_price") is not None
                else analysis.get("max_price")
                if analysis.get("max_price") is not None
                else rewrite.get("max_price")
            ),
            excluded_terms=effective.get("excluded_terms")
            or rewrite.get("excluded_terms")
            or analysis.get("excluded_terms")
            or [],
            brand=effective.get("brand") or rewrite.get("brand") or analysis.get("brand"),
            attributes=effective.get("attributes") or rewrite.get("attributes") or analysis.get("attributes") or {},
        )
    except Exception:
        return None


def _should_direct_recommend(*, analysis: dict[str, Any], candidate_count: int) -> bool:
    if candidate_count <= DIRECT_RECOMMEND_MAX_CANDIDATES:
        return True
    if analysis.get("llm_enough_to_recommend") is True and _has_specific_constraint(analysis):
        return True
    return False


def _has_specific_constraint(analysis: dict[str, Any]) -> bool:
    return any(
        analysis.get(key) not in (None, "", [])
        for key in ["min_price", "max_price", "brand", "excluded_terms", "preferences", "attributes"]
    )


def _has_hard_constraints(analysis: dict[str, Any]) -> bool:
    rewrite = analysis.get("search_rewrite") if isinstance(analysis.get("search_rewrite"), dict) else {}
    effective = analysis.get("effective_constraints") if isinstance(analysis.get("effective_constraints"), dict) else {}
    if any(analysis.get(key) not in (None, "", []) for key in ["min_price", "max_price", "brand", "excluded_terms"]):
        return True
    if any(rewrite.get(key) not in (None, "", []) for key in ["min_price", "max_price", "brand", "excluded_terms"]):
        return True
    if any(effective.get(key) not in (None, "", []) for key in ["min_price", "max_price", "brand", "excluded_terms"]):
        return True
    if analysis.get("attributes") or rewrite.get("attributes") or effective.get("attributes"):
        return True
    clarification_filter = analysis.get("clarification_filter")
    return isinstance(clarification_filter, dict) and any(
        value not in (None, "", []) for value in clarification_filter.values()
    )


def _from_facets(*, message: str, analysis: dict[str, Any], facets: dict[str, Any]) -> ChoiceClarification | None:
    candidate_count = int(facets.get("candidate_count") or 0)
    group = _best_group(facets=facets, analysis=analysis)
    if group is None:
        return None
    group.options.append(
        ClarificationOption(
            id="no_limit",
            option_id=f"{group.id}_no_limit",
            label="先随便看看 / 暂不限制",
            value="暂不限制",
            filter={},
            candidate_count=candidate_count,
        )
    )
    category = str(analysis.get("category") or _extract_category_hint(message) or "商品").strip() or "商品"
    return ChoiceClarification(
        question=f"商品库里可选的{category}比较多，我先问一个最影响推荐质量的问题。",
        groups=[group],
        allow_custom=False,
        action="clarify",
        candidate_count=candidate_count,
        facet_source="catalog",
    )


def _best_group(*, facets: dict[str, Any], analysis: dict[str, Any]) -> ClarificationGroup | None:
    if analysis.get("min_price") is None and analysis.get("max_price") is None:
        price_group = _price_group(facets)
        if price_group is not None:
            return price_group
    sub_category_group = _count_group(
        group_id="sub_category",
        title="细分类目",
        values=facets.get("sub_categories") or [],
        filter_key="sub_category",
    )
    if sub_category_group is not None:
        return sub_category_group
    brand_group = _count_group(
        group_id="brand",
        title="品牌",
        values=facets.get("brands") or [],
        filter_key="brand",
    )
    if brand_group is not None:
        return brand_group
    return _attribute_group(facets)


def _price_group(facets: dict[str, Any]) -> ClarificationGroup | None:
    buckets = (facets.get("price") or {}).get("buckets") or []
    options: list[ClarificationOption] = []
    for index, bucket in enumerate(buckets[:3]):
        count = int(bucket.get("count") or 0)
        if count <= 0:
            continue
        min_price = bucket.get("min_price")
        max_price = bucket.get("max_price")
        label = str(bucket.get("label") or _price_label(min_price, max_price)).strip()
        option_id = f"price_{_plain_number(min_price)}_{_plain_number(max_price)}"
        filter_data = {"price_min": min_price, "price_max": max_price}
        options.append(
            ClarificationOption(
                id=f"price_{index + 1}",
                option_id=option_id,
                label=label,
                value=f"预算 {label}",
                filter=filter_data,
                candidate_count=count,
            )
        )
    if len(options) < 2:
        return None
    return ClarificationGroup(id="budget", title="预算范围", options=options)


def _count_group(
    *,
    group_id: str,
    title: str,
    values: list[dict[str, Any]],
    filter_key: str,
) -> ClarificationGroup | None:
    options: list[ClarificationOption] = []
    for index, item in enumerate(values[:3]):
        value = str(item.get("value") or "").strip()
        count = int(item.get("count") or 0)
        if not value or count <= 0:
            continue
        options.append(
            ClarificationOption(
                id=f"{group_id}_{index + 1}",
                option_id=f"{group_id}_{_safe_id(value)}",
                label=f"{value} ({count}款)",
                value=value,
                filter={filter_key: value},
                candidate_count=count,
            )
        )
    if len(options) < 2:
        return None
    return ClarificationGroup(id=group_id, title=title, options=options)


def _attribute_group(facets: dict[str, Any]) -> ClarificationGroup | None:
    attributes = facets.get("attributes") or {}
    preferred = ["功效", "成分", "规格", "肤质", "风格", "颜色", "尺码", "类型"]
    for key in [*preferred, *[str(item) for item in attributes.keys()]]:
        values = attributes.get(key)
        if not isinstance(values, list) or len(values) < 2:
            continue
        group = _count_group(
            group_id=f"attr_{_safe_id(key)}",
            title=key,
            values=values,
            filter_key=f"attribute.{key}",
        )
        if group is not None:
            return group
    return None


def _build_no_result(*, message: str, analysis: dict[str, Any], facets: dict[str, Any]) -> dict[str, Any]:
    base_facets = facets.get("unconstrained") if isinstance(facets.get("unconstrained"), dict) else {}
    price = base_facets.get("price") or facets.get("price") or {}
    min_available = price.get("min")
    failed_constraints = _failed_constraints(analysis=analysis, min_available=min_available)
    relaxations = _suggest_relaxations(analysis=analysis, min_available=min_available)
    category = str(analysis.get("category") or _extract_category_hint(message) or "商品").strip() or "商品"
    return {
        "status": "no_result",
        "category": category,
        "candidate_count": 0,
        "min_available_price": min_available,
        "failed_constraints": failed_constraints,
        "suggested_relaxations": relaxations,
    }


def _failed_constraints(*, analysis: dict[str, Any], min_available: Any) -> list[str]:
    failed: list[str] = []
    max_price = _number_or_none(analysis.get("max_price"))
    if max_price is not None and min_available is not None and float(max_price) < float(min_available):
        failed.append("budget_max")
    if analysis.get("excluded_terms"):
        failed.append("excluded_terms")
    if analysis.get("brand"):
        failed.append("brand")
    if not failed:
        failed.append("query_or_category")
    return failed


def _suggest_relaxations(*, analysis: dict[str, Any], min_available: Any) -> list[dict[str, Any]]:
    suggestions: list[dict[str, Any]] = []
    if min_available is not None:
        relaxed = _round_relax_price(float(min_available))
        suggestions.append({"label": f"放宽到 {relaxed:.0f} 元以内", "filter": {"price_max": relaxed}})
    if analysis.get("max_price") is not None:
        suggestions.append({"label": "暂不限制预算", "filter": {"price_max": None}})
    if analysis.get("excluded_terms"):
        suggestions.append({"label": "先不排除成分", "filter": {"excluded_terms": []}})
    return suggestions[:3]


def _from_analysis(analysis: dict[str, Any], *, max_groups: int | None = None) -> ChoiceClarification | None:
    raw_groups = analysis.get("clarification_groups") or []
    clarification = analysis.get("clarification")
    if not raw_groups and isinstance(clarification, dict):
        raw_groups = clarification.get("groups") or []

    groups = [_normalize_group(group) for group in raw_groups if isinstance(group, dict)]
    groups = [group for group in groups if group.options]
    if not groups:
        return None

    question = ""
    if isinstance(clarification, dict):
        question = str(clarification.get("question") or "").strip()
    if not question:
        category = str(analysis.get("category") or "商品").strip() or "商品"
        question = f"我先确认一个偏好，方便推荐更合适的{category}。"
    selected_groups = groups[:max_groups] if max_groups is not None else groups
    return ChoiceClarification(question=question, groups=selected_groups, action="clarify", facet_source="llm")


def _normalize_group(raw: dict[str, Any]) -> ClarificationGroup:
    group_id = _safe_id(str(raw.get("id") or raw.get("title") or "preference"))
    title = str(raw.get("title") or group_id).strip() or "偏好"
    options = [
        _normalize_option(option, index)
        for index, option in enumerate(raw.get("options") or [])
        if isinstance(option, dict)
    ]
    options = [option for option in options if option.label][:3]
    options.append(
        ClarificationOption(
            id="no_limit",
            option_id=f"{group_id}_no_limit",
            label="先随便看看 / 暂不限制",
            value="暂不限制",
            filter={},
        )
    )
    if not any(option.custom for option in options):
        options.append(ClarificationOption(id="custom", label="自定义", custom=True))
    return ClarificationGroup(id=group_id, title=title, options=options[:4])


def _normalize_option(raw: dict[str, Any], index: int) -> ClarificationOption:
    label = str(raw.get("label") or raw.get("value") or "").strip()
    option_id = _safe_id(str(raw.get("option_id") or raw.get("id") or label or f"option_{index + 1}"))
    value = raw.get("value")
    filter_data = raw.get("filter") if isinstance(raw.get("filter"), dict) else {}
    return ClarificationOption(
        id=option_id,
        option_id=option_id,
        label=label,
        value=str(value).strip() if value is not None and str(value).strip() else None,
        custom=bool(raw.get("custom")),
        filter=filter_data,
        candidate_count=_int_or_none(raw.get("candidate_count")),
    )


def _generic_fallback(*, message: str, analysis: dict[str, Any]) -> ChoiceClarification:
    category = str(analysis.get("category") or _extract_category_hint(message) or "商品").strip() or "商品"
    clarification = analysis.get("clarification") if isinstance(analysis.get("clarification"), dict) else {}
    question = str(clarification.get("question") or "").strip()
    return ChoiceClarification(
        question=question or f"我先确认一个关键偏好，方便推荐更合适的{category}。",
        groups=[
            ClarificationGroup(
                id="priority",
                title="更看重什么",
                options=[
                    ClarificationOption(id="value", option_id="priority_value", label="性价比", value="更看重性价比"),
                    ClarificationOption(
                        id="quality", option_id="priority_quality", label="品质体验", value="更看重品质体验"
                    ),
                    ClarificationOption(
                        id="no_limit",
                        option_id="priority_no_limit",
                        label="先随便看看 / 暂不限制",
                        value="暂不限制",
                        filter={},
                    ),
                ],
            ),
        ],
        action="clarify",
        facet_source="fallback",
    )


def _extract_category_hint(text: str) -> str | None:
    for marker in ("推荐", "想买", "买一个", "买个", "几款"):
        if marker in text:
            tail = text.split(marker, 1)[-1].strip(" ，。！？?.!")
            if 1 <= len(tail) <= 12:
                return tail
    return None


def _filter_summary(filter_data: dict[str, Any]) -> str:
    parts: list[str] = []
    if filter_data.get("price_min") is not None or filter_data.get("price_max") is not None:
        parts.append(f"预算 {_price_label(filter_data.get('price_min'), filter_data.get('price_max'))}")
    for key, label in [("brand", "品牌"), ("sub_category", "细分类目")]:
        if filter_data.get(key):
            parts.append(f"{label} {filter_data[key]}")
    for key, value in filter_data.items():
        if key.startswith("attribute.") and value:
            parts.append(f"{key.split('.', 1)[1]} {value}")
    return "; ".join(parts)


def _price_label(min_price: Any, max_price: Any) -> str:
    if min_price is not None and max_price is not None:
        return f"{float(min_price):.0f}-{float(max_price):.0f} 元"
    if max_price is not None:
        return f"{float(max_price):.0f} 元以内"
    if min_price is not None:
        return f"{float(min_price):.0f} 元以上"
    return "不限预算"


def _round_relax_price(value: float) -> float:
    if value <= 100:
        return 100
    if value <= 150:
        return 150
    if value <= 200:
        return 200
    return float(((int(value) + 99) // 100) * 100)


def _decimal_or_none(value: Any) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _number_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _plain_number(value: Any) -> str:
    number = _number_or_none(value)
    if number is None:
        return "any"
    return str(int(number)) if number.is_integer() else str(number).replace(".", "_")


def _safe_id(value: str) -> str:
    mapping = {
        "预算": "budget",
        "价格": "budget",
        "要求": "priority",
        "重点": "priority",
        "用途": "usage",
        "场景": "scenario",
        "尺码": "size",
        "风格": "style",
        "细分类目": "sub_category",
        "品牌": "brand",
        "功效": "effect",
        "成分": "ingredient",
    }
    if value in mapping:
        return mapping[value]
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in value.strip())
    return cleaned.strip("_") or "option"
