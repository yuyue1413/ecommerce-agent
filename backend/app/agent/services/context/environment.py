from __future__ import annotations

from typing import Any


def should_use_environment_context(
    *,
    message: str,
    analysis: dict[str, Any] | None = None,
    search_rewrite: dict[str, Any] | None = None,
) -> bool:
    """Return whether this turn should spend time loading environment context."""

    rewrite = search_rewrite or {}
    if isinstance(rewrite.get("needs_context"), bool):
        return bool(rewrite["needs_context"])

    analysis_data = analysis or {}
    if isinstance(analysis_data.get("needs_context"), bool):
        return bool(analysis_data["needs_context"])

    text = " ".join(
        str(value or "")
        for value in [
            message,
            analysis_data.get("query"),
            analysis_data.get("category"),
            rewrite.get("search_query"),
            rewrite.get("category"),
        ]
    )
    return _looks_contextual(text)


def needs_weather_context(message: str, client_context: dict[str, Any]) -> bool:
    if not (client_context.get("location_city") or client_context.get("location_lat") is not None):
        return False
    weather_keywords = [
        "天气",
        "气温",
        "温度",
        "下雨",
        "降温",
        "升温",
        "热",
        "冷",
        "干燥",
        "潮湿",
        "防晒",
        "保暖",
        "户外",
        "出门",
        "旅行",
        "旅游",
        "露营",
    ]
    return any(word in message for word in weather_keywords)


def _looks_contextual(text: str) -> bool:
    context_keywords = [
        "天气",
        "气温",
        "温度",
        "下雨",
        "降温",
        "升温",
        "今天",
        "明天",
        "最近",
        "本地",
        "当地",
        "出门",
        "户外",
        "旅行",
        "旅游",
        "露营",
        "通勤穿",
        "防晒",
        "保暖",
        "干燥",
        "潮湿",
    ]
    return any(keyword in text for keyword in context_keywords)
