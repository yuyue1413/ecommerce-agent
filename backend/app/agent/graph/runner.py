import asyncio
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from app.agent.graph.checkpoint_codec import (
    _event_from_checkpoint,
    _event_to_checkpoint,
    _state_from_checkpoint,
    _state_to_checkpoint,
)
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
)
from app.agent.graph.routing import (
    route_after_clarify as _route_after_clarify,
    route_after_constraints as _route_after_constraints,
    route_after_context as _route_after_context,
    route_after_guard as _route_after_guard,
    route_after_image_understand as _route_after_image_understand,
    route_after_memory as _route_after_memory,
    route_after_planning as _route_after_planning,
    route_after_search_request_builder as _route_after_search_request_builder,
)
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.graph.types import LangGraphPayload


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
            events = (
                []
                if node is self._nodes["planning"]
                else [AgentOutputEvent("status", {"stage": node.status_stage, "text": node.status_text})]
            )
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
