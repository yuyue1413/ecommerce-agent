from __future__ import annotations

from typing import Any


DOMAIN_BEAUTY = "beauty_skincare"
DOMAIN_APPAREL = "apparel"
DOMAIN_ELECTRONICS = "electronics"
DOMAIN_GENERAL = "general"

# Broad category families only. Keep this as taxonomy, not product-specific recommendation logic.
_DOMAIN_CATEGORY_MARKERS = {
    DOMAIN_BEAUTY: (
        "护肤",
        "美妆",
        "彩妆",
        "洁面",
        "洗面奶",
        "面霜",
        "乳液",
        "精华",
        "眼霜",
        "爽肤水",
        "防晒",
        "面部",
        "身体",
        "洗护",
    ),
    DOMAIN_APPAREL: (
        "服装",
        "服饰",
        "穿搭",
        "上衣",
        "裤",
        "裙",
        "短袖",
        "衬衫",
        "连衣裙",
        "T恤",
        "外套",
        "鞋",
        "袖",
        "内搭",
        "通勤",
    ),
    DOMAIN_ELECTRONICS: (
        "手机",
        "数码",
        "电脑",
        "耳机",
        "相机",
        "平板",
        "家电",
        "充电",
        "续航",
        "快充",
        "性能",
    ),
}

_DOMAIN_BOOST_TERMS = {
    DOMAIN_BEAUTY: (
        "保湿",
        "补水",
        "清爽",
        "控油",
        "温和",
        "修护",
        "防晒",
        "低刺激",
        "不油腻",
    ),
    DOMAIN_APPAREL: (
        "透气",
        "轻薄",
        "短袖",
        "保暖",
        "防晒",
        "夏季",
        "冬季",
        "通勤",
        "休闲",
    ),
    DOMAIN_ELECTRONICS: (
        "轻薄",
        "续航",
        "快充",
        "性能",
        "便携",
        "清晰",
        "静音",
        "性价比",
        "拍照",
    ),
}


def infer_recommendation_domain(
    *,
    category: str | None = None,
    query: str | None = None,
    user_need_terms: list[Any] | None = None,
    text: str | None = None,
) -> str:
    haystack = " ".join(
        str(item or "")
        for item in [
            category,
            query,
            text,
            *[str(term or "") for term in (user_need_terms or [])],
        ]
    )
    for domain, markers in _DOMAIN_CATEGORY_MARKERS.items():
        if any(marker in haystack for marker in markers):
            return domain
    return DOMAIN_GENERAL


def infer_preference_domains(*, key: str, value: dict[str, Any]) -> list[str]:
    explicit = value.get("domain_tags") or value.get("domains") or []
    if isinstance(explicit, list) and explicit:
        return _unique([str(item) for item in explicit if str(item).strip()])

    categories = value.get("applies_to_categories") or []
    if isinstance(categories, list) and categories:
        inferred = infer_recommendation_domain(text=" ".join(map(str, categories)))
        if inferred != DOMAIN_GENERAL:
            return [inferred]

    inferred = _infer_legacy_preference_domain(key=key, value=value)
    return [inferred] if inferred != DOMAIN_GENERAL else []


def domains_match(current_domain: str, preference_domains: list[str]) -> bool:
    if not preference_domains:
        return False
    return DOMAIN_GENERAL in preference_domains or current_domain in preference_domains


def filter_terms_for_domain(terms: list[Any], domain: str) -> tuple[list[str], list[str]]:
    if domain == DOMAIN_GENERAL:
        return [], _unique([str(value).strip() for value in terms if str(value).strip()])

    allowed = set(_DOMAIN_BOOST_TERMS.get(domain, ()))
    applied: list[str] = []
    dropped: list[str] = []
    for value in terms:
        term = str(value or "").strip()
        if not term:
            continue
        if term in allowed:
            applied.append(term)
        else:
            dropped.append(term)
    return _unique(applied), _unique(dropped)


def current_domain_from_analysis(analysis: dict[str, Any], rewrite: dict[str, Any] | None = None) -> str:
    rewrite = rewrite or analysis.get("search_rewrite") or {}
    return infer_recommendation_domain(
        category=analysis.get("category") or rewrite.get("category"),
        query=analysis.get("query") or rewrite.get("search_query"),
        user_need_terms=rewrite.get("user_need_terms") or [],
    )


def _infer_legacy_preference_domain(*, key: str, value: dict[str, Any]) -> str:
    key_text = str(key or "")
    combined = " ".join(
        str(item or "") for item in [key_text, value.get("type"), value.get("value"), value.get("label")]
    )
    if any(term in combined for term in ("肤质", "油皮", "干皮", "混油", "酒精", "香精", "成分")):
        return DOMAIN_BEAUTY
    if any(term in combined for term in ("衣", "领", "袖", "裙", "裤", "鞋", "穿搭")):
        return DOMAIN_APPAREL
    if any(term in combined for term in ("手机", "数码", "电脑", "耳机", "续航", "快充")):
        return DOMAIN_ELECTRONICS
    return DOMAIN_GENERAL


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result
