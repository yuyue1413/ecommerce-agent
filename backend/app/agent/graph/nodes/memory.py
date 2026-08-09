from collections.abc import AsyncIterator
from time import perf_counter

from app.agent.graph.nodes.base import BaseNode, tool_context
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.schemas.intent import RouteIntent
from app.agent.services.memory_apply_service import apply_preferences_to_analysis


class MemoryLoadNode(BaseNode):
    trace_step = "memory_load"
    status_stage = "memory_load"
    status_text = "正在读取你的偏好..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        memory_relevant_intents = {
            RouteIntent.SHOPPING,
            RouteIntent.COMPARE,
            RouteIntent.CART,
            RouteIntent.MEMORY,
        }
        if state.router_decision is not None and state.router_decision.intent not in memory_relevant_intents:
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=self.trace_step,
                latency_ms=round((perf_counter() - started_at) * 1000),
                tool_args={"input_summary": "当前意图不需要长期记忆"},
                observation_summary="intent_not_memory_relevant",
            )
            if False:
                yield AgentOutputEvent("noop")
            return

        if not state.cart_user_id or not context.registry.has("get_user_memory"):
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=self.trace_step,
                latency_ms=round((perf_counter() - started_at) * 1000),
                tool_args={"input_summary": "游客或记忆工具不可用，本轮只使用会话状态"},
                observation_summary="guest_or_tool_missing",
            )
            if False:
                yield AgentOutputEvent("noop")
            return

        try:
            result = await context.registry.invoke("get_user_memory", tool_context(context, state), {"limit": 8})
        except Exception as exc:  # noqa: BLE001 - memory must not block the agent turn
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=self.trace_step,
                status="error",
                error_code=exc.__class__.__name__,
                error_message=str(exc),
                latency_ms=round((perf_counter() - started_at) * 1000),
                tool_args={"input_summary": "读取用户记忆失败，继续本轮推荐"},
                observation_summary="memory_load_failed_non_blocking",
            )
            if False:
                yield AgentOutputEvent("noop")
            return

        data = result.data if isinstance(result.data, dict) else {}
        preferences = data.get("preferences") or []
        memories = data.get("memories") or []
        state.memory_preferences = preferences
        if preferences or memories:
            state.analysis = apply_preferences_to_analysis(state.analysis, preferences, memories)
            state.current_state["applied_preferences"] = preferences
            state.current_state["recommendation_signals"] = state.analysis.get("recommendation_signals") or {}
            yield AgentOutputEvent("status", {"stage": self.status_stage, "text": "已根据你的偏好调整筛选条件"})

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            tool_name="get_user_memory",
            tool_args={
                "input_summary": "读取用户长期偏好和近期记忆",
                "signals": state.analysis.get("recommendation_signals", {}).get("memory", {}),
            },
            latency_ms=round((perf_counter() - started_at) * 1000),
            observation_summary=result.summary,
        )


class MemoryWriteNode(BaseNode):
    trace_step = "memory_write"
    status_stage = "memory_write"
    status_text = "正在整理会话记忆..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        candidate_count = len(state.memory_candidates)
        saved_count = len([result for result in state.tool_results if result.name == "save_user_memory"])
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            tool_args={
                "input_summary": "整理本轮可沉淀的偏好",
                "decision": {"candidates": candidate_count, "saved": saved_count},
            },
            latency_ms=round((perf_counter() - started_at) * 1000),
            observation_summary=f"candidates={candidate_count} saved={saved_count}",
        )
        if False:
            yield AgentOutputEvent("noop")
