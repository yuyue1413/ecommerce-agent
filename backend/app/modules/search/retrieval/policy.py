from __future__ import annotations

from dataclasses import dataclass

DEFAULT_FALLBACK_ORDER = (
    "strict",
    "drop_soft",
    "expansion",
    "same_category_catalog",
    "drop_subcategory",
)

RECALL_TIER_ORDER = ("fast", "semantic", "enhanced")

RECALL_TIER_TIMEOUT_SECONDS = {
    "fast": 0.6,
    "semantic": 1.2,
    "enhanced": 1.2,
}

CATALOG_CHANNEL_TIMEOUT_SECONDS = 0.6


@dataclass(frozen=True)
class SearchPolicy:
    fallback_order: tuple[str, ...] = DEFAULT_FALLBACK_ORDER
    recall_tier_order: tuple[str, ...] = RECALL_TIER_ORDER
    allow_price_relaxation: bool = False


DEFAULT_SEARCH_POLICY = SearchPolicy()
