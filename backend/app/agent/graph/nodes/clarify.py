from collections.abc import AsyncIterator
from time import perf_counter

from langgraph.types import interrupt

from app.agent.graph.nodes.base import BaseNode, lock_clarification_analysis
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.schemas.intent import RouteIntent, ShoppingIntent
from app.agent.services.clarification_service import (
    assess_catalog_clarification,
    combine_clarification_answer,
    extract_clarification_filters,
)


class ClarifyNode(BaseNode):
    trace_step = "human_clarify"
    status_stage = "clarify"
    status_text = "正在判断是否需要补充关键偏好..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        answer_text = combine_clarification_answer(getattr(state.request, "clarification_answer", None))
        if answer_text:
            self._lock_answer(state, getattr(state.request, "clarification_answer", None), answer_text)
            await self._record_resume_traces(context, state, started_at, answer_text)
            if False:
                yield AgentOutputEvent("noop")
            return

        should_assess = (
            not state.clarification_completed
            and state.clarification_rounds < 1
            and state.router_decision is not None
            and state.router_decision.intent == RouteIntent.SHOPPING
            and (
                state.router_decision.shopping_intent == ShoppingIntent.CLARIFY
                or state.analysis.get("intent") == "clarify"
            )
        )
        if not should_assess:
            if False:
                yield AgentOutputEvent("noop")
            return

        clarification = await assess_catalog_clarification(message=state.request.message, analysis=state.analysis)
        state.facet_assessment = {
            "action": clarification.action,
            "candidate_count": clarification.candidate_count,
            "facet_source": clarification.facet_source,
        }
        state.analysis["catalog_assessment"] = state.facet_assessment

        if clarification.action == "no_result":
            await self._record_catalog_assessment_trace(context, state, started_at, clarification)
            if False:
                yield AgentOutputEvent("noop")
            return

        if clarification.action == "direct":
            await self._record_catalog_assessment_trace(context, state, started_at, clarification)
            if False:
                yield AgentOutputEvent("noop")
            return

        payload = clarification.model_dump(mode="json")
        state.pending_clarification = payload
        state.clarification_rounds = 1
        state.action = "clarify"
        state.current_state["pending_clarification"] = payload
        state.current_state["clarification_rounds"] = state.clarification_rounds

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status="blocked",
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "input_summary": "基于真实候选商品 Facet 生成一轮澄清选项",
                "decision": {
                    "groups": len(payload.get("groups") or []),
                    "catalog_aware": True,
                    "candidate_count": payload.get("candidate_count"),
                    "facet_source": payload.get("facet_source"),
                },
            },
            observation_summary=f"interrupt waiting for clarification groups={len(payload.get('groups') or [])}",
        )
        await context.ensure_chat_session(
            session_id=state.session_id,
            user_id=state.chat_user_id,
            current_state=state.current_state,
        )
        resume_value = interrupt(payload)
        resume_text = combine_clarification_answer(resume_value)
        if resume_text:
            self._lock_answer(state, resume_value, resume_text)
            await self._record_resume_traces(context, state, started_at, resume_text)
        if False:
            yield AgentOutputEvent("noop")

    async def _record_catalog_assessment_trace(
        self,
        context: GraphContext,
        state: AgentGraphState,
        started_at: float,
        clarification,
    ) -> None:
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status="success",
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "input_summary": "评估是否需要一轮目录感知澄清",
                "decision": {
                    "action": clarification.action,
                    "candidate_count": clarification.candidate_count,
                    "facet_source": clarification.facet_source,
                },
            },
            observation_summary=f"catalog clarification action={clarification.action}",
        )

    def _lock_answer(self, state: AgentGraphState, answer: dict | None, answer_text: str) -> None:
        resolved_query = f"{state.request.message}; {answer_text}"
        lock_clarification_analysis(state, resolved_query, answer_text)
        selected_filter = extract_clarification_filters(answer)
        if selected_filter:
            state.analysis["clarification_filter"] = selected_filter
            state.current_state["clarification_filter"] = selected_filter
            state.effective_constraints = _merge_selected_filter(state.effective_constraints, selected_filter)
            state.analysis["effective_constraints"] = state.effective_constraints
            state.current_state["effective_constraints"] = state.effective_constraints
        if state.search_rewrite:
            query = str(
                state.search_rewrite.get("search_query") or state.analysis.get("query") or state.request.message
            )
            if answer_text and answer_text not in query:
                state.search_rewrite["search_query"] = f"{query} {answer_text}".strip()
            state.analysis["search_rewrite"] = state.search_rewrite
            state.current_state["last_search_rewrite"] = state.search_rewrite
        state.current_state["clarification_answer"] = answer
        state.current_state["clarification_completed"] = True
        state.current_state["clarification_rounds"] = max(state.clarification_rounds, 1)
        state.current_state["clarification_answer_summary"] = answer_text

    async def _record_resume_traces(
        self,
        context: GraphContext,
        state: AgentGraphState,
        started_at: float,
        answer_text: str,
    ) -> None:
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name="resume_received",
            status="success",
            latency_ms=round((perf_counter() - started_at) * 1000),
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


def _merge_selected_filter(constraints: dict, selected_filter: dict) -> dict:
    merged = dict(constraints or {})
    if "price_min" in selected_filter:
        merged["min_price"] = selected_filter.get("price_min")
    if "price_max" in selected_filter:
        merged["max_price"] = selected_filter.get("price_max")
    if selected_filter.get("brand"):
        merged["brand"] = selected_filter["brand"]
    if selected_filter.get("sub_category") and not merged.get("category"):
        merged["category"] = selected_filter["sub_category"]
    if isinstance(selected_filter.get("excluded_terms"), list):
        merged["excluded_terms"] = selected_filter["excluded_terms"]
    attributes = dict(merged.get("attributes") or {})
    for key, value in selected_filter.items():
        if key.startswith("attribute.") and value not in (None, ""):
            attributes[key.split(".", 1)[1]] = value
    merged["attributes"] = attributes
    return merged
