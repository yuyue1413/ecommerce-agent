from __future__ import annotations

import re
from typing import Any


DEFAULT_RECOMMENDATION_LIMIT = 3
MIN_RECOMMENDATION_LIMIT = 1
MAX_RECOMMENDATION_LIMIT = 10

_CHINESE_DIGITS = {
    "零": 0,
    "一": 1,
    "二": 2,
    "两": 2,
    "俩": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
}
_LIMIT_PATTERN = re.compile(r"(?<!\d)(\d{1,2}|[一二两俩三四五六七八九十]{1,3})\s*(?:款|个|件|种|台)")


def extract_recommendation_limit(text: str) -> int | None:
    """Extract an explicit user-requested recommendation count from Chinese text."""

    for match in _LIMIT_PATTERN.finditer(str(text or "")):
        value = _parse_count(match.group(1))
        normalized = normalize_recommendation_limit(value)
        if normalized is not None:
            return normalized
    return None


def normalize_recommendation_limit(value: Any) -> int | None:
    try:
        number = int(float(value))
    except (TypeError, ValueError):
        number = _parse_count(str(value or "").strip())
    if number is None or number < MIN_RECOMMENDATION_LIMIT:
        return None
    return min(number, MAX_RECOMMENDATION_LIMIT)


def resolve_recommendation_limit(*values: Any, default: int = DEFAULT_RECOMMENDATION_LIMIT) -> int:
    for value in values:
        normalized = normalize_recommendation_limit(value)
        if normalized is not None:
            return normalized
    return default


def search_limit_for_display(display_limit: int) -> int:
    normalized = resolve_recommendation_limit(display_limit)
    return min(max(normalized * 2, 5), MAX_RECOMMENDATION_LIMIT)


def _parse_count(value: str) -> int | None:
    text = str(value or "").strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    if text == "十":
        return 10
    if text.startswith("十"):
        tail = text[1:]
        return 10 + _CHINESE_DIGITS.get(tail, 0)
    if "十" in text:
        head, _, tail = text.partition("十")
        tens = _CHINESE_DIGITS.get(head, 1)
        ones = _CHINESE_DIGITS.get(tail, 0)
        return tens * 10 + ones
    if len(text) == 1:
        return _CHINESE_DIGITS.get(text)
    return None
