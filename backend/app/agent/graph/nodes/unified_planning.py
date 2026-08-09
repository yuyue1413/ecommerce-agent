from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from dataclasses import asdict, is_dataclass
from time import perf_counter

from app.agent.graph.nodes.base import BaseNode, lock_clarification_analysis
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.schemas.intent import CompareType, RouteIntent
from app.agent.services.clarification_service import combine_clarification_answer
from app.agent.services.constraint_scope_service import scope_previous_state_for_message
from app.agent.services.memory_apply_service import extract_preference_candidates
from app.agent.services.unified_planning_service import (
    UnifiedPlanningResult,
    deterministic_unified_planning,
    plan_message_with_unified_llm,
)
from app.core.config import get_settings


class UnifiedPlanningNode(BaseNode):
    trace_step = "unified_planning_node"
    status_stage = "planning"
    status_text = "正在规划导购链路..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        answer_text = combine_clarification_answer(getattr(state.request, "clarification_answer", None))
        effective_message = state.request.message
        scoped_previous_state = scope_previous_state_for_message(
            message=state.request.message,
            previous_state=state.previous_state,
            has_clarification_answer=bool(answer_text),
        )
        request_image_refs = [
            getattr(attachment, "url", "")
            for attachment in getattr(state.request, "attachments", []) or []
            if getattr(attachment, "type", "") == "image" and getattr(attachment, "url", "")
        ]
        if request_image_refs:
            scoped_previous_state = {
                **scoped_previous_state,
                "image_refs": request_image_refs,
                "has_image_attachment": True,
            }

        if answer_text:
            effective_message = f"{state.request.message}; {answer_text}"
            state.clarification_rounds = max(
                state.clarification_rounds,
                int(scoped_previous_state.get("clarification_rounds") or 0),
                1,
            )
            state.clarification_completed = True
            state.clarification_answer_summary = answer_text
        else:
            state.clarification_rounds = max(
                state.clarification_rounds,
                int(scoped_previous_state.get("clarification_rounds") or 0),
            )
            state.clarification_completed = bool(
                scoped_previous_state.get("clarification_completed") or state.clarification_completed
            )
            state.clarification_answer_summary = (
                scoped_previous_state.get("clarification_answer_summary") or state.clarification_answer_summary
            )

        planning = await self._plan(context, effective_message, scoped_previous_state)
        state.router_decision = planning.router_decision
        state.analysis = planning.analysis
        state.search_rewrite = planning.search_rewrite
        state.analysis["unified_planning_timing"] = planning.timing or {}
        if answer_text:
            lock_clarification_analysis(state, effective_message, answer_text)

        state.memory_candidates = [
            asdict(candidate) if is_dataclass(candidate) else candidate
            for candidate in extract_preference_candidates(effective_message)
        ]
        state.current_state = {
            **state.analysis.get("current_state", {}),
            "router": state.router_decision.model_dump(mode="json"),
            "constraint_scope": scoped_previous_state.get("constraint_scope", {"mode": "current_input"}),
            "scoped_previous_state": scoped_previous_state,
            "unified_planning": planning.decision.model_dump(mode="json"),
            "unified_planning_timing": planning.timing or {},
        }
        state.context_items = list(
            state.current_state.get("context_items") or scoped_previous_state.get("context_items") or []
        )
        if state.context_items:
            state.current_state["context_items"] = state.context_items
        attachments = [item.model_dump(mode="json") for item in getattr(state.request, "attachments", []) or []]
        if attachments:
            state.analysis["attachments"] = attachments
            state.analysis["image_refs"] = [item["url"] for item in attachments if item.get("type") == "image"]
            state.current_state["last_attachments"] = attachments
        _apply_planning_dispatch(state)
        if answer_text:
            state.current_state["clarification_answer"] = getattr(state.request, "clarification_answer", None)
            state.current_state["clarification_answer_summary"] = answer_text
            state.current_state["clarification_rounds"] = state.clarification_rounds
            state.current_state["clarification_completed"] = True
            state.pending_clarification = None
            state.current_state.pop("pending_clarification", None)

        latency_ms = round((perf_counter() - started_at) * 1000)
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            intent=state.router_decision.intent.value,
            latency_ms=latency_ms,
            tool_args={
                "input_summary": "统一完成意图、需求、检索和执行计划",
                "decision": planning.decision.model_dump(mode="json"),
                "source": planning.source,
                "confidence": state.router_decision.confidence,
                "next_route": (state.analysis.get("execution_plan") or {}).get("next_route"),
                "unified_planning_timing": planning.timing or {},
                "route_decision": state.analysis.get("route_decision") or {},
                "rule_score_breakdown": state.analysis.get("rule_score_breakdown") or {},
                "rule_result": state.analysis.get("rule_result") or {},
                "conflict_logs": state.analysis.get("conflict_logs") or [],
                "llm_called": state.analysis.get("llm_called"),
                "llm_timeout": state.analysis.get("llm_timeout"),
            },
            observation_summary=f"source={planning.source} confidence={state.router_decision.confidence}",
        )
        if answer_text:
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name="resume_received",
                status="success",
                latency_ms=latency_ms,
                observation_summary=answer_text,
            )
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name="clarification_locked",
                status="success",
                observation_summary="one-round clarification completed; route locked to recommendation",
            )
        if planning.source == "deterministic_fallback":
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name="rule_fallback",
                intent=state.router_decision.intent.value,
                observation_summary=planning.fallback_reason,
            )
        if False:
            yield AgentOutputEvent("noop")

    async def _plan(
        self,
        context: GraphContext,
        effective_message: str,
        scoped_previous_state: dict,
    ) -> UnifiedPlanningResult:
        timeout = float(
            getattr(
                get_settings(),
                "agent_unified_planning_timeout_seconds",
                getattr(get_settings(), "llm_timeout_seconds", 60),
            )
        )
        plan_started_at = perf_counter()
        try:
            return await asyncio.wait_for(
                plan_message_with_unified_llm(
                    message=effective_message,
                    previous_state=scoped_previous_state,
                    llm_complete_json=context.llm_complete_json,
                ),
                timeout=timeout,
            )
        except TimeoutError:
            fallback_started_at = perf_counter()
            result = deterministic_unified_planning(
                message=effective_message,
                previous_state=scoped_previous_state,
                source="deterministic_fallback",
                fallback_reason="unified planning timed out",
            )
            fallback_ms = round((perf_counter() - fallback_started_at) * 1000, 2)
            result.timing = {
                **(result.timing or {}),
                "total_ms": round((perf_counter() - plan_started_at) * 1000, 2),
                "llm_call_ms": round(timeout * 1000, 2),
                "fallback_ms": fallback_ms,
                "retry_count": 0,
                "cache_hit": False,
            }
            return result


def _apply_planning_dispatch(state: AgentGraphState) -> None:
    decision = state.router_decision
    if decision is None:
        return
    execution_plan = state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    next_route = str(execution_plan.get("next_route") or "")
    need_search = bool(execution_plan.get("need_search"))
    action = "static_response"
    allowed_tools: list[str] = []

    if next_route == "clarify":
        action = "clarify"
    elif decision.intent == RouteIntent.SHOPPING:
        action = "shopping"
        if need_search:
            allowed_tools = ["search_products"]
    elif decision.intent == RouteIntent.COMPARE:
        action = "compare"
        if need_search or decision.compare_type == CompareType.CATEGORY_BRANDS:
            allowed_tools = ["search_products"]
        elif decision.compare_type != CompareType.VAGUE:
            allowed_tools = ["compare_products"]
    elif decision.intent == RouteIntent.CART:
        action = "cart"
        allowed_tools = ["get_cart", "add_to_cart", "update_cart_item", "delete_cart_item"]
    elif decision.intent == RouteIntent.MEMORY:
        action = "memory"
        allowed_tools = ["save_user_memory", "delete_user_memory", "get_user_memory"]

    state.action = action
    state.allowed_tools = allowed_tools
    state.current_state["action"] = action
    state.current_state["allowed_tools"] = allowed_tools
