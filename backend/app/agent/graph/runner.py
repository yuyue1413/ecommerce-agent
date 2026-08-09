import asyncio
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any
from uuid import UUID

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agent.graph.nodes import (
    CartToolNode,
    ClarifyNode,
    CompareToolNode,
    ComposeNode,
    ConstraintMergeNode,
    ContextNode,
    ExitNode,
    GuardNode,
    ImageUnderstandNode,
    MemoryLoadNode,
    MemoryToolNode,
    MemoryWriteNode,
    RerankNode,
    SearchRequestBuilderNode,
    SearchToolNode,
    UnifiedPlanningNode,
    VisualCategoryInferNode,
    route_after_guard_state,
)
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext, ToolInvocation, ToolRequest
from app.agent.graph.types import LangGraphPayload
from app.agent.schemas.intent import CompareType, RouteIntent, RouterDecision
from app.agent.services.environment_context_service import should_use_environment_context
from app.agent.tools.base import ToolResult
from app.modules.chat.schemas import ChatCompareTableEvent, ChatStreamRequest
from app.modules.commerce.cart_schemas import CartResponse
from app.modules.search.schemas import RAGSearchResponse


class AgentGraphRunner:
    """LangGraph-backed runner for the controlled shopping agent."""

    def __init__(self, *, checkpointer: Any | None = None) -> None:
        self._nodes = {
            "planning": UnifiedPlanningNode(),
            "image_understand": ImageUnderstandNode(),
            "visual_category_infer": VisualCategoryInferNode(),
            "constraint_merge": ConstraintMergeNode(),
            "memory_load": MemoryLoadNode(),
            "context": ContextNode(),
            "clarify": ClarifyNode(),
            "search_request_builder": SearchRequestBuilderNode(),
            "guard": GuardNode(),
            "search_tool": SearchToolNode(),
            "compare_tool": CompareToolNode(),
            "cart_tool": CartToolNode(),
            "memory_tool": MemoryToolNode(),
            "rerank": RerankNode(),
            "memory_write": MemoryWriteNode(),
            "compose": ComposeNode(),
            "exit": ExitNode(),
        }
        self.checkpointer = checkpointer or MemorySaver()
        self.uses_langgraph = True

    async def stream(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        initial_checkpoint_state = _state_to_checkpoint(state)
        event_queue: asyncio.Queue[AgentOutputEvent | Exception | None] = asyncio.Queue()

        async def emit_event(event: AgentOutputEvent) -> None:
            await event_queue.put(event)

        streaming_context = replace(context, emit_event=emit_event)
        graph = self._compile_langgraph(streaming_context, initial_checkpoint_state)
        config = {
            "configurable": {
                "thread_id": str(state.session_id),
                "user_id": str(state.chat_user_id) if state.chat_user_id else "guest",
            }
        }
        if state.request.clarification_answer:
            graph_input = {"state": initial_checkpoint_state, "events": []}
            yield AgentOutputEvent("status", {"stage": "resume_received", "text": "已收到你的选择，正在继续推荐..."})
        else:
            graph_input = {"state": initial_checkpoint_state, "events": []}
            yield AgentOutputEvent("status", {"stage": "checkpoint_load", "text": "正在加载会话线程状态..."})
        yield AgentOutputEvent(
            "status",
            {"stage": self._nodes["planning"].status_stage, "text": self._nodes["planning"].status_text},
        )

        async def run_graph() -> None:
            try:
                async for update in graph.astream(graph_input, config=config, stream_mode="updates"):
                    if "__interrupt__" in update:
                        for event in self._events_from_interrupt(update["__interrupt__"]):
                            await emit_event(event)
                        continue
                    for node_update in update.values():
                        for event in node_update.get("events", []):
                            await emit_event(_event_from_checkpoint(event))
            except Exception as exc:  # noqa: BLE001 - propagate through the SSE iterator
                await event_queue.put(exc)
            finally:
                await event_queue.put(None)

        graph_task = asyncio.create_task(run_graph())
        try:
            while True:
                queued = await event_queue.get()
                if queued is None:
                    break
                if isinstance(queued, Exception):
                    raise queued
                yield queued
        finally:
            if not graph_task.done():
                graph_task.cancel()
            try:
                await graph_task
            except asyncio.CancelledError:
                pass

    def _compile_langgraph(self, context: GraphContext, initial_checkpoint_state: dict[str, Any]):
        builder = StateGraph(LangGraphPayload)
        builder.add_node("planning", self._node_adapter(self._nodes["planning"], context, initial_checkpoint_state))
        builder.add_node(
            "image_understand",
            self._node_adapter(self._nodes["image_understand"], context, initial_checkpoint_state),
        )
        builder.add_node(
            "constraint_merge",
            self._node_adapter(self._nodes["constraint_merge"], context, initial_checkpoint_state),
        )
        builder.add_node(
            "visual_category_infer",
            self._node_adapter(self._nodes["visual_category_infer"], context, initial_checkpoint_state),
        )
        builder.add_node(
            "memory_load",
            self._node_adapter(self._nodes["memory_load"], context, initial_checkpoint_state),
        )
        builder.add_node("context", self._node_adapter(self._nodes["context"], context, initial_checkpoint_state))
        builder.add_node("clarify", self._node_adapter(self._nodes["clarify"], context, initial_checkpoint_state))
        builder.add_node(
            "search_request_builder",
            self._node_adapter(self._nodes["search_request_builder"], context, initial_checkpoint_state),
        )
        builder.add_node("guard", self._node_adapter(self._nodes["guard"], context, initial_checkpoint_state))
        builder.add_node(
            "search_tool",
            self._node_adapter(self._nodes["search_tool"], context, initial_checkpoint_state),
        )
        builder.add_node(
            "compare_tool",
            self._node_adapter(self._nodes["compare_tool"], context, initial_checkpoint_state),
        )
        builder.add_node("cart_tool", self._node_adapter(self._nodes["cart_tool"], context, initial_checkpoint_state))
        builder.add_node(
            "memory_tool",
            self._node_adapter(self._nodes["memory_tool"], context, initial_checkpoint_state),
        )
        builder.add_node("rerank", self._node_adapter(self._nodes["rerank"], context, initial_checkpoint_state))
        builder.add_node(
            "memory_write",
            self._node_adapter(self._nodes["memory_write"], context, initial_checkpoint_state),
        )
        builder.add_node("compose", self._node_adapter(self._nodes["compose"], context, initial_checkpoint_state))
        builder.add_node("exit", self._node_adapter(self._nodes["exit"], context, initial_checkpoint_state))

        builder.add_edge(START, "planning")
        builder.add_conditional_edges(
            "planning",
            _route_after_planning,
            {
                "compose": "compose",
                "image_understand": "image_understand",
                "memory_load": "memory_load",
                "constraint_merge": "constraint_merge",
                "search_request_builder": "search_request_builder",
                "guard": "guard",
                "clarify": "clarify",
            },
        )
        builder.add_conditional_edges(
            "memory_load",
            _route_after_memory,
            {
                "context": "context",
                "constraint_merge": "constraint_merge",
                "search_request_builder": "search_request_builder",
            },
        )
        builder.add_conditional_edges(
            "context",
            _route_after_context,
            {
                "constraint_merge": "constraint_merge",
                "search_request_builder": "search_request_builder",
            },
        )
        builder.add_conditional_edges(
            "image_understand",
            _route_after_image_understand,
            {
                "compose": "compose",
                "visual_category_infer": "visual_category_infer",
            },
        )
        builder.add_edge("visual_category_infer", "constraint_merge")
        builder.add_conditional_edges(
            "constraint_merge",
            _route_after_constraints,
            {
                "clarify": "clarify",
                "search_request_builder": "search_request_builder",
                "guard": "guard",
                "compose": "compose",
            },
        )
        builder.add_conditional_edges(
            "clarify",
            _route_after_clarify,
            {
                "search_request_builder": "search_request_builder",
                "guard": "guard",
                "compose": "compose",
            },
        )
        builder.add_conditional_edges(
            "search_request_builder",
            _route_after_search_request_builder,
            {
                "guard": "guard",
                "compose": "compose",
            },
        )
        builder.add_conditional_edges(
            "guard",
            _route_after_guard,
            {
                "search_tool": "search_tool",
                "compare_tool": "compare_tool",
                "cart_tool": "cart_tool",
                "memory_tool": "memory_tool",
                "compose": "compose",
            },
        )
        builder.add_edge("search_tool", "rerank")
        builder.add_edge("rerank", "compose")
        builder.add_edge("compare_tool", "compose")
        builder.add_edge("cart_tool", "compose")
        builder.add_edge("memory_tool", "memory_write")
        builder.add_edge("memory_write", "compose")
        builder.add_edge("compose", "exit")
        builder.add_edge("exit", END)
        return builder.compile(checkpointer=self.checkpointer)

    def _node_adapter(self, node, context: GraphContext, initial_checkpoint_state: dict[str, Any]):
        async def run(payload: LangGraphPayload) -> LangGraphPayload:
            state = _state_from_checkpoint(payload.get("state") or initial_checkpoint_state)
            events = [] if node is self._nodes["planning"] else [
                AgentOutputEvent("status", {"stage": node.status_stage, "text": node.status_text})
            ]
            if context.emit_event is not None:
                for event in events:
                    await context.emit_event(event)
                events = []
            async for event in node.run(context, state):
                if context.emit_event is not None:
                    await context.emit_event(event)
                else:
                    events.append(event)
            return {"state": _state_to_checkpoint(state), "events": [_event_to_checkpoint(event) for event in events]}

        return run

    def _events_from_interrupt(self, interrupts: Any) -> list[AgentOutputEvent]:
        events: list[AgentOutputEvent] = [
            AgentOutputEvent("status", {"stage": "interrupt_waiting", "text": "正在等待你的选择..."})
        ]
        for item in interrupts:
            payload = getattr(item, "value", item)
            if isinstance(payload, dict) and "question" in payload:
                events.append(AgentOutputEvent("message", {"content": payload["question"], "mode": "delta"}))
                events.append(AgentOutputEvent("clarification", payload))
        events.append(AgentOutputEvent("done", {}))
        return events


def _route_after_guard(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    return route_after_guard_state(state)


def _route_after_planning(payload: LangGraphPayload) -> str:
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
    if state.router_decision and state.router_decision.intent in {RouteIntent.STATIC_RESPONSE, RouteIntent.OUT_OF_SCOPE}:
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


def _route_after_image_understand(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.guard_block_reason == "image_unavailable":
        return "compose"
    return "visual_category_infer"


def _route_after_constraints(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.guard_block_reason:
        return "compose"
    if state.action == "clarify" and not state.clarification_completed:
        return "clarify"
    if state.action == "shopping":
        return "search_request_builder"
    return "guard"


def _route_after_clarify(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.pending_clarification and not state.clarification_completed:
        return "compose"
    if state.action == "clarify" and not state.clarification_completed:
        return "compose"
    if state.router_decision and state.router_decision.intent == RouteIntent.SHOPPING:
        return "search_request_builder"
    return "guard"


def _route_after_memory(payload: LangGraphPayload) -> str:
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


def _route_after_context(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    plan = state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    if str(plan.get("next_route") or "").strip() == "shopping_text":
        return "search_request_builder"
    return "constraint_merge"


def _route_after_search_request_builder(payload: LangGraphPayload) -> str:
    state = _state_from_checkpoint(payload.get("state") or {})
    if state.guard_block_reason or not state.tool_requests:
        return "compose"
    return "guard"


def _event_to_checkpoint(event: AgentOutputEvent) -> dict[str, Any]:
    return {"kind": event.kind, "data": _jsonable(event.data)}


def _event_from_checkpoint(raw: dict[str, Any] | AgentOutputEvent) -> AgentOutputEvent:
    if isinstance(raw, AgentOutputEvent):
        return raw
    return AgentOutputEvent(kind=raw.get("kind", ""), data=raw.get("data") or {})


def _state_to_checkpoint(state: AgentGraphState) -> dict[str, Any]:
    return {
        "request": state.request.model_dump(mode="json"),
        "session_id": str(state.session_id),
        "trace_id": state.trace_id,
        "response_message_id": state.response_message_id,
        "chat_user_id": str(state.chat_user_id) if state.chat_user_id else None,
        "cart_user_id": str(state.cart_user_id) if state.cart_user_id else None,
        "previous_state": _jsonable(state.previous_state),
        "started_at": state.started_at,
        "router_decision": state.router_decision.model_dump(mode="json") if state.router_decision else None,
        "analysis": _jsonable(state.analysis),
        "search_rewrite": _jsonable(state.search_rewrite),
        "effective_constraints": _jsonable(state.effective_constraints),
        "constraint_conflicts": _jsonable(state.constraint_conflicts),
        "facet_assessment": _jsonable(state.facet_assessment),
        "ranked_products": _jsonable(state.ranked_products),
        "no_result": _jsonable(state.no_result),
        "current_state": _jsonable(state.current_state),
        "action": state.action,
        "allowed_tools": list(state.allowed_tools),
        "tool_requests": [{"name": item.name, "args": _jsonable(item.args)} for item in state.tool_requests],
        "tool_results": [
            {
                "name": item.name,
                "args": _jsonable(item.args),
                "result": item.result.model_dump(mode="json")
                if hasattr(item.result, "model_dump")
                else _jsonable(item.result),
                "latency_ms": item.latency_ms,
            }
            for item in state.tool_results
        ],
        "assistant_text": state.assistant_text,
        "assistant_structured_data": _jsonable(state.assistant_structured_data),
        "product_cards": _jsonable(state.product_cards),
        "context_items": _jsonable(state.context_items),
        "user_message_id": str(state.user_message_id) if state.user_message_id else None,
        "assistant_message_id": str(state.assistant_message_id) if state.assistant_message_id else None,
        "guard_block_reason": state.guard_block_reason,
        "memory_preferences": _jsonable(state.memory_preferences),
        "memory_candidates": _jsonable(state.memory_candidates),
        "context_snapshot": _jsonable(state.context_snapshot),
        "pending_clarification": _jsonable(state.pending_clarification),
        "clarification_rounds": state.clarification_rounds,
        "clarification_completed": state.clarification_completed,
        "clarification_answer_summary": state.clarification_answer_summary,
        "max_tool_calls": state.max_tool_calls,
        "max_search_attempts": state.max_search_attempts,
    }


def _state_from_checkpoint(raw: dict[str, Any] | AgentGraphState) -> AgentGraphState:
    if isinstance(raw, AgentGraphState):
        return raw
    state = AgentGraphState(
        request=ChatStreamRequest.model_validate(raw["request"]),
        session_id=UUID(raw["session_id"]),
        trace_id=raw["trace_id"],
        response_message_id=raw["response_message_id"],
        chat_user_id=_optional_uuid(raw.get("chat_user_id")),
        cart_user_id=_optional_uuid(raw.get("cart_user_id")),
        previous_state=raw.get("previous_state") or {},
    )
    state.started_at = raw.get("started_at", state.started_at)
    state.router_decision = RouterDecision.model_validate(raw["router_decision"]) if raw.get("router_decision") else None
    state.analysis = raw.get("analysis") or {}
    state.search_rewrite = raw.get("search_rewrite") or {}
    state.effective_constraints = raw.get("effective_constraints") or {}
    state.constraint_conflicts = list(raw.get("constraint_conflicts") or [])
    state.facet_assessment = raw.get("facet_assessment") or {}
    state.ranked_products = list(raw.get("ranked_products") or [])
    state.no_result = raw.get("no_result")
    state.current_state = raw.get("current_state") or {}
    state.action = raw.get("action") or ""
    state.allowed_tools = list(raw.get("allowed_tools") or [])
    state.tool_requests = [
        ToolRequest(name=item["name"], args=item.get("args") or {}) for item in raw.get("tool_requests") or []
    ]
    state.tool_results = [_tool_invocation_from_checkpoint(item) for item in raw.get("tool_results") or []]
    state.assistant_text = raw.get("assistant_text") or ""
    state.assistant_structured_data = raw.get("assistant_structured_data") or {}
    state.product_cards = list(raw.get("product_cards") or [])
    state.context_items = list(raw.get("context_items") or [])
    state.user_message_id = _optional_uuid(raw.get("user_message_id"))
    state.assistant_message_id = _optional_uuid(raw.get("assistant_message_id"))
    state.guard_block_reason = raw.get("guard_block_reason")
    state.memory_preferences = list(raw.get("memory_preferences") or [])
    state.memory_candidates = list(raw.get("memory_candidates") or [])
    state.context_snapshot = raw.get("context_snapshot") or {}
    state.pending_clarification = raw.get("pending_clarification")
    state.clarification_rounds = int(raw.get("clarification_rounds") or 0)
    state.clarification_completed = bool(raw.get("clarification_completed"))
    state.clarification_answer_summary = raw.get("clarification_answer_summary")
    state.max_tool_calls = int(raw.get("max_tool_calls") or 5)
    state.max_search_attempts = int(raw.get("max_search_attempts") or 2)
    return state


def _tool_invocation_from_checkpoint(raw: dict[str, Any]) -> ToolInvocation:
    result_raw = raw.get("result") or {}
    result = ToolResult.model_validate(result_raw)
    if raw.get("name") == "search_products" and isinstance(result.data, dict):
        result.data = RAGSearchResponse.model_validate(result.data)
    elif raw.get("name") in {"add_to_cart", "get_cart", "update_cart_item", "delete_cart_item"} and isinstance(
        result.data, dict
    ):
        result.data = CartResponse.model_validate(result.data)
    elif raw.get("name") == "compare_products" and isinstance(result.data, dict) and isinstance(
        result.data.get("table"), dict
    ):
        result.data["table"] = ChatCompareTableEvent.model_validate(result.data["table"])
    return ToolInvocation(
        name=raw.get("name") or "",
        args=raw.get("args") or {},
        result=result,
        latency_ms=raw.get("latency_ms"),
    )


def _optional_uuid(value: Any) -> UUID | None:
    return UUID(str(value)) if value else None


def _jsonable(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, UUID):
        return str(value)
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    return str(value)
