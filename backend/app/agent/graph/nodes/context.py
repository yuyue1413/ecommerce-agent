from collections.abc import AsyncIterator
from time import perf_counter

from app.agent.graph.nodes.base import BaseNode, tool_context
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.services.context_signal_service import build_context_recommendation_signals
from app.agent.services.environment_context_service import needs_weather_context, should_use_environment_context


class ContextNode(BaseNode):
    trace_step = "context_load"
    status_stage = "context"
    status_text = "正在读取时间和场景信息..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        if not should_use_environment_context(
            message=state.request.message,
            analysis=state.analysis,
            search_rewrite=state.search_rewrite or state.analysis.get("search_rewrite") or {},
        ):
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=self.trace_step,
                tool_args={
                    "input_summary": "本轮需求不依赖时间、天气或位置，跳过场景工具",
                    "decision": "skip_context_tools",
                },
                latency_ms=round((perf_counter() - started_at) * 1000),
                observation_summary="skipped",
            )
            if False:
                yield AgentOutputEvent("noop")
            return

        context_data: dict[str, object] = {}
        summaries: list[str] = []
        tool_names = ["get_time"]
        should_load_weather = needs_weather_context(state.request.message, context.client_context)
        if context.client_context.get("location_city") or context.client_context.get("location_lat") is not None:
            tool_names.append("get_location")
        if should_load_weather:
            tool_names.append("get_weather")
        if should_load_weather and context.registry.has("external_context"):
            tool_names.append("external_context")

        for name in tool_names:
            if not context.registry.has(name):
                continue
            try:
                args = {"query": state.request.message} if name == "external_context" else {}
                result = await context.registry.invoke(name, tool_context(context, state), args)
                context_data[name] = result.data
                summaries.append(result.summary)
            except Exception as exc:  # noqa: BLE001 - context should degrade gracefully
                summaries.append(f"{name} failed: {exc}")
                await context.record_trace(
                    trace_id=state.trace_id,
                    session_id=state.session_id,
                    user_id=state.chat_user_id,
                    step_name=self.trace_step,
                    status="error",
                    tool_name=name,
                    error_code=exc.__class__.__name__,
                    error_message=str(exc),
                    tool_args={"input_summary": "读取场景工具失败，继续本轮推荐"},
                    observation_summary=f"{name} failed",
                )

        signals = build_context_recommendation_signals(
            message=state.request.message,
            context_data=context_data,
            existing_signals=state.analysis.get("recommendation_signals") or {},
        )
        state.analysis["recommendation_signals"] = signals
        state.context_snapshot = context_data
        state.current_state["context"] = context_data
        state.current_state["recommendation_signals"] = signals
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            tool_args={
                "input_summary": "读取时间、位置、天气，并转换为推荐信号",
                "signals": signals.get("context", {}),
            },
            latency_ms=round((perf_counter() - started_at) * 1000),
            observation_summary="; ".join(summaries) if summaries else "no context tools",
        )
        if False:
            yield AgentOutputEvent("noop")
