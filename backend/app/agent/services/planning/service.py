from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import json
import logging
import asyncio
from time import perf_counter
from typing import Any

from app.agent.schemas.intent import (
    CompareType,
    RouteIntent,
    RouterDecision,
    RouterSlots,
    ShoppingIntent,
    StaticResponseType,
    UnifiedImageIntent,
    UnifiedIntent,
    UnifiedMemoryMode,
    UnifiedNextRoute,
    UnifiedPlanningDecision,
    UnifiedSearchTool,
    UnifiedShoppingIntent,
    UnifiedStaticType,
)
from app.agent.services.context.resolution import refs_from_text
from app.agent.services.hot_query_cache import get_cached_planning_payload, store_planning_payload
from app.agent.services.planning.router import (
    RULE_ASSIST_THRESHOLD,
    RULE_DIRECT_THRESHOLD,
    arbitrate_planning_decision,
    build_hybrid_router_output,
)
from app.agent.services.planning.payload import sanitize_unified_payload
from app.agent.services.planning.prompt import unified_planning_messages
from app.agent.services.planning.rules import (
    analysis_intent as _analysis_intent,
    cart_action as _cart_action,
    compare_type as _compare_type,
    deterministic_decision as _deterministic_decision,
    extract_quantity as _extract_quantity,
    fallback_slots as _fallback_slots,
    image_intent_value as _image_intent_value,
    image_refs as _image_refs,
    refs_for_kind as _refs_for_kind,
    static_type_for_message as _static_type_for_message,
    unique as _unique,
)
from app.agent.services.multimodal.visual_taxonomy import is_image_same_product_request
from app.core.config import get_settings

logger = logging.getLogger(__name__)

LLMJsonFunc = Callable[[list[dict[str, str]]], Awaitable[dict[str, Any]]]


@dataclass(slots=True)
class UnifiedPlanningResult:
    decision: UnifiedPlanningDecision
    router_decision: RouterDecision
    analysis: dict[str, Any]
    search_rewrite: dict[str, Any]
    source: str
    fallback_reason: str | None = None
    timing: dict[str, Any] | None = None


async def plan_message_with_unified_llm(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    llm_complete_json: LLMJsonFunc | None,
) -> UnifiedPlanningResult:
    started = perf_counter()
    timing = _new_timing()
    previous_state = previous_state or {}
    settings = get_settings()
    hybrid = build_hybrid_router_output(
        message=message,
        previous_state=previous_state,
        direct_threshold=float(getattr(settings, "agent_hybrid_rule_direct_threshold", RULE_DIRECT_THRESHOLD)),
        assist_threshold=float(getattr(settings, "agent_hybrid_rule_assist_threshold", RULE_ASSIST_THRESHOLD)),
    )
    timing["hybrid_router_timing"] = dict(hybrid.timing)
    route_decision = hybrid.route_decision
    rule_result = hybrid.rule_result
    if route_decision.route == "rule_direct":
        result = _result_from_decision(
            decision=rule_result.decision,
            message=message,
            previous_state=previous_state,
            source="rule_direct",
            hybrid_metadata=_hybrid_metadata(hybrid),
        )
        result.timing = _finalize_timing(timing, started)
        return result

    cached_payload = get_cached_planning_payload(
        message=message,
        previous_state=previous_state,
        llm_complete_json=llm_complete_json,
    )
    if cached_payload and isinstance(cached_payload.get("unified_planning"), dict):
        try:
            result = _result_from_cache_payload(cached_payload)
            timing["cache_hit"] = True
            result.timing = _finalize_timing(timing, started)
            return result
        except Exception as exc:  # noqa: BLE001 - stale cache should never break planning
            logger.warning("Ignoring incompatible unified planning cache: %s", exc)

    if llm_complete_json is None:
        fallback_started = perf_counter()
        fallback_source = (
            "rule_timeout_fallback"
            if rule_result.confidence >= route_decision.assist_threshold
            else "deterministic_fallback"
        )
        result = _result_from_decision(
            decision=rule_result.decision
            if fallback_source == "rule_timeout_fallback"
            else _deterministic_decision(message=message, previous_state=previous_state),
            message=message,
            previous_state=previous_state,
            source=fallback_source,
            fallback_reason="llm_complete_json is not configured",
            hybrid_metadata=_hybrid_metadata(hybrid, llm_called=False, llm_timeout=False),
        )
        timing["fallback_ms"] = _elapsed_ms(fallback_started)
        result.timing = _finalize_timing(timing, started)
        return result

    llm_started: float | None = None
    try:
        prompt_started = perf_counter()
        messages = unified_planning_messages(
            message=message,
            previous_state=previous_state,
            rule_result=rule_result.to_dict(),
            route_decision=route_decision.to_dict(),
        )
        timing["prompt_build_ms"] = _elapsed_ms(prompt_started)
        timing["prompt_chars"] = _messages_chars(messages)

        llm_started = perf_counter()
        llm_timeout = float(getattr(settings, "agent_hybrid_llm_timeout_seconds", 2.5))
        payload = await asyncio.wait_for(llm_complete_json(messages), timeout=llm_timeout)
        timing["llm_call_ms"] = _elapsed_ms(llm_started)
        timing["hybrid_router_timing"]["llm_call_ms"] = timing["llm_call_ms"]
        timing["completion_chars"] = _payload_chars(payload)

        repair_started = perf_counter()
        sanitized_payload = sanitize_unified_payload(payload)
        timing["json_repair_ms"] = _elapsed_ms(repair_started)

        parse_started = perf_counter()
        decision = UnifiedPlanningDecision.model_validate(sanitized_payload)
        timing["json_parse_ms"] = _elapsed_ms(parse_started)
        arbitration_started = perf_counter()
        decision, conflict_logs = arbitrate_planning_decision(
            rule_result=rule_result,
            llm_decision=decision,
            route_decision=route_decision,
        )
        timing["hybrid_router_timing"]["arbitration_ms"] = _elapsed_ms(arbitration_started)
        route_decision.llm_called = True
        result = _result_from_decision(
            decision=decision,
            message=message,
            previous_state=previous_state,
            source=route_decision.route,
            hybrid_metadata=_hybrid_metadata(hybrid, llm_called=True, conflict_logs=conflict_logs),
        )
        result.timing = _finalize_timing(timing, started)
        store_planning_payload(
            message=message,
            previous_state=previous_state,
            payload=_result_to_cache_payload(result),
            llm_complete_json=llm_complete_json,
        )
        return result
    except TimeoutError:
        if llm_started is not None and not timing.get("llm_call_ms"):
            timing["llm_call_ms"] = _elapsed_ms(llm_started)
            timing["hybrid_router_timing"]["llm_call_ms"] = timing["llm_call_ms"]
        route_decision.llm_called = True
        route_decision.llm_timeout = True
        logger.warning("Unified LLM planning timed out, using rule fallback")
        fallback_started = perf_counter()
        fallback_source = (
            "rule_timeout_fallback"
            if rule_result.confidence >= route_decision.assist_threshold
            else "deterministic_fallback"
        )
        result = _result_from_decision(
            decision=rule_result.decision
            if fallback_source == "rule_timeout_fallback"
            else _deterministic_decision(message=message, previous_state=previous_state),
            message=message,
            previous_state=previous_state,
            source=fallback_source,
            fallback_reason="hybrid planning llm timed out",
            hybrid_metadata=_hybrid_metadata(hybrid, llm_called=True, llm_timeout=True),
        )
        timing["fallback_ms"] = _elapsed_ms(fallback_started)
        result.timing = _finalize_timing(timing, started)
        return result
    except Exception as exc:  # noqa: BLE001 - degraded deterministic behavior is intentional
        if llm_started is not None and not timing.get("llm_call_ms"):
            timing["llm_call_ms"] = _elapsed_ms(llm_started)
            timing["hybrid_router_timing"]["llm_call_ms"] = timing["llm_call_ms"]
        logger.warning("Unified LLM planning failed, using deterministic fallback: %s", exc)
        fallback_started = perf_counter()
        fallback_source = (
            "rule_timeout_fallback"
            if rule_result.confidence >= route_decision.assist_threshold
            else "deterministic_fallback"
        )
        result = _result_from_decision(
            decision=rule_result.decision
            if fallback_source == "rule_timeout_fallback"
            else _deterministic_decision(message=message, previous_state=previous_state),
            message=message,
            previous_state=previous_state,
            source=fallback_source,
            fallback_reason=str(exc),
            hybrid_metadata=_hybrid_metadata(hybrid, llm_called=llm_started is not None),
        )
        timing["fallback_ms"] = _elapsed_ms(fallback_started)
        result.timing = _finalize_timing(timing, started)
        return result


def deterministic_unified_planning(
    *,
    message: str,
    previous_state: dict[str, Any] | None,
    source: str = "deterministic_fallback",
    fallback_reason: str | None = None,
) -> UnifiedPlanningResult:
    started = perf_counter()
    previous_state = previous_state or {}
    decision = _deterministic_decision(message=message, previous_state=previous_state)
    result = _result_from_decision(
        decision=decision,
        message=message,
        previous_state=previous_state,
        source=source,
        fallback_reason=fallback_reason,
    )
    result.timing = _finalize_timing(
        {
            **_new_timing(),
            "fallback_ms": _elapsed_ms(started),
        },
        started,
    )
    return result


def _new_timing() -> dict[str, Any]:
    return {
        "total_ms": 0.0,
        "llm_call_ms": 0.0,
        "prompt_build_ms": 0.0,
        "json_parse_ms": 0.0,
        "json_repair_ms": 0.0,
        "retry_count": 0,
        "fallback_ms": 0.0,
        "cache_hit": False,
        "prompt_chars": 0,
        "completion_chars": 0,
        "hybrid_router_timing": {},
    }


def _finalize_timing(timing: dict[str, Any], started_at: float) -> dict[str, Any]:
    merged = {**_new_timing(), **(timing or {})}
    merged["total_ms"] = _elapsed_ms(started_at)
    merged["retry_count"] = int(merged.get("retry_count") or 0)
    merged["cache_hit"] = bool(merged.get("cache_hit"))
    merged["prompt_chars"] = int(merged.get("prompt_chars") or 0)
    merged["completion_chars"] = int(merged.get("completion_chars") or 0)
    merged["hybrid_router_timing"] = dict(merged.get("hybrid_router_timing") or {})
    if merged["hybrid_router_timing"]:
        merged["hybrid_router_timing"]["total_ms"] = round(float(merged.get("total_ms") or 0), 2)
    for key in ["total_ms", "llm_call_ms", "prompt_build_ms", "json_parse_ms", "json_repair_ms", "fallback_ms"]:
        merged[key] = round(float(merged.get(key) or 0), 2)
    return merged


def _elapsed_ms(started_at: float) -> float:
    return round((perf_counter() - started_at) * 1000, 2)


def _messages_chars(messages: list[dict[str, str]]) -> int:
    return sum(len(str(message.get("content") or "")) for message in messages or [])


def _payload_chars(payload: Any) -> int:
    try:
        return len(json.dumps(payload, ensure_ascii=False, default=str))
    except Exception:
        return len(str(payload or ""))


def _hybrid_metadata(
    hybrid: Any,
    *,
    llm_called: bool | None = None,
    llm_timeout: bool | None = None,
    conflict_logs: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    route_decision = hybrid.route_decision
    if llm_called is not None:
        route_decision.llm_called = llm_called
    if llm_timeout is not None:
        route_decision.llm_timeout = llm_timeout
    conflicts = [*route_decision.conflicts, *(conflict_logs or [])]
    route_decision.conflicts = conflicts
    return {
        "route_decision": route_decision.to_dict(),
        "rule_score_breakdown": hybrid.rule_result.score_breakdown.to_dict(),
        "rule_result": hybrid.rule_result.to_dict(),
        "conflict_logs": conflicts,
        "llm_called": route_decision.llm_called,
        "llm_timeout": route_decision.llm_timeout,
        "hybrid_router_timing": hybrid.timing,
    }


def _apply_hybrid_metadata(
    analysis: dict[str, Any],
    search_rewrite: dict[str, Any],
    metadata: dict[str, Any],
) -> None:
    for key in (
        "route_decision",
        "rule_score_breakdown",
        "rule_result",
        "conflict_logs",
        "llm_called",
        "llm_timeout",
        "hybrid_router_timing",
    ):
        analysis[key] = metadata.get(key)
    search_rewrite["route_decision"] = metadata.get("route_decision") or {}
    search_rewrite["rule_score_breakdown"] = metadata.get("rule_score_breakdown") or {}
    search_rewrite["conflict_logs"] = metadata.get("conflict_logs") or []


def _result_to_cache_payload(result: UnifiedPlanningResult) -> dict[str, Any]:
    return {
        "unified_planning": result.decision.model_dump(mode="json"),
        "router_decision": result.router_decision.model_dump(mode="json"),
        "analysis": result.analysis,
        "search_rewrite": result.search_rewrite,
        "source": result.source,
        "fallback_reason": result.fallback_reason,
    }


def _result_from_cache_payload(payload: dict[str, Any]) -> UnifiedPlanningResult:
    decision = UnifiedPlanningDecision.model_validate(payload["unified_planning"])
    router_decision = RouterDecision.model_validate(payload["router_decision"]).model_copy(
        update={"source": "hot_cache"}
    )
    analysis = dict(payload.get("analysis") or {})
    search_rewrite = dict(payload.get("search_rewrite") or {})
    analysis["planning_source"] = "hot_cache"
    search_rewrite["source"] = "hot_cache"
    analysis["search_rewrite"] = search_rewrite
    return UnifiedPlanningResult(
        decision=decision,
        router_decision=router_decision,
        analysis=analysis,
        search_rewrite=search_rewrite,
        source="hot_cache",
        fallback_reason=payload.get("fallback_reason"),
    )


def _result_from_decision(
    *,
    decision: UnifiedPlanningDecision,
    message: str,
    previous_state: dict[str, Any],
    source: str,
    fallback_reason: str | None = None,
    hybrid_metadata: dict[str, Any] | None = None,
) -> UnifiedPlanningResult:
    decision = _normalize_decision(decision, message=message, previous_state=previous_state)
    router_decision = _router_decision_from_unified(
        decision=decision,
        message=message,
        previous_state=previous_state,
        source=source,
        fallback_reason=fallback_reason,
    )
    analysis = _analysis_from_unified(decision=decision, message=message, previous_state=previous_state)
    search_rewrite = _rewrite_from_unified(decision=decision, analysis=analysis, source=source)
    analysis["search_rewrite"] = search_rewrite
    analysis["execution_plan"] = decision.execution_plan.model_dump(mode="json")
    analysis["unified_planning"] = decision.model_dump(mode="json")
    analysis["planning_source"] = source
    if hybrid_metadata:
        _apply_hybrid_metadata(analysis, search_rewrite, hybrid_metadata)
    if fallback_reason:
        analysis["planning_error"] = fallback_reason
    return UnifiedPlanningResult(
        decision=decision,
        router_decision=router_decision,
        analysis=analysis,
        search_rewrite=search_rewrite,
        source=source,
        fallback_reason=fallback_reason,
    )


def _normalize_decision(
    decision: UnifiedPlanningDecision,
    *,
    message: str,
    previous_state: dict[str, Any],
) -> UnifiedPlanningDecision:
    plan = decision.search_plan
    execution = decision.execution_plan
    image_refs = _image_refs(previous_state)
    has_image = bool(image_refs)
    same_product = is_image_same_product_request(message, has_image=has_image)

    if decision.intent == UnifiedIntent.SHOPPING and decision.shopping_intent == UnifiedShoppingIntent.NONE:
        decision = decision.model_copy(update={"shopping_intent": UnifiedShoppingIntent.RECOMMEND})
    if decision.intent == UnifiedIntent.STATIC_RESPONSE and decision.static_type == UnifiedStaticType.NONE:
        decision = decision.model_copy(update={"static_type": _static_type_for_message(message)})
    if same_product and has_image:
        plan = plan.model_copy(
            update={
                "query": plan.query or "图片同款",
                "recall_terms": _unique([*plan.recall_terms, "图片同款"]),
                "recommendation_limit": plan.recommendation_limit or 3,
            }
        )
        execution = execution.model_copy(
            update={
                "need_search": True,
                "search_tool": UnifiedSearchTool.SEARCH_PRODUCTS,
                "need_memory_load": False,
                "memory_mode": UnifiedMemoryMode.SKIP,
                "need_image_understand": True,
                "image_intent": UnifiedImageIntent.SAME_PRODUCT,
                "need_clarification": False,
                "clarification_question": None,
                "next_route": UnifiedNextRoute.SHOPPING_IMAGE,
            }
        )
        decision = decision.model_copy(
            update={
                "intent": UnifiedIntent.SHOPPING,
                "shopping_intent": UnifiedShoppingIntent.SAME_PRODUCT,
                "static_type": UnifiedStaticType.NONE,
                "confidence": max(decision.confidence, 0.95),
                "normalized_user_need": decision.normalized_user_need or "查找图片中的对应商品",
                "search_plan": plan,
                "execution_plan": execution,
            }
        )
    elif not has_image and execution.need_image_understand:
        update: dict[str, Any] = {"need_image_understand": False, "image_intent": UnifiedImageIntent.NONE}
        if decision.shopping_intent == UnifiedShoppingIntent.SAME_PRODUCT or same_product:
            update.update(
                {
                    "need_search": False,
                    "search_tool": UnifiedSearchTool.NONE,
                    "need_clarification": True,
                    "clarification_question": execution.clarification_question or "请先上传商品图片，我再帮你找同款。",
                    "next_route": UnifiedNextRoute.CLARIFY,
                }
            )
        elif execution.next_route == UnifiedNextRoute.SHOPPING_IMAGE:
            update["next_route"] = UnifiedNextRoute.SHOPPING_TEXT if execution.need_search else UnifiedNextRoute.COMPOSE
        execution = execution.model_copy(update=update)
        decision = decision.model_copy(update={"execution_plan": execution})
    if execution.need_clarification and execution.next_route != UnifiedNextRoute.CLARIFY:
        decision = decision.model_copy(
            update={"execution_plan": execution.model_copy(update={"next_route": UnifiedNextRoute.CLARIFY})}
        )
    return decision


def _router_decision_from_unified(
    *,
    decision: UnifiedPlanningDecision,
    message: str,
    previous_state: dict[str, Any],
    source: str,
    fallback_reason: str | None,
) -> RouterDecision:
    route_intent = _route_intent(decision.intent)
    slots = _slots_from_unified(decision, message=message, previous_state=previous_state)
    compare_type = _compare_type(decision, slots=slots)
    cart_action = _cart_action(decision, message=message)
    shopping_intent = _shopping_intent(decision)
    static_type = _legacy_static_type(decision.static_type)
    need_search = bool(decision.execution_plan.need_search)
    need_tools = route_intent in {RouteIntent.COMPARE, RouteIntent.CART, RouteIntent.MEMORY}
    if route_intent == RouteIntent.SHOPPING:
        need_search = True if decision.execution_plan.search_tool == UnifiedSearchTool.SEARCH_PRODUCTS else need_search
    if route_intent == RouteIntent.COMPARE and compare_type == CompareType.CATEGORY_BRANDS:
        need_search = True
    return RouterDecision(
        intent=route_intent,
        need_rag=need_search,
        need_tools=need_tools,
        confidence=decision.confidence,
        normalized_query=decision.normalized_user_need or decision.search_plan.query or message.strip(),
        slots=slots,
        static_type=static_type,
        shopping_intent=shopping_intent,
        cart_action=cart_action,
        compare_type=compare_type,
        source=source,
        fallback_reason=fallback_reason,
    )


def _analysis_from_unified(
    *,
    decision: UnifiedPlanningDecision,
    message: str,
    previous_state: dict[str, Any],
) -> dict[str, Any]:
    plan = decision.search_plan
    execution = decision.execution_plan
    fallback_slots = (
        _fallback_slots(message, previous_state)
        if decision.intent in {UnifiedIntent.CART, UnifiedIntent.COMPARE}
        else None
    )
    image_refs = _image_refs(previous_state)
    intent = _analysis_intent(decision)
    query = plan.query or decision.normalized_user_need or message.strip()
    clarification = None
    if execution.need_clarification:
        clarification = {
            "question": execution.clarification_question or "我需要先确认一个关键偏好，才能推荐得更准。",
            "options": [],
        }
    current_state = {
        **previous_state,
        "intent": intent,
        "query": query,
        "category": plan.category,
        "raw_category": plan.raw_category,
        "subcategory": plan.subcategory,
        "brand": plan.brand,
        "min_price": plan.min_price,
        "max_price": plan.max_price,
        "excluded_terms": plan.excluded_terms,
        "preferences": plan.preferences,
        "boost_terms": plan.boost_terms,
        "query_expansion_terms": plan.query_expansion_terms,
        "recall_terms": plan.recall_terms,
        "retrieval_focus": plan.retrieval_focus,
        "question_type": plan.question_type,
        "attributes": plan.attributes,
        "hard_constraints": plan.hard_constraints,
        "soft_constraints": plan.soft_constraints,
        "negative_constraints": plan.negative_constraints,
        "recommendation_limit": plan.recommendation_limit,
        "image_refs": image_refs,
        "image_intent": _image_intent_value(execution.image_intent),
        "unified_search_plan": plan.model_dump(mode="json"),
    }
    compare_refs = _refs_for_kind(
        message, "compare", getattr(fallback_slots, "compare_refs", []) if fallback_slots else []
    )
    cart_refs = _refs_for_kind(message, "cart", getattr(fallback_slots, "cart_refs", []) if fallback_slots else [])
    return {
        "intent": intent,
        "query": query,
        "category": plan.category,
        "raw_category": plan.raw_category,
        "subcategory": plan.subcategory,
        "brand": plan.brand,
        "min_price": plan.min_price,
        "max_price": plan.max_price,
        "excluded_terms": plan.excluded_terms,
        "preferences": plan.preferences,
        "boost_terms": plan.boost_terms,
        "query_expansion_terms": plan.query_expansion_terms,
        "recall_terms": plan.recall_terms,
        "retrieval_focus": plan.retrieval_focus,
        "question_type": plan.question_type,
        "attributes": plan.attributes,
        "hard_constraints": plan.hard_constraints,
        "soft_constraints": plan.soft_constraints,
        "negative_constraints": plan.negative_constraints,
        "compare_refs": compare_refs,
        "cart_refs": cart_refs,
        "recommendation_limit": plan.recommendation_limit,
        "image_refs": image_refs,
        "image_intent": _image_intent_value(execution.image_intent),
        "visual_terms": [],
        "visual_attributes": {},
        "llm_enough_to_recommend": not execution.need_clarification,
        "missing_slots": ["关键偏好"] if execution.need_clarification else [],
        "clarification": clarification,
        "clarification_groups": [],
        "tool_intent": "search_products" if execution.search_tool == UnifiedSearchTool.SEARCH_PRODUCTS else None,
        "confidence": decision.confidence,
        "current_state": current_state,
    }


def _rewrite_from_unified(
    *,
    decision: UnifiedPlanningDecision,
    analysis: dict[str, Any],
    source: str,
) -> dict[str, Any]:
    plan = decision.search_plan
    execution = decision.execution_plan
    query = plan.query or decision.normalized_user_need or analysis.get("query") or ""
    image_refs = analysis.get("image_refs") or []
    return {
        "query": query,
        "search_query": query,
        "raw_category": plan.raw_category,
        "category": plan.category,
        "subcategory": plan.subcategory,
        "brand": plan.brand,
        "min_price": plan.min_price,
        "max_price": plan.max_price,
        "preferences": plan.preferences,
        "excluded_terms": plan.excluded_terms,
        "boost_terms": plan.boost_terms,
        "query_expansion_terms": plan.query_expansion_terms,
        "recall_terms": plan.recall_terms,
        "retrieval_focus": plan.retrieval_focus,
        "attributes": plan.attributes,
        "hard_constraints": plan.hard_constraints,
        "soft_constraints": plan.soft_constraints,
        "negative_constraints": plan.negative_constraints,
        "recommendation_limit": plan.recommendation_limit,
        "image_refs": image_refs,
        "image_intent": _image_intent_value(execution.image_intent),
        "visual_terms": [],
        "visual_attributes": {},
        "question_type": plan.question_type or "recommendation",
        "tool_intent": "search_products" if execution.search_tool == UnifiedSearchTool.SEARCH_PRODUCTS else None,
        "needs_context": False,
        "reasoning_summary": "以 UnifiedPlanning.search_plan 作为唯一文本检索计划。",
        "source": source,
        "execution_plan": execution.model_dump(mode="json"),
        "user_need_terms": _unique([query, plan.category or "", plan.subcategory or "", *plan.preferences]),
        "user_need_priority": True,
    }


def _route_intent(intent: UnifiedIntent) -> RouteIntent:
    if intent == UnifiedIntent.SHOPPING:
        return RouteIntent.SHOPPING
    if intent == UnifiedIntent.STATIC_RESPONSE:
        return RouteIntent.STATIC_RESPONSE
    if intent == UnifiedIntent.CART:
        return RouteIntent.CART
    if intent == UnifiedIntent.COMPARE:
        return RouteIntent.COMPARE
    if intent == UnifiedIntent.MEMORY:
        return RouteIntent.MEMORY
    return RouteIntent.OUT_OF_SCOPE


def _shopping_intent(decision: UnifiedPlanningDecision) -> ShoppingIntent | None:
    if decision.execution_plan.need_clarification:
        return ShoppingIntent.CLARIFY
    if decision.shopping_intent == UnifiedShoppingIntent.RECOMMEND:
        return ShoppingIntent.RECOMMEND
    if decision.shopping_intent == UnifiedShoppingIntent.SAME_PRODUCT:
        return ShoppingIntent.SAME_PRODUCT
    if decision.shopping_intent == UnifiedShoppingIntent.DETAIL:
        return ShoppingIntent.DETAIL
    return None


def _legacy_static_type(value: UnifiedStaticType) -> StaticResponseType | None:
    if value == UnifiedStaticType.IDENTITY:
        return StaticResponseType.IDENTITY
    if value == UnifiedStaticType.HELP:
        return StaticResponseType.HELP
    return None


def _slots_from_unified(
    decision: UnifiedPlanningDecision,
    *,
    message: str,
    previous_state: dict[str, Any],
) -> RouterSlots:
    plan = decision.search_plan
    fallback = _fallback_slots(message, previous_state)
    refs = refs_from_text(message)
    compare_refs = fallback.compare_refs or ([ref for ref in refs if ref.get("type") in {"rank", "current"}][:2])
    cart_refs = fallback.cart_refs or ([ref for ref in refs if ref.get("type") in {"rank", "current", "text"}][:1])
    return RouterSlots(
        category=plan.category or fallback.category,
        min_price=plan.min_price if plan.min_price is not None else fallback.min_price,
        max_price=plan.max_price if plan.max_price is not None else fallback.max_price,
        recommendation_limit=plan.recommendation_limit or fallback.recommendation_limit,
        skin_type=fallback.skin_type,
        preferences=plan.preferences or fallback.preferences,
        excluded_terms=plan.excluded_terms or fallback.excluded_terms,
        compare_refs=compare_refs,
        cart_refs=cart_refs,
        cart_item_refs=fallback.cart_item_refs or cart_refs,
        product_refs=fallback.product_refs,
        image_refs=_image_refs(previous_state),
        quantity=fallback.quantity or _extract_quantity(message),
    )
