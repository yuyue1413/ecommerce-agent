from __future__ import annotations

from datetime import datetime
from typing import Any

from app.agent.services.recommendation.domain import filter_terms_for_domain, infer_recommendation_domain


def build_context_recommendation_signals(
    *,
    message: str,
    context_data: dict[str, Any],
    existing_signals: dict[str, Any] | None = None,
) -> dict[str, Any]:
    query_boost_terms: list[str] = []
    explanations: list[str] = []
    tags: list[str] = []

    weather = _dict_or_empty(context_data.get("get_weather"))
    location = _dict_or_empty(context_data.get("get_location"))
    current_time = _dict_or_empty(context_data.get("get_time"))
    external = _dict_or_empty(context_data.get("external_context"))

    temperature = _float_or_none(weather.get("temperature"))
    humidity = _float_or_none(weather.get("humidity"))
    city = str(location.get("city") or weather.get("city") or "").strip()
    month = _month_from_time(current_time.get("iso_utc"))

    if temperature is not None and temperature >= 28:
        _extend_unique(query_boost_terms, ["透气", "清爽", "防晒"])
        if _looks_like_clothing(message):
            _extend_unique(query_boost_terms, ["短袖", "轻薄"])
        tags.append("hot_weather")
        explanations.append("天气较热，优先参考透气、清爽和防晒相关选择")

    if temperature is not None and temperature <= 8:
        _extend_unique(query_boost_terms, ["保暖", "抗寒"])
        if _looks_like_clothing(message):
            _extend_unique(query_boost_terms, ["厚实", "冬季"])
        tags.append("cold_weather")
        explanations.append("气温较低，优先参考保暖和季节适配")

    if humidity is not None and humidity <= 35:
        _extend_unique(query_boost_terms, ["补水", "保湿", "滋润"])
        tags.append("dry_weather")
        explanations.append("当前湿度偏低，护肤类推荐会更偏补水保湿")

    if month in {12, 1, 2}:
        _extend_unique(query_boost_terms, ["冬季", "保暖"])
        tags.append("winter")
    elif month in {6, 7, 8}:
        _extend_unique(query_boost_terms, ["夏季", "清爽", "透气"])
        tags.append("summer")

    if _looks_like_north_city(city):
        _extend_unique(query_boost_terms, ["保湿", "防干燥"])
        tags.append("north_dry_context")
        explanations.append(f"已参考{city}偏干燥的地域场景")

    external_terms = external.get("query_boost_terms") or []
    if isinstance(external_terms, list):
        _extend_unique(query_boost_terms, [str(item) for item in external_terms])
    if external.get("summary"):
        explanations.append(str(external["summary"])[:120])

    existing = existing_signals or {}
    domain = (
        str((existing.get("memory") or {}).get("domain") or "").strip()
        if isinstance(existing.get("memory"), dict)
        else ""
    )
    if not domain:
        domain = infer_recommendation_domain(query=message)
    applied_terms, dropped_terms = filter_terms_for_domain(query_boost_terms, domain)

    merged = dict(existing)
    merged["context"] = {
        "domain": domain,
        "query_boost_terms": _unique(applied_terms),
        "applied_terms": _unique(applied_terms),
        "dropped_terms": _unique(dropped_terms),
        "explanations": _unique(explanations),
        "tags": _unique(tags),
        "source": {
            "city": city or None,
            "temperature": temperature,
            "humidity": humidity,
            "month": month,
            "external_available": bool(external and not external.get("unavailable")),
        },
    }
    return merged


def build_enhanced_search_query(base_query: str, recommendation_signals: dict[str, Any] | None) -> str:
    terms: list[str] = []
    for signal in (recommendation_signals or {}).values():
        if isinstance(signal, dict):
            for term in signal.get("query_boost_terms") or []:
                text = str(term).strip()
                if text:
                    terms.append(text)
    unique_terms = _unique(terms)
    if not unique_terms:
        return base_query
    return f"{base_query} {' '.join(unique_terms[:8])}".strip()


def summarize_recommendation_signals(recommendation_signals: dict[str, Any] | None) -> str:
    explanations: list[str] = []
    for signal in (recommendation_signals or {}).values():
        if isinstance(signal, dict):
            explanations.extend(str(item) for item in signal.get("explanations") or [])
    return "；".join(_unique(explanations))


def _looks_like_clothing(message: str) -> bool:
    return any(word in message for word in ["衣服", "穿", "外套", "衬衫", "短袖", "裤", "裙", "服饰"])


def _looks_like_north_city(city: str) -> bool:
    return any(
        marker in city for marker in ["北京", "天津", "河北", "内蒙古", "山西", "陕西", "甘肃", "宁夏", "新疆", "东北"]
    )


def _month_from_time(value: Any) -> int | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).month
    except ValueError:
        return None


def _dict_or_empty(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _float_or_none(value: Any) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _extend_unique(values: list[str], additions: list[str]) -> None:
    for item in additions:
        if item and item not in values:
            values.append(item)


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for item in values:
        text = str(item).strip()
        if text and text not in result:
            result.append(text)
    return result
