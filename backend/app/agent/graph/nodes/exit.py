from collections.abc import AsyncIterator
from time import perf_counter

from app.agent.graph.nodes.base import BaseNode
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext


class ExitNode(BaseNode):
    trace_step = "exit_node"
    status_stage = "exit"
    status_text = "正在保存会话..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        await context.ensure_chat_session(
            session_id=state.session_id,
            user_id=state.chat_user_id,
            current_state=state.current_state,
        )
        state.user_message_id = await context.insert_chat_message(
            session_id=state.session_id,
            role="user",
            content=state.request.message,
            structured_data={
                "analysis": state.analysis,
                "router": state.router_decision.model_dump(mode="json") if state.router_decision else None,
                "trace_id": state.trace_id,
                "attachments": [item.model_dump(mode="json") for item in state.request.attachments],
            },
        )
        await context.update_chat_session_state(session_id=state.session_id, current_state=state.current_state)
        await _persist_rag_retrieval_log(context, state)
        if state.trace_id:
            state.assistant_structured_data["trace_id"] = state.trace_id
        state.assistant_message_id = await context.insert_chat_message(
            session_id=state.session_id,
            role="assistant",
            content=state.assistant_text,
            structured_data=state.assistant_structured_data,
        )
        if state.product_cards:
            await context.insert_message_product_refs(message_id=state.assistant_message_id, cards=state.product_cards)
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            message_id=state.user_message_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            intent=state.router_decision.intent.value if state.router_decision else None,
            tool_args={"thread_id": str(state.session_id)},
            observation_summary="session and messages saved",
        )
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            message_id=state.user_message_id,
            user_id=state.chat_user_id,
            step_name="final_response",
            intent=state.router_decision.intent.value if state.router_decision else None,
            observation_summary=state.assistant_text[:200],
            latency_ms=round((perf_counter() - state.started_at) * 1000),
        )
        yield AgentOutputEvent("done", {})


async def _persist_rag_retrieval_log(context: GraphContext, state: AgentGraphState) -> None:
    if context.insert_rag_retrieval_log is None or state.user_message_id is None:
        return
    search_invocation = next((item for item in reversed(state.tool_results) if item.name == "search_products"), None)
    if search_invocation is None:
        return
    rag_response = search_invocation.result.data
    rag_items = getattr(rag_response, "items", []) if rag_response is not None else []
    search_metadata = getattr(rag_response, "metadata", {}) if rag_response is not None else {}
    candidate_product_ids = [item.product.id for item in rag_items]
    await context.insert_rag_retrieval_log(
        session_id=str(state.session_id),
        message_id=str(state.user_message_id),
        query_text=search_invocation.args.get("query") or state.analysis.get("query") or state.request.message,
        intent=state.analysis.get("intent") or state.action,
        constraints={
            **state.analysis,
            "search_request": search_invocation.args,
            "search_metadata": search_metadata if isinstance(search_metadata, dict) else {},
            "candidate_count": len(candidate_product_ids),
        },
        candidate_product_ids=candidate_product_ids,
        latency_ms=search_invocation.latency_ms,
    )
