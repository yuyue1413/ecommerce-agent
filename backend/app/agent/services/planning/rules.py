from __future__ import annotations

import re
from typing import Any

from app.agent.schemas.intent import (
    CartActionType,
    CompareType,
    RouterSlots,
    UnifiedExecutionPlan,
    UnifiedImageIntent,
    UnifiedIntent,
    UnifiedMemoryMode,
    UnifiedNextRoute,
    UnifiedPlanningDecision,
    UnifiedSearchPlan,
    UnifiedSearchTool,
    UnifiedShoppingIntent,
    UnifiedStaticType,
)
from app.agent.services.context.resolution import refs_from_text
from app.agent.services.response.service import analyze_user_message
from app.agent.services.multimodal.visual_taxonomy import is_image_same_product_request
from app.modules.catalog.catalog_taxonomy import resolve_product_type


def deterministic_decision(*, message: str, previous_state: dict[str, Any]) -> UnifiedPlanningDecision:
    text = str(message or "").strip()
    refs = image_refs(previous_state)
    has_image = bool(refs)
    analysis = analyze_user_message(text, previous_state=previous_state)

    if is_image_same_product_request(text, has_image=has_image):
        if has_image:
            return UnifiedPlanningDecision(
                intent=UnifiedIntent.SHOPPING,
                shopping_intent=UnifiedShoppingIntent.SAME_PRODUCT,
                static_type=UnifiedStaticType.NONE,
                confidence=0.95,
                normalized_user_need="查找图片中的对应商品",
                search_plan=UnifiedSearchPlan(query="图片同款", recall_terms=["图片同款"], recommendation_limit=3),
                execution_plan=UnifiedExecutionPlan(
                    need_search=True,
                    search_tool=UnifiedSearchTool.SEARCH_PRODUCTS,
                    need_memory_load=False,
                    memory_mode=UnifiedMemoryMode.SKIP,
                    need_image_understand=True,
                    image_intent=UnifiedImageIntent.SAME_PRODUCT,
                    need_clarification=False,
                    next_route=UnifiedNextRoute.SHOPPING_IMAGE,
                ),
            )
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.SHOPPING,
            shopping_intent=UnifiedShoppingIntent.SAME_PRODUCT,
            confidence=0.75,
            normalized_user_need="查找图片中的对应商品",
            search_plan=UnifiedSearchPlan(query="图片同款", recall_terms=["图片同款"], recommendation_limit=3),
            execution_plan=UnifiedExecutionPlan(
                need_search=False,
                need_image_understand=False,
                image_intent=UnifiedImageIntent.NONE,
                need_clarification=True,
                clarification_question="请先上传商品图片，我再帮你找同款。",
                next_route=UnifiedNextRoute.CLARIFY,
            ),
        )

    if is_memory_action(text):
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.MEMORY,
            shopping_intent=UnifiedShoppingIntent.MEMORY_ACTION,
            confidence=0.9,
            normalized_user_need=text,
            execution_plan=UnifiedExecutionPlan(next_route=UnifiedNextRoute.MEMORY),
        )
    cart_action = cart_action_from_text(text)
    if cart_action is not None:
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.CART,
            shopping_intent=UnifiedShoppingIntent.CART_ACTION,
            confidence=0.9,
            normalized_user_need=text,
            execution_plan=UnifiedExecutionPlan(next_route=UnifiedNextRoute.CART),
        )
    if contains_compare_word(text):
        refs = refs_from_text(text)
        need_search = len(refs) < 2
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.COMPARE,
            shopping_intent=UnifiedShoppingIntent.COMPARE,
            confidence=0.85,
            normalized_user_need=text,
            search_plan=search_plan_from_analysis(text, analysis),
            execution_plan=UnifiedExecutionPlan(
                need_search=need_search,
                search_tool=UnifiedSearchTool.SEARCH_PRODUCTS if need_search else UnifiedSearchTool.NONE,
                next_route=UnifiedNextRoute.COMPARE,
            ),
        )

    static_type = static_type_for_message(text)
    if static_type != UnifiedStaticType.NONE:
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.STATIC_RESPONSE,
            static_type=static_type,
            confidence=0.85,
            normalized_user_need=text,
            execution_plan=UnifiedExecutionPlan(next_route=UnifiedNextRoute.STATIC),
        )
    if contains_out_of_scope(text):
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.OUT_OF_SCOPE,
            confidence=0.8,
            normalized_user_need=text,
            execution_plan=UnifiedExecutionPlan(next_route=UnifiedNextRoute.OUT_OF_SCOPE),
        )
    if looks_like_shopping(text):
        need_clarification = analysis.get("intent") == "clarify"
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.SHOPPING,
            shopping_intent=UnifiedShoppingIntent.RECOMMEND,
            confidence=0.75,
            normalized_user_need=text,
            search_plan=search_plan_from_analysis(text, analysis),
            execution_plan=UnifiedExecutionPlan(
                need_search=not need_clarification,
                search_tool=UnifiedSearchTool.SEARCH_PRODUCTS if not need_clarification else UnifiedSearchTool.NONE,
                need_clarification=need_clarification,
                clarification_question=(analysis.get("clarification") or {}).get("question")
                if isinstance(analysis.get("clarification"), dict)
                else None,
                next_route=UnifiedNextRoute.CLARIFY if need_clarification else UnifiedNextRoute.SHOPPING_TEXT,
            ),
        )
    if not text:
        return UnifiedPlanningDecision(
            intent=UnifiedIntent.UNKNOWN,
            confidence=0.4,
            normalized_user_need="",
            execution_plan=UnifiedExecutionPlan(next_route=UnifiedNextRoute.COMPOSE),
        )
    return UnifiedPlanningDecision(
        intent=UnifiedIntent.GENERAL_ASSISTANT,
        confidence=0.7,
        normalized_user_need=text,
        execution_plan=UnifiedExecutionPlan(next_route=UnifiedNextRoute.GENERAL),
    )


def search_plan_from_analysis(message: str, analysis: dict[str, Any]) -> UnifiedSearchPlan:
    query = str(analysis.get("query") or message).strip()
    category = analysis.get("category")
    preferences = string_list(analysis.get("preferences"))
    excluded_terms = string_list(analysis.get("excluded_terms"))
    product_type = resolve_product_type(query, category, *preferences)
    hard_constraints = []
    if analysis.get("min_price") is not None:
        hard_constraints.append(f"min_price={analysis.get('min_price')}")
    if analysis.get("max_price") is not None:
        hard_constraints.append(f"max_price={analysis.get('max_price')}")
    hard_constraints.extend([f"exclude:{term}" for term in excluded_terms])
    negative_constraints = [f"exclude:{term}" for term in excluded_terms]
    if product_type:
        category = category or product_type.get("category")
        hard_constraints.append(f"core_product_type:{product_type.get('core_product_type')}")
    non_relaxable = unique(
        [
            *hard_constraints,
            *negative_constraints,
            *([f"core_product_type:{product_type.get('core_product_type')}"] if product_type else []),
        ]
    )
    return UnifiedSearchPlan(
        query=query,
        raw_category=category,
        category=category,
        subcategory=product_type.get("subcategory") if product_type else None,
        min_price=float_or_none(analysis.get("min_price")),
        max_price=float_or_none(analysis.get("max_price")),
        preferences=preferences,
        excluded_terms=excluded_terms,
        boost_terms=preferences,
        query_expansion_terms=string_list(analysis.get("query_expansion_terms")),
        recall_terms=unique([query, category or ""]),
        core_product_type=product_type.get("core_product_type") if product_type else None,
        core_product_aliases=product_type.get("core_product_aliases") or [],
        must_match_product_type=bool(product_type.get("must_match_product_type")) if product_type else False,
        taxonomy_path=product_type.get("taxonomy_path") or [],
        blocked_product_types=product_type.get("blocked_product_types") or [],
        allowed_product_type_aliases=product_type.get("allowed_product_type_aliases") or [],
        hard_constraints=hard_constraints,
        soft_constraints=preferences,
        negative_constraints=negative_constraints,
        inferred_constraints=[f"taxonomy_path:{'/'.join(product_type.get('taxonomy_path') or [])}"]
        if product_type
        else [],
        relaxable_constraints=preferences,
        non_relaxable_constraints=non_relaxable,
        recommendation_limit=int(analysis.get("recommendation_limit") or 3),
    )


def fallback_slots(message: str, previous_state: dict[str, Any]) -> RouterSlots:
    analysis = analyze_user_message(message, previous_state=previous_state)
    return RouterSlots(
        category=analysis.get("category"),
        min_price=float_or_none(analysis.get("min_price")),
        max_price=float_or_none(analysis.get("max_price")),
        recommendation_limit=analysis.get("recommendation_limit"),
        preferences=string_list(analysis.get("preferences")),
        excluded_terms=string_list(analysis.get("excluded_terms")),
        compare_refs=[ref for ref in analysis.get("compare_refs") or [] if isinstance(ref, dict)],
        cart_refs=[ref for ref in analysis.get("cart_refs") or [] if isinstance(ref, dict)],
        cart_item_refs=[ref for ref in analysis.get("cart_refs") or [] if isinstance(ref, dict)],
        product_refs=[],
        image_refs=image_refs(previous_state),
        quantity=extract_quantity(message),
    )


def compare_type(decision: UnifiedPlanningDecision, *, slots: RouterSlots) -> CompareType | None:
    if decision.intent != UnifiedIntent.COMPARE:
        return None
    if decision.execution_plan.need_search:
        return CompareType.CATEGORY_BRANDS
    if len(slots.compare_refs) >= 2:
        return CompareType.SELECTED_ITEMS
    return CompareType.VAGUE


def cart_action(decision: UnifiedPlanningDecision, *, message: str) -> CartActionType | None:
    if decision.intent != UnifiedIntent.CART:
        return None
    return cart_action_from_text(message) or CartActionType.UNKNOWN


def analysis_intent(decision: UnifiedPlanningDecision) -> str:
    if decision.execution_plan.need_clarification:
        return "clarify"
    if decision.shopping_intent == UnifiedShoppingIntent.SAME_PRODUCT:
        return "same_product"
    if decision.shopping_intent == UnifiedShoppingIntent.DETAIL:
        return "detail"
    if decision.intent == UnifiedIntent.COMPARE:
        return "compare"
    if decision.intent == UnifiedIntent.CART:
        return "cart_action"
    if decision.intent == UnifiedIntent.MEMORY:
        return "memory_action"
    if decision.intent == UnifiedIntent.GENERAL_ASSISTANT:
        return "general_assistant"
    if decision.intent == UnifiedIntent.OUT_OF_SCOPE:
        return "out_of_scope"
    return "recommend"


def image_intent_value(value: UnifiedImageIntent) -> str | None:
    return None if value == UnifiedImageIntent.NONE else value.value


def combined_recall_terms(plan: UnifiedSearchPlan) -> list[str]:
    return unique([*plan.query_expansion_terms, *plan.recall_terms])


def image_refs(previous_state: dict[str, Any]) -> list[str]:
    return string_list(previous_state.get("image_refs"))[:3]


def refs_for_kind(message: str, kind: str, fallback: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if fallback:
        return fallback
    if kind == "compare" and contains_compare_word(message):
        return refs_from_text(message)[:2]
    if kind == "cart" and cart_action_from_text(message):
        return refs_from_text(message)[:1]
    return []


def static_type_for_message(message: str) -> UnifiedStaticType:
    if any(phrase in message for phrase in ["你是谁", "你是什么", "介绍一下你自己", "真人客服", "什么助手"]):
        return UnifiedStaticType.IDENTITY
    if any(phrase in message for phrase in ["你能做什么", "有哪些功能", "怎么使用", "如何使用", "帮我比较商品"]):
        return UnifiedStaticType.HELP
    return UnifiedStaticType.NONE


def contains_out_of_scope(message: str) -> bool:
    return any(
        word in message
        for word in [
            "写一篇论文",
            "生成代码",
            "写代码",
            "代码",
            "脚本",
            "爬虫",
            "Python",
            "python",
            "股票",
            "数学题",
            "历史故事",
        ]
    )


def looks_like_shopping(message: str) -> bool:
    if not message:
        return False
    if contains_out_of_scope(message):
        return False
    terms = [
        "推荐",
        "买",
        "想买",
        "找",
        "商品",
        "同款",
        "相似款",
        "价格",
        "预算",
        "护肤",
        "精华",
        "洗面奶",
        "饮料",
        "手机",
        "电脑",
        "耳机",
        "衣服",
        "鞋",
        "包",
        "衬衫",
        "短袖",
        "防晒",
        "面霜",
        "眼霜",
    ]
    return any(term in message for term in terms)


def contains_compare_word(message: str) -> bool:
    return any(word in message for word in ["对比", "比较", "哪个好", "哪款好", "区别", "更适合"])


def is_memory_action(message: str) -> bool:
    text = message.replace(" ", "")
    if any(word in text for word in ["记住", "帮我记", "保存偏好", "记录偏好"]):
        return True
    return any(word in text for word in ["忘记", "删除偏好", "移除偏好", "不要再记"])


def cart_action_from_text(message: str) -> CartActionType | None:
    text = message.replace(" ", "")
    if any(word in text for word in ["清空购物车", "购物车清空"]):
        return CartActionType.CLEAR
    if any(word in text for word in ["结算", "下单", "去付款"]) and "购物车" in text:
        return CartActionType.CHECKOUT_RELATED
    if any(word in text for word in ["加入购物车", "加到购物车", "放购物车", "加购", "加入购物袋"]):
        return CartActionType.ADD
    if any(word in text for word in ["买", "加入", "加"]) and re.search(
        r"(?:第)?\s*[一二三四五六七八九十两\d]+\s*(个|款|这款|这个|项)", text
    ):
        return CartActionType.ADD
    if "购物车" in text and any(word in text for word in ["删除", "删掉", "移除", "拿掉", "不要了"]):
        return CartActionType.REMOVE
    if "购物车" in text and any(
        word in text for word in ["数量", "改成", "改为", "改到", "调整", "设为", "变成", "加一", "减一"]
    ):
        return CartActionType.UPDATE_QUANTITY
    if "购物车" in text and any(word in text for word in ["查看", "看看", "显示", "打开", "我的"]):
        return CartActionType.VIEW
    return None


def extract_quantity(message: str) -> int | None:
    match = re.search(r"(?:数量)?(?:改成|改为|改到|调整为|设为|变成|到)\s*([一二三四五六七八九十两\d]+)", message)
    if not match:
        match = re.search(r"([一二三四五六七八九十两\d]+)\s*(?:件|个|份)", message)
    if not match:
        return None
    return rank_value(match.group(1))


def rank_value(value: Any) -> int | None:
    text = str(value or "").strip()
    if text.isdigit():
        return int(text)
    mapping = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    return mapping.get(text)


def float_or_none(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def string_list(value: Any) -> list[str]:
    if value in (None, "", "null", "none"):
        return []
    if isinstance(value, list):
        return unique([str(item).strip() for item in value if str(item or "").strip()])
    return [str(value).strip()] if str(value).strip() else []


def unique(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result
