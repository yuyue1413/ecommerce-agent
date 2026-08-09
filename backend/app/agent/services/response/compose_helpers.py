import json
from typing import Any

from app.agent.graph.state import AgentGraphState
from app.agent.schemas.intent import CartActionType, RouteIntent, StaticResponseType
from app.agent.services.recommendation.limits import resolve_recommendation_limit
from app.agent.services.response.style import build_adjusted_inventory_fallback
from app.agent.services.skill_loader import PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT
from app.modules.chat.schemas import ProductCard


def relaxation_clarification(no_result: dict[str, Any]) -> dict[str, Any]:
    if no_result.get("relaxations_exhausted"):
        return {"question": "", "options": [], "groups": [], "allow_custom": False}
    relaxations = no_result.get("suggested_relaxations") or []
    options = []
    for index, item in enumerate(relaxations[:3]):
        label = str(item.get("label") or "").strip()
        if not label:
            continue
        options.append(
            {
                "id": f"relax_{index + 1}",
                "option_id": f"relax_{index + 1}",
                "label": label,
                "value": label,
                "filter": item.get("filter") or {},
                "candidate_count": None,
                "custom": False,
            }
        )
    return {
        "question": "要按哪个方向放宽条件？",
        "options": [item["label"] for item in options],
        "groups": [{"id": "relaxation", "title": "放宽条件", "options": options}] if options else [],
        "allow_custom": False,
    }


def attempted_relaxation_text(values: list[Any]) -> str:
    attempted = {str(value) for value in values}
    parts: list[str] = []
    if {"min_price", "max_price"} & attempted:
        parts.append("不限制预算")
    if "excluded_terms" in attempted:
        parts.append("放宽排除条件")
    if "category" in attempted:
        parts.append("扩大到相近同类商品")
    if not parts:
        return ""
    return "，也试过" + "、".join(parts)


def cards_from_ranked_products(ranked_items: list[dict[str, Any]], *, limit: int) -> list[ProductCard]:
    cards: list[ProductCard] = []
    for item in ranked_items[:limit]:
        product = item.get("product") or {}
        product_id = str(product.get("id") or "").strip()
        name = str(product.get("name") or "").strip()
        price = product.get("price")
        if not product_id or not name or price is None:
            continue
        evidence = item.get("reason_evidence") or []
        reason = str(evidence[0] if evidence else "该商品与当前需求匹配。")
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        cards.append(
            ProductCard(
                product_id=product_id,
                name=name,
                price=float(price),
                image_url=product.get("image_url"),
                reason=reason[:120],
                average_rating=product.get("average_rating"),
                review_count=int(product.get("review_count") or 0),
                my_rating=product.get("my_rating"),
                highlights=_card_highlights(item, metadata),
                risks=_card_risks(item, metadata),
                best_sku=_card_best_sku(metadata.get("best_sku")),
                price_range=_card_price_range(metadata, fallback_price=float(price)),
                review_summary=_review_summary_text(metadata.get("review_summary")),
            )
        )
    return cards


def recommendation_block_format_prompt(product_cards: list[ProductCard], *, display_limit: int) -> str:
    products = "\n".join(
        f"{index}. product_id={card.product_id} name={card.name}"
        for index, card in enumerate(product_cards[:display_limit], start=1)
    )
    return (
        "请基于候选商品 JSON 中的真实商品事实，组织自然、简洁、有判断感的导购语言。\n"
        f"最多推荐 {display_limit} 个商品，顺序必须和候选商品列表一致；不要机械堆砌参数清单，也不要编造候选 JSON 之外的事实。\n"
        "普通推荐总长度控制在 120-180 字左右；对比、无结果或放宽条件说明可略长，但尽量不超过 220 字。\n"
        "每个商品只写 1 个最关键理由，最多 1 句；可以提及与用户需求直接相关的价格、规格、亮点、风险或评价事实。\n"
        "详细信息由客户端商品卡片展示，不要在文字里重复卡片字段。\n"
        "每个商品段落必须紧跟商品卡片占位符：\n"
        "推荐 1：商品名\n"
        "基于商品事实的简短理由。\n"
        "[[PRODUCT_CARD:商品ID]]\n"
        "商品名必须使用候选商品列表中的真实名称或简短主名称；商品ID必须逐字使用候选商品的 product_id。\n"
        "最前面最多写 1 句短开场；不要输出 JSON，不要解释占位符。\n"
        f"候选商品顺序：\n{products}"
    )


def ranked_llm_messages(
    *,
    user_message: str,
    intent: str,
    product_cards: list[ProductCard],
    ranked_items: list[dict[str, Any]],
) -> list[dict[str, str]]:
    candidates = []
    for item, card in zip(ranked_items, product_cards, strict=False):
        candidates.append(
            {
                "product_id": card.product_id,
                "name": card.name,
                "price": card.price,
                "image_url": card.image_url,
                "reason_evidence": item.get("reason_evidence") or [],
                "score_breakdown": item.get("score_breakdown") or {},
                "metadata": item.get("metadata") or {},
                "match_sources": (item.get("metadata") or {}).get("match_sources") or [],
                "text_score": (item.get("metadata") or {}).get("text_score"),
                "visual_text_score": (item.get("metadata") or {}).get("visual_text_score"),
                "image_score": (item.get("metadata") or {}).get("image_score"),
                "visual_match_summary": _visual_match_summary(item.get("metadata") or {}),
                "highlights": card.highlights,
                "risks": card.risks,
                "best_sku": card.best_sku,
                "price_range": card.price_range,
                "review_summary": card.review_summary,
                "evidence": item.get("evidence") or [],
            }
        )
    return [
        {"role": "system", "content": PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT},
        {
            "role": "user",
            "content": (
                f"用户意图：{intent}\n"
                f"用户问题：{user_message}\n"
                f"候选商品 JSON：{json.dumps(candidates, ensure_ascii=False, default=str)}\n"
                "请用自然中文生成简洁导购回复，不要输出 JSON；语言必须根据候选商品事实组织，"
                "普通推荐控制在 120-180 字左右，每个商品只写 1 个关键理由，避免长段参数堆砌。"
            ),
        },
    ]


def filter_relevant_items(rag_items: list[Any], analysis: dict[str, Any]) -> list[Any]:
    rewrite = analysis.get("search_rewrite") or {}
    terms = [term for term in rewrite.get("user_need_terms") or [] if _is_strict_relevance_term(str(term))]
    if not terms or not _terms_look_like_real_chinese(terms):
        return rag_items
    return [item for item in rag_items if _item_matches_any_term(item, terms)]


def looks_like_no_match_response(text: str) -> bool:
    return any(marker in text for marker in ["没有匹配", "无法推荐", "暂时没有找到", "没有找到"])


def looks_like_instruction_echo(text: str) -> bool:
    markers = [
        "请生成导购回复",
        "基于你的原则和事实边界",
        "请用自然中文生成简洁导购回复",
        "请基于候选商品 JSON",
        "不要输出 JSON",
        "候选商品 JSON",
        "每个商品只写 1 个关键理由",
    ]
    return any(marker in text for marker in markers)


def is_same_product_search(state: AgentGraphState) -> bool:
    rewrite = state.search_rewrite or state.analysis.get("search_rewrite") or {}
    constraints = state.effective_constraints or state.analysis.get("effective_constraints") or {}
    return (
        str(
            rewrite.get("image_intent") or constraints.get("image_intent") or state.analysis.get("image_intent") or ""
        ).strip()
        == "same_product"
    )


def same_product_has_reliable_results(ranked_items: list[dict[str, Any]]) -> bool:
    for item in ranked_items:
        metadata = item.get("metadata") or {}
        breakdown = item.get("score_breakdown") or {}
        visual_match = _number_or_zero(breakdown.get("visual_match"))
        evidence_type = _number_or_zero(breakdown.get("evidence_type"))
        sources = {str(source) for source in metadata.get("match_sources") or []}
        if (
            visual_match > 0
            or evidence_type > 0
            or sources
            & {
                "image",
                "visual_text",
                "same_category_visual_fallback",
                "category_visual_match",
            }
        ):
            return True
    return False


def same_product_no_result_text(state: AgentGraphState) -> str:
    terms = _unique_texts(
        [
            *(state.analysis.get("visual_terms") or []),
            *((state.search_rewrite or {}).get("visual_terms") or []),
        ]
    )
    if terms:
        summary = "、".join(terms[:5])
        return (
            f"我识别到图片里有{summary}等特征，但当前商品库没有找到足够匹配的同款或近似款，"
            "因此不强行推荐无关商品。你可以补充品牌、品名或包装文字，我可以继续帮你找。"
        )
    return "抱歉，我暂时无法看清您发送的图片，请重新上传或换一张试试。"


def fallback_card_response(cards: list[dict[str, Any]], search_degradation: dict[str, Any] | None = None) -> str:
    if search_degradation:
        return _card_marker_fallback_text(
            cards,
            intro=build_adjusted_inventory_fallback(cards, search_degradation),
        )
    if not cards:
        return "我先按当前条件整理了几款数据库中可用的商品，具体信息以商品卡片为准。"
    return _card_marker_fallback_text(
        cards,
        intro="我先按当前条件从商品库里整理了这几款，可以先看重点和卡片信息：",
    )


def profile_safe_card_response(cards: list[dict[str, Any]]) -> str:
    if not cards:
        return (
            "我先避开了和你情况明显不合适的款式，目前没有足够稳妥的商品可推荐。你可以换个预算、功效或品类，我再帮你筛。"
        )
    return _card_marker_fallback_text(
        cards,
        intro="我先避开了和你情况明显不合适的款式，按当前条件整理了这几款更稳妥的商品：",
    )


def compose_cache_payload(
    *,
    query: str,
    intent: str,
    product_cards: list[ProductCard],
    display_limit: int,
    signal_summary: str,
    search_degradation: dict[str, Any],
    profile: dict[str, Any],
) -> dict[str, Any]:
    return {
        "prompt_version": "shopping-compose-v4",
        "query": query,
        "intent": intent,
        "display_limit": display_limit,
        "product_cards": [card.model_dump(mode="json") for card in product_cards],
        "signal_summary": signal_summary,
        "search_degradation": search_degradation,
        "profile_terms": profile.get("profile_terms") or [],
    }


def display_limit(state: AgentGraphState) -> int:
    rewrite = state.search_rewrite or state.analysis.get("search_rewrite") or {}
    constraints = state.effective_constraints or state.analysis.get("effective_constraints") or {}
    return resolve_recommendation_limit(
        constraints.get("recommendation_limit"),
        rewrite.get("recommendation_limit"),
        state.analysis.get("recommendation_limit"),
        state.current_state.get("recommendation_limit"),
    )


def static_response_for_decision(state: AgentGraphState) -> str:
    decision = state.router_decision
    static_type = decision.static_type if decision else None
    next_route = execution_next_route(state)
    if next_route == "general":
        return general_assistant_fallback(state)
    if next_route == "blocked":
        return "我还不确定你的需求是什么，可以换个说法，或直接告诉我想找的商品、预算和偏好。"
    if static_type == StaticResponseType.IDENTITY:
        return "我是你的电商智能导购助手，可以基于商品库帮你做推荐、筛选、对比和加购。"
    if static_type == StaticResponseType.HELP:
        return (
            "你可以让我推荐商品、按预算和偏好筛选、排除不想要的条件、对比商品；登录后还可以加入购物车和保存长期偏好。"
        )
    if static_type == StaticResponseType.CHITCHAT:
        return "你好，我在。你可以告诉我想买什么，或者说出预算、用途和偏好，我会尽量帮你缩小选择。"
    if decision and decision.intent == RouteIntent.MEMORY:
        return "我已记录这条偏好，并会在后续推荐中优先参考，但不会覆盖你本轮明确提出的需求。"
    if decision and decision.intent == RouteIntent.OUT_OF_SCOPE:
        return "这个问题超出了电商导购范围。我可以继续帮你查找、筛选、对比商品。"
    return state.request.message


def execution_next_route(state: AgentGraphState) -> str:
    plan = state.analysis.get("execution_plan") if isinstance(state.analysis, dict) else {}
    if not isinstance(plan, dict):
        return ""
    return str(plan.get("next_route") or "").strip()


def general_assistant_fallback(state: AgentGraphState) -> str:
    return "这个问题不需要检索商品，我可以先给你一个简短回答。如果你想继续购物，我也可以按预算、用途和偏好帮你筛选。"


def cart_action_value(state: AgentGraphState) -> str:
    action = ((state.current_state.get("last_cart_action") or {}).get("action") if state.current_state else None) or (
        state.router_decision.cart_action.value if state.router_decision and state.router_decision.cart_action else None
    )
    if action == CartActionType.ADD.value:
        return "add"
    if action == CartActionType.REMOVE.value:
        return "remove"
    if action == CartActionType.UPDATE_QUANTITY.value:
        return "update_quantity"
    if action == CartActionType.VIEW.value:
        return "view"
    if action == CartActionType.CLEAR.value:
        return "clear"
    return str(action or "unknown")


def cart_success_text(action: str) -> str:
    if action == "view":
        return "这是你当前购物车里的商品。"
    if action == "remove":
        return "已从购物车删除对应商品。"
    if action == "update_quantity":
        return "已更新购物车商品数量。"
    if action == "clear":
        return "购物车已清空。"
    if action == "add":
        return "已加入购物车，你可以在购物车中调整数量或删除商品。"
    return "购物车操作已处理。"


def _card_highlights(item: dict[str, Any], metadata: dict[str, Any]) -> list[str]:
    values: list[Any] = []
    values.extend(metadata.get("feature_tags") or [])
    values.extend(metadata.get("suitable_groups") or [])
    for piece in item.get("evidence") or []:
        if isinstance(piece, dict):
            piece_meta = piece.get("metadata") if isinstance(piece.get("metadata"), dict) else {}
            values.extend(piece_meta.get("feature_tags") or [])
            values.extend(piece_meta.get("positive_tags") or [])
    return _short_unique(values, limit=4)


def _card_risks(item: dict[str, Any], metadata: dict[str, Any]) -> list[str]:
    values: list[Any] = []
    values.extend(metadata.get("risk_groups") or [])
    review = metadata.get("review_summary") if isinstance(metadata.get("review_summary"), dict) else {}
    values.extend(review.get("risk_groups") or [])
    for piece in item.get("evidence") or []:
        if isinstance(piece, dict):
            piece_meta = piece.get("metadata") if isinstance(piece.get("metadata"), dict) else {}
            values.extend(piece_meta.get("risk_tags") or [])
            values.extend(piece_meta.get("risk_groups") or [])
    return _short_unique(values, limit=3)


def _card_best_sku(value: Any) -> dict[str, Any] | None:
    if not isinstance(value, dict):
        return None
    result = {
        "sku_id": value.get("sku_id"),
        "properties": value.get("properties") or {},
        "price": _float_or_none(value.get("price")),
        "capacity_value": _float_or_none(value.get("capacity_value")),
        "capacity_unit": value.get("capacity_unit"),
        "unit_price": _float_or_none(value.get("unit_price")),
        "sku_positioning": value.get("sku_positioning"),
        "suitable_scene": value.get("suitable_scene"),
        "is_best_value": bool(value.get("is_best_value")),
    }
    return {key: item for key, item in result.items() if item not in (None, "", {})}


def _card_price_range(metadata: dict[str, Any], *, fallback_price: float) -> dict[str, float | None]:
    min_price = _float_or_none(metadata.get("price_min"))
    max_price = _float_or_none(metadata.get("price_max"))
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


def _short_unique(values: list[Any], *, limit: int) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
        if len(result) >= limit:
            break
    return result


def _float_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _visual_match_summary(metadata: dict[str, Any]) -> str | None:
    sources = metadata.get("match_sources") or []
    parts: list[str] = []
    if "image" in sources:
        parts.append("image vector match")
    if "visual_text" in sources:
        parts.append("visual tag text match")
    if "text" in sources:
        parts.append("text need match")
    return ", ".join(parts) if parts else None


def _item_matches_any_term(item: Any, terms: list[str]) -> bool:
    product = getattr(item, "product", None)
    evidence = getattr(item, "evidence", []) or []
    text = " ".join(
        [
            str(getattr(product, "name", "") or ""),
            str(getattr(product, "category", "") or ""),
            " ".join(str(getattr(piece, "content", "") or "") for piece in evidence[:3]),
        ]
    )
    if not any("\u4e00" <= char <= "\u9fff" for char in text):
        return True
    return any(term in text for term in terms)


def _is_strict_relevance_term(term: str) -> bool:
    if not term or len(term) < 2:
        return False
    if term in {"衣服", "服装", "穿搭", "护肤", "商品", "产品"}:
        return False
    return any("\u4e00" <= char <= "\u9fff" for char in term)


def _terms_look_like_real_chinese(terms: list[str]) -> bool:
    common_need_chars = set("衣裤裙衫袖鞋帽包肤脸面奶霜水乳机耳电脑洗护妆防晒精华")
    return any(any(char in common_need_chars for char in term) for term in terms)


def _number_or_zero(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


def _unique_texts(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _card_marker_fallback_text(cards: list[dict[str, Any]], *, intro: str) -> str:
    blocks = [intro]
    for index, card in enumerate(cards, start=1):
        product_id = str(card.get("product_id") or card.get("productId") or "").strip()
        name = str(card.get("name") or "").strip()
        reason = str(card.get("reason") or "").strip()
        if not product_id or not name:
            continue
        if not reason or reason == name:
            reason = "这款是我按当前需求从真实商品库里筛出的候选，价格和图片以卡片为准。"
        blocks.append(f"推荐 {index}：{name}\n{reason}\n[[PRODUCT_CARD:{product_id}]]")
    return "\n\n".join(blocks)
