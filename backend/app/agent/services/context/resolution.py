from __future__ import annotations

from decimal import Decimal, InvalidOperation
import re
from typing import Any


_ORDINAL_PATTERN = re.compile(r"(?:第\s*)?([一二三四五六七八九十两0-9]+)\s*(?:个|款|件|条|只|双|台|部|项)?")
_PRICE_PATTERN = re.compile(r"(\d+(?:\.\d+)?)\s*(?:元|块|块钱|￥|¥)?\s*的")
_ORDINALS = {
    "一": 1,
    "二": 2,
    "两": 2,
    "三": 3,
    "四": 4,
    "五": 5,
    "六": 6,
    "七": 7,
    "八": 8,
    "九": 9,
    "十": 10,
}


def build_context_items(
    cards: list[dict[str, Any]],
    *,
    source: str = "cards",
    message_id: str | None = None,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for index, card in enumerate(cards, start=1):
        product_id = str(card.get("product_id") or card.get("productId") or "").strip()
        name = str(card.get("name") or "").strip()
        if not product_id or not name:
            continue
        items.append(
            {
                "index": index,
                "rank": index,
                "product_id": product_id,
                "name": name,
                "price": card.get("price"),
                "image_url": card.get("image_url") or card.get("imageUrl"),
                "reason": card.get("reason"),
                "source": source,
                "message_id": message_id,
            }
        )
    return items


def resolve_context_product_ids(
    refs: list[dict[str, Any]] | None,
    current_state: dict[str, Any],
    *,
    limit: int | None = None,
) -> list[str]:
    context_items = _context_items(current_state)
    if not context_items:
        return []

    resolved: list[str] = []
    for ref in refs or []:
        for product_id in _resolve_one_ref(ref, context_items):
            if product_id not in resolved:
                resolved.append(product_id)
            if limit is not None and len(resolved) >= limit:
                return resolved
    return resolved


def resolve_single_context_product_id(
    refs: list[dict[str, Any]] | None,
    current_state: dict[str, Any],
) -> str | None:
    product_ids = resolve_context_product_ids(refs, current_state, limit=2)
    return product_ids[0] if len(product_ids) == 1 else None


def refs_from_text(text: str) -> list[dict[str, Any]]:
    message = str(text or "")
    refs: list[dict[str, Any]] = []
    seen_ranks: set[int] = set()
    ranks = _ranks_from_text(message)
    prices = _prices_from_text(message)
    for rank in ranks:
        if rank not in seen_ranks:
            refs.append({"type": "rank", "rank": rank})
            seen_ranks.add(rank)
    for price in prices:
        refs.append({"type": "price", "value": str(price)})
    if not ranks and not prices and _mentions_current_item(message):
        refs.append({"type": "current"})
    if message.strip():
        refs.append({"type": "text", "value": message})
    return refs


def _resolve_one_ref(ref: dict[str, Any], context_items: list[dict[str, Any]]) -> list[str]:
    ref_type = str(ref.get("type") or "").strip().lower()
    if ref_type == "rank":
        return _match_rank(ref.get("rank"), context_items)
    if ref_type == "current":
        first_item = context_items[0] if context_items else None
        product_id = _product_id(first_item)
        return [product_id] if product_id else []
    if ref_type == "product_id":
        product_id = str(ref.get("value") or ref.get("product_id") or "").strip()
        return [product_id] if product_id else []
    if ref_type == "price":
        return _match_unique_by_price(ref.get("value"), context_items)
    if ref_type in {"name", "text"}:
        value = str(ref.get("value") or ref.get("name") or "").strip()
        rank_matches = []
        for rank in _ranks_from_text(value):
            rank_matches.extend(_match_rank(rank, context_items))
        if rank_matches:
            return rank_matches
        price_matches: list[str] = []
        for price in _prices_from_text(value):
            price_matches.extend(_match_unique_by_price(price, context_items))
        if price_matches:
            return price_matches
        return _match_unique_by_name(value, context_items)
    return []


def _context_items(current_state: dict[str, Any]) -> list[dict[str, Any]]:
    raw_items = current_state.get("context_items")
    if isinstance(raw_items, list) and raw_items:
        return [item for item in raw_items if isinstance(item, dict)]
    cards = current_state.get("last_product_cards")
    if isinstance(cards, list):
        return build_context_items([card for card in cards if isinstance(card, dict)])
    return []


def _match_rank(raw_rank: Any, context_items: list[dict[str, Any]]) -> list[str]:
    rank = _rank_value(raw_rank)
    if rank is None:
        return []
    for item in context_items:
        if int(item.get("index") or item.get("rank") or 0) == rank:
            product_id = _product_id(item)
            return [product_id] if product_id else []
    if 1 <= rank <= len(context_items):
        product_id = _product_id(context_items[rank - 1])
        return [product_id] if product_id else []
    return []


def _match_unique_by_price(raw_price: Any, context_items: list[dict[str, Any]]) -> list[str]:
    target = _decimal(raw_price)
    if target is None:
        return []
    matches = []
    for item in context_items:
        price = _decimal(item.get("price"))
        if price is not None and abs(price - target) < Decimal("0.01"):
            product_id = _product_id(item)
            if product_id:
                matches.append(product_id)
    return matches if len(matches) == 1 else []


def _match_unique_by_name(text: str, context_items: list[dict[str, Any]]) -> list[str]:
    normalized_text = _normalize_text(text)
    if not normalized_text:
        return []
    matches = []
    for item in context_items:
        name = _normalize_text(item.get("name"))
        if not name:
            continue
        if name in normalized_text or normalized_text in name or _shares_significant_name_token(normalized_text, name):
            product_id = _product_id(item)
            if product_id:
                matches.append(product_id)
    return matches if len(matches) == 1 else []


def _shares_significant_name_token(text: str, name: str) -> bool:
    tokens = [token for token in re.split(r"[^\w\u4e00-\u9fff]+", name) if len(token) >= 2]
    return any(token in text for token in tokens)


def _ranks_from_text(text: str) -> list[int]:
    ranks: list[int] = []
    for match in _ORDINAL_PATTERN.finditer(text):
        rank = _rank_value(match.group(1))
        if rank is not None and rank not in ranks:
            ranks.append(rank)
    return ranks


def _prices_from_text(text: str) -> list[Decimal]:
    prices: list[Decimal] = []
    for match in _PRICE_PATTERN.finditer(text):
        price = _decimal(match.group(1))
        if price is not None and price not in prices:
            prices.append(price)
    return prices


def _mentions_current_item(text: str) -> bool:
    return any(token in text for token in ("这个", "这款", "那个", "那款", "当前", "刚才那个", "看着不错"))


def _rank_value(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if text.isdigit():
        return int(text)
    if text in _ORDINALS:
        return _ORDINALS[text]
    if len(text) == 2 and text[0] == "十" and text[1] in _ORDINALS:
        return 10 + int(_ORDINALS[text[1]])
    if len(text) == 2 and text[1] == "十" and text[0] in _ORDINALS:
        return int(_ORDINALS[text[0]]) * 10
    return None


def _decimal(value: Any) -> Decimal | None:
    try:
        return Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None


def _normalize_text(value: Any) -> str:
    text = str(value or "").strip().lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"(加入购物车|加购|对比|比较|看看|查看|详情|这个|这款|那个|那款|第|个|款|元|块钱|块)", "", text)
    return text


def _product_id(item: dict[str, Any] | None) -> str:
    if not isinstance(item, dict):
        return ""
    return str(item.get("product_id") or item.get("productId") or "").strip()
