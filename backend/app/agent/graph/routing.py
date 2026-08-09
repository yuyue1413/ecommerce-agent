from typing import Any

from app.agent.graph.checkpoint_codec import _state_from_checkpoint
from app.agent.graph.nodes import route_after_guard_state
from app.agent.graph.types import LangGraphPayload
from app.agent.schemas.intent import CompareType, RouteIntent
from app.agent.services.context.environment import should_use_environment_context


def route_after_guard(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    return route_after_guard_state(state)


def route_after_planning(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    plan = state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    next_route = str(plan.get("next_route") or "").strip()
    need_search = bool(plan.get("need_search"))
    need_image = bool(plan.get("need_image_understand"))
    need_memory = bool(plan.get("need_memory_load")) or str(plan.get("memory_mode") or "") in {
        "non_blocking",
        "blocking",
    }

    if next_route in {"static", "general", "out_of_scope", "compose", "blocked"}:
        return "compose"
    if next_route == "clarify" or state.action == "clarify":
        return "clarify"
    if next_route == "shopping_image":
        if need_image:
            return "image_understand"
        if need_memory:
            return "memory_load"
        return "constraint_merge" if need_search else "compose"
    if next_route == "shopping_text":
        if need_memory:
            return "memory_load"
        return "search_request_builder" if need_search else "compose"
    if next_route == "compare":
        if need_memory:
            return "memory_load"
        if need_search:
            return "search_request_builder"
        if state.router_decision and state.router_decision.compare_type == CompareType.CATEGORY_BRANDS:
            return "search_request_builder"
        return "guard"
    if next_route in {"cart", "memory"}:
        return "guard"
    if state.router_decision and state.router_decision.intent in {
        RouteIntent.STATIC_RESPONSE,
        RouteIntent.OUT_OF_SCOPE,
    }:
        return "compose"
    if state.action == "static_response":
        return "compose"
    if state.action == "clarify":
        return "clarify"
    if state.router_decision and state.router_decision.intent == RouteIntent.SHOPPING:
        if need_image:
            return "image_understand"
        if need_memory:
            return "memory_load"
        return "constraint_merge" if need_search else "compose"
    if state.router_decision and state.router_decision.intent == RouteIntent.COMPARE:
        if state.router_decision.compare_type == CompareType.CATEGORY_BRANDS:
            return "search_request_builder"
        return "guard"
    if state.router_decision and state.router_decision.intent in {RouteIntent.CART, RouteIntent.MEMORY}:
        return "guard"
    return "compose"


def route_after_image_understand(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.guard_block_reason == "image_unavailable":
        return "compose"
    return "visual_category_infer"


def route_after_constraints(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.guard_block_reason:
        return "compose"
    if state.action == "clarify" and not state.clarification_completed:
        return "clarify"
    if state.action == "shopping":
        return "search_request_builder"
    return "guard"


def route_after_clarify(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.pending_clarification and not state.clarification_completed:
        return "compose"
    if state.action == "clarify" and not state.clarification_completed:
        return "compose"
    if state.router_decision and state.router_decision.intent == RouteIntent.SHOPPING:
        return "search_request_builder"
    return "guard"


def route_after_memory(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    plan = state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    next_route = str(plan.get("next_route") or "").strip()
    if should_use_environment_context(
        message=state.request.message,
        analysis=state.analysis,
        search_rewrite=state.search_rewrite or state.analysis.get("search_rewrite") or {},
    ):
        return "context"
    if next_route == "shopping_text":
        return "search_request_builder"
    return "constraint_merge"


def route_after_context(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    plan = state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    if str(plan.get("next_route") or "").strip() == "shopping_text":
        return "search_request_builder"
    return "constraint_merge"


def route_after_search_request_builder(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.guard_block_reason or not state.tool_requests:
        return "compose"
    return "guard"
