from decimal import Decimal
import json
import re
from typing import Any

from app.agent.services.skill_loader import (
    CUSTOMER_SERVICE_STYLE_SKILL_PROMPT,
    PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT,
)
from app.agent.services.context.resolution import (
    refs_from_text,
    resolve_context_product_ids,
    resolve_single_context_product_id,
)
from app.agent.services.recommendation.limits import (
    DEFAULT_RECOMMENDATION_LIMIT,
    extract_recommendation_limit,
    resolve_recommendation_limit,
)
from app.modules.chat.schemas import ProductCard
from app.modules.search.schemas import RAGSearchItem


CLARIFICATION_OPTIONS = ["预算优先", "性价比", "品质优先", "使用场景更重要"]
CLARIFICATION_QUESTION = "你更看重预算、性价比、品质，还是具体使用场景？"
CART_ADD_CLARIFICATION_OPTIONS = ["加入第1款", "加入第2款", "重新推荐"]
CART_ADD_CLARIFICATION_QUESTION = "你想把哪一款加入购物车？可以说“第一款”，或点开商品卡片直接加入。"
UNKNOWN_VALUE = "未提供"


def analyze_user_message(message: str, previous_state: dict[str, Any] | None = None) -> dict[str, Any]:
    previous_state = previous_state or {}
    parsed_min_price, parsed_max_price = _extract_price_range(message)
    min_price = parsed_min_price if parsed_min_price is not None else _decimal_or_none(previous_state.get("min_price"))
    max_price = parsed_max_price if parsed_max_price is not None else _decimal_or_none(previous_state.get("max_price"))
    excluded_terms = _unique([*_list_or_empty(previous_state.get("excluded_terms")), *_extract_excluded_terms(message)])
    compare_refs = _extract_compare_refs(message)
    cart_refs = _extract_cart_refs(message)
    preferences = _unique([*_list_or_empty(previous_state.get("preferences")), *_extract_preferences(message)])
    recommendation_limit = resolve_recommendation_limit(
        extract_recommendation_limit(message),
        previous_state.get("recommendation_limit"),
        default=DEFAULT_RECOMMENDATION_LIMIT,
    )
    intent = _intent_for_message(
        message=message,
        min_price=min_price,
        max_price=max_price,
        excluded_terms=excluded_terms,
        compare_refs=compare_refs,
        cart_refs=cart_refs,
        preferences=preferences,
    )
    phone_clarify = False
    if (
        intent == "recommend"
        and "\u624b\u673a" in message
        and min_price is None
        and max_price is None
        and not preferences
    ):
        intent = "clarify"
        phone_clarify = True
    current_state = {
        **previous_state,
        "intent": intent,
        "query": message.strip(),
        "min_price": min_price,
        "max_price": max_price,
        "excluded_terms": excluded_terms,
        "preferences": preferences,
        "compare_refs": compare_refs,
        "cart_refs": cart_refs,
        "recommendation_limit": recommendation_limit,
    }
    clarification = None
    if phone_clarify:
        clarification = {
            "question": "你更看重预算、拍照、性能，还是续航？",
            "options": ["预算优先", "拍照", "性能", "续航"],
        }
    elif intent == "clarify":
        clarification = {"question": CLARIFICATION_QUESTION, "options": CLARIFICATION_OPTIONS}
    return {
        "intent": intent,
        "query": message.strip(),
        "min_price": min_price,
        "max_price": max_price,
        "excluded_terms": excluded_terms,
        "preferences": preferences,
        "compare_refs": compare_refs,
        "cart_refs": cart_refs,
        "recommendation_limit": recommendation_limit,
        "clarification": clarification,
        "current_state": current_state,
    }


def build_product_cards(items: list[RAGSearchItem]) -> list[ProductCard]:
    cards: list[ProductCard] = []
    for item in items[:DEFAULT_RECOMMENDATION_LIMIT]:
        evidence_text = item.evidence[0].content if item.evidence else ""
        metadata = getattr(item, "metadata", {}) or {}
        cards.append(
            ProductCard(
                product_id=item.product.id,
                name=item.product.name,
                price=item.product.price,
                image_url=item.product.image_url,
                reason=_reason_from_evidence(evidence_text),
                average_rating=item.product.average_rating,
                review_count=item.product.review_count,
                my_rating=item.product.my_rating,
                highlights=_short_unique(
                    [*(metadata.get("feature_tags") or []), *(metadata.get("suitable_groups") or [])], 4
                ),
                risks=_short_unique(metadata.get("risk_groups") or [], 3),
                best_sku=metadata.get("best_sku") if isinstance(metadata.get("best_sku"), dict) else None,
                price_range=_price_range_from_metadata(metadata, fallback_price=item.product.price),
                review_summary=_review_summary_text(metadata.get("review_summary")),
            )
        )
    return cards


def build_llm_messages(
    *,
    user_message: str,
    intent: str,
    product_cards: list[ProductCard],
    rag_items: list[RAGSearchItem],
) -> list[dict[str, str]]:
    candidates = []
    for item, card in zip(rag_items, product_cards, strict=False):
        candidates.append(
            {
                "product_id": card.product_id,
                "name": card.name,
                "price": card.price,
                "image_url": card.image_url,
                "reason": card.reason,
                "evidence": [evidence.content[:500] for evidence in item.evidence[:3]],
            }
        )

    user_prompt = (
        f"用户意图：{intent}\n"
        f"用户问题：{user_message}\n"
        f"候选商品 JSON：{json.dumps(candidates, ensure_ascii=False, default=str)}\n"
        "请基于候选商品生成导购回复，不要输出 JSON。普通推荐控制在 120-180 字左右；"
        "每个商品只写 1 个关键理由，避免长段参数堆砌。"
    )
    return [
        {"role": "system", "content": PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT},
        {"role": "system", "content": CUSTOMER_SERVICE_STYLE_SKILL_PROMPT},
        {"role": "user", "content": user_prompt},
    ]


def _short_unique(values: list[Any], limit: int) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
        if len(result) >= limit:
            break
    return result


def _price_range_from_metadata(metadata: dict[str, Any], *, fallback_price: float) -> dict[str, float | None]:
    min_price = _number_float_or_none(metadata.get("price_min"))
    max_price = _number_float_or_none(metadata.get("price_max"))
    return {
        "min": min_price if min_price is not None else fallback_price,
        "max": max_price if max_price is not None else fallback_price,
    }


def _review_summary_text(value: Any) -> str | None:
    if not isinstance(value, dict):
        return None
    positive = str(value.get("positive_summary") or "").strip()
    negative = str(value.get("negative_summary") or "").strip()
    if positive and negative:
        return f"好评：{positive[:48]}；谨慎：{negative[:48]}"
    if positive:
        return positive[:80]
    if negative:
        return f"谨慎：{negative[:72]}"
    return None


def _number_float_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def is_ambiguous_recommendation(
    message: str,
    preferences: list[str],
    min_price: Decimal | None,
    max_price: Decimal | None,
) -> bool:
    normalized = message.strip()
    if min_price is not None or max_price is not None or preferences:
        return False
    if any(term in normalized for term in ["洗面奶", "短袖", "衬衫", "手机", "防晒", "面霜", "耳机"]):
        return False
    return bool(
        re.fullmatch(r"(给我|帮我|请)?(推荐|介绍|买|想买)(几款|一些|一款|一个)?[\w\u4e00-\u9fff]{0,8}", normalized)
    )


def resolve_compare_products(compare_refs: list[dict[str, Any]], current_state: dict[str, Any]) -> list[str]:
    refs = compare_refs or refs_from_text(str(current_state.get("query") or ""))
    product_ids = resolve_context_product_ids(refs, current_state, limit=2)
    if product_ids:
        return product_ids[:2]
    direct_refs: list[str] = []
    for ref in compare_refs:
        if ref.get("type") in {"name", "product_id"}:
            value = str(ref.get("value") or ref.get("product_id") or "").strip()
            if value:
                direct_refs.append(value)
    return _unique(direct_refs)[:2]


def resolve_cart_add_product(cart_refs: list[dict[str, Any]], current_state: dict[str, Any]) -> str | None:
    refs = cart_refs or refs_from_text(str(current_state.get("query") or ""))
    product_id = resolve_single_context_product_id(refs, current_state)
    if product_id:
        return product_id
    for ref in cart_refs:
        if ref.get("type") == "product_id":
            value = str(ref.get("value") or ref.get("product_id") or "").strip()
            if value:
                return value
    return None


def build_compare_table(products: list[dict[str, Any]]) -> Any:
    from app.modules.chat.schemas import ChatCompareTableEvent

    selected = products[:2]
    columns = ["维度"] + [_text(product.get("name")) for product in selected]
    rows = [
        ["价格"] + [_price_text(product.get("price")) for product in selected],
        ["品牌"] + [_text(product.get("brand")) for product in selected],
        ["类目"] + [_text(product.get("category")) for product in selected],
        ["卖点"] + [_text(product.get("description")) for product in selected],
    ]
    conclusion = _compare_conclusion(selected)
    return ChatCompareTableEvent(columns=columns, rows=rows, conclusion=conclusion)


def _extract_price_range(message: str) -> tuple[Decimal | None, Decimal | None]:
    normalized = message.replace(" ", "")
    min_price: Decimal | None = None
    max_price: Decimal | None = None

    range_match = re.search(r"(\d+(?:\.\d+)?)(?:元|块)?(?:到|-|~|至)(\d+(?:\.\d+)?)(?:元|块)?", normalized)
    if range_match:
        return Decimal(range_match.group(1)), Decimal(range_match.group(2))

    max_match = re.search(r"(\d+(?:\.\d+)?)(?:元|块)?(?:以内|以下|之内|不超过|低于)", normalized)
    if max_match:
        max_price = Decimal(max_match.group(1))

    min_match = re.search(r"(\d+(?:\.\d+)?)(?:元|块)?(?:以上|起|不低于|高于)", normalized)
    if min_match:
        min_price = Decimal(min_match.group(1))

    return min_price, max_price


def _contains_filter_word(message: str) -> bool:
    return any(word in message for word in ["筛选", "过滤", "以内", "以下", "预算", "不超过", "价格"])


def _reason_from_evidence(evidence: str) -> str:
    if not evidence:
        return "该商品与当前需求匹配。"
    compact = " ".join(evidence.split())
    return compact[:80] + ("..." if len(compact) > 80 else "")


def _intent_for_message(
    *,
    message: str,
    min_price: Decimal | None,
    max_price: Decimal | None,
    excluded_terms: list[str],
    compare_refs: list[dict[str, Any]],
    cart_refs: list[dict[str, Any]],
    preferences: list[str],
) -> str:
    if _contains_cart_add_word(message) or _contains_action_rank_word(message):
        return "cart_add"
    if _contains_compare_word(message):
        return "compare"
    if is_ambiguous_recommendation(message, preferences, min_price, max_price):
        return "clarify"
    if min_price is not None or max_price is not None or excluded_terms or _contains_filter_word(message):
        return "filter"
    return "recommend"


def _extract_excluded_terms(message: str) -> list[str]:
    terms: list[str] = []
    patterns = [
        r"(?:不要|不考虑|排除|除了)(?:含|包含|带有)?([^，。？！、\s]+)",
        r"不含([^，。？！、\s]+)",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, message):
            term = _clean_excluded_term(match.group(1))
            if term:
                terms.append(term)
    return _unique(terms)


def _clean_excluded_term(term: str) -> str:
    cleaned = term.strip()
    cleaned = re.sub(r"^(含|包含|带有)", "", cleaned)
    cleaned = re.sub(r"(的|商品|产品|款)$", "", cleaned)
    return cleaned.strip()


def _extract_preferences(message: str) -> list[str]:
    keywords = ["拍照", "续航", "性能", "性价比", "油皮", "敏感肌", "保湿", "轻薄", "透气", "通勤", "游戏"]
    return [keyword for keyword in keywords if keyword in message]


def _contains_compare_word(message: str) -> bool:
    return any(word in message for word in ["对比", "比较", "哪个好", "哪款好", "区别"])


def _contains_cart_add_word(message: str) -> bool:
    return any(word in message for word in ["加入购物车", "加到购物车", "放购物车", "加购", "加入购物袋"])


def _contains_action_rank_word(message: str) -> bool:
    return any(word in message for word in ["买", "加入", "加"]) and bool(
        re.search(r"(?:第)?\s*[一二三四五六七八九十\d]+\s*(个|款|这款|这个)", message)
    )


def _extract_cart_refs(message: str) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    for match in re.finditer(r"(?:第)?\s*([一二三四五六七八九十两\d]+)\s*(?:个|款|件|项)", message):
        rank = _rank_value(match.group(1))
        if rank:
            refs.append({"type": "rank", "rank": rank})
    if any(word in message for word in ["这个", "这款", "当前这款"]):
        refs.append({"type": "current"})
    return refs[:1]


def _extract_compare_refs(message: str) -> list[dict[str, Any]]:
    refs: list[dict[str, Any]] = []
    for match in re.finditer(r"第\s*([一二三四五六七八九十\d]+)\s*个?", message):
        rank = _rank_value(match.group(1))
        if rank:
            refs.append({"type": "rank", "rank": rank})
    if refs:
        return refs[:2]

    if _contains_compare_word(message):
        parts = re.split(r"(?:和|跟|与|、|,|，|对比|比较|哪个好|哪款好|区别)", message)
        for part in parts:
            name = part.strip()
            if len(name) >= 2 and name not in {"对比", "比较"}:
                refs.append({"type": "name", "value": name})
    return refs[:2]


def _rank_value(value: str) -> int | None:
    if value.isdigit():
        return int(value)
    mapping = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    return mapping.get(value)


def _unique(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value).strip()
        if text and text not in result:
            result.append(text)
    return result


def _list_or_empty(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(item) for item in value if str(item).strip()]


def _decimal_or_none(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _text(value: Any) -> str:
    if value is None:
        return UNKNOWN_VALUE
    text = str(value).strip()
    return text if text else UNKNOWN_VALUE


def _price_text(value: Any) -> str:
    if value is None:
        return UNKNOWN_VALUE
    return f"{float(value):.0f} 元"


def _compare_conclusion(products: list[dict[str, Any]]) -> str:
    if len(products) < 2:
        return "可对比商品不足，暂时无法给出明确购买建议。"
    first, second = products[0], products[1]
    first_price = first.get("price")
    second_price = second.get("price")
    if first_price is not None and second_price is not None:
        cheaper = first if float(first_price) <= float(second_price) else second
        other = second if cheaper is first else first
        return f"如果你更看重预算，优先看{_text(cheaper.get('name'))}；如果更看重其他卖点，再结合{_text(other.get('name'))}的详情判断。"
    return f"建议优先查看{_text(first.get('name'))}和{_text(second.get('name'))}的已提供字段；缺失信息不做确定性判断。"
