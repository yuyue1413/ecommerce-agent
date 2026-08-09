import re
from typing import Any


SESSION_KEYS = {
    "intent",
    "query",
    "category",
    "min_price",
    "max_price",
    "excluded_terms",
    "preferences",
    "compare_refs",
    "cart_refs",
    "context_items",
    "last_product_cards",
    "last_compare_table",
    "last_cart_action",
}


def scope_previous_state_for_message(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    has_clarification_answer: bool = False,
) -> dict[str, Any]:
    previous_state = previous_state or {}
    if not previous_state:
        return {}
    if has_clarification_answer:
        return _only_session_keys(previous_state)

    current_need = extract_need_key(message)
    previous_need = extract_need_key(str(previous_state.get("query") or ""))
    keep_constraints = bool(
        current_need
        and previous_need
        and (current_need == previous_need or current_need in previous_need or previous_need in current_need)
    )

    scoped = {
        key: value
        for key, value in previous_state.items()
        if key in {"context_items", "last_product_cards", "last_compare_table", "last_cart_action"}
    }
    if keep_constraints:
        for key in [
            "intent",
            "query",
            "category",
            "min_price",
            "max_price",
            "excluded_terms",
            "preferences",
            "effective_constraints",
        ]:
            if key in previous_state:
                scoped[key] = previous_state[key]
        scoped["constraint_scope"] = {
            "mode": "same_task",
            "need_key": current_need,
            "inherited": True,
        }
    else:
        scoped["constraint_scope"] = {
            "mode": "new_task",
            "need_key": current_need,
            "previous_need_key": previous_need,
            "inherited": False,
        }
    return scoped


def extract_need_key(message: str) -> str:
    text = message.strip()
    if not text:
        return ""
    text = re.sub(r"[，。！？、,.!?;；:：\n\r\t]", " ", text)
    for word in [
        "给我",
        "帮我",
        "请",
        "推荐",
        "介绍",
        "几款",
        "一些",
        "一款",
        "一个",
        "商品",
        "产品",
        "想买",
        "买",
        "看看",
        "适合",
        "预算",
        "以内",
        "以下",
        "以上",
        "元",
    ]:
        text = text.replace(word, " ")
    text = re.sub(r"\d+(?:\.\d+)?", " ", text)
    parts = [part.strip() for part in text.split() if _looks_like_need(part.strip())]
    return parts[0] if parts else ""


def _only_session_keys(previous_state: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in previous_state.items() if key in SESSION_KEYS}


def _looks_like_need(value: str) -> bool:
    if len(value) < 2 or len(value) > 12:
        return False
    if value in {"衣服", "商品", "产品", "推荐", "预算", "性价比"}:
        return False
    return any("\u4e00" <= char <= "\u9fff" for char in value)
