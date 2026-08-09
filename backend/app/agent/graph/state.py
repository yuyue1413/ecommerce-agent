from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, field
from time import perf_counter
from typing import Any
from uuid import UUID

from app.agent.tools.registry import ToolRegistry
from app.modules.chat.schemas import ChatStreamRequest
from app.agent.schemas.intent import RouterDecision


@dataclass(slots=True)
class AgentOutputEvent:
    kind: str
    data: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class GraphContext:
    base_url: str
    registry: ToolRegistry
    record_trace: Callable[..., Awaitable[None]]
    ensure_chat_session: Callable[..., Awaitable[None]]
    insert_chat_message: Callable[..., Awaitable[UUID]]
    update_chat_session_state: Callable[..., Awaitable[None]]
    insert_message_product_refs: Callable[..., Awaitable[None]]
    insert_rag_retrieval_log: Callable[..., Awaitable[None]] | None = None
    llm_stream_chat: Callable[[list[dict[str, str]]], AsyncIterator[str]] | None = None
    llm_complete_json: Callable[[list[dict[str, str]]], Awaitable[dict[str, Any]]] | None = None
    client_context: dict[str, Any] = field(default_factory=dict)
    emit_event: Callable[[AgentOutputEvent], Awaitable[None]] | None = None


@dataclass(slots=True)
class ToolRequest:
    name: str
    args: dict[str, Any]


@dataclass(slots=True)
class ToolInvocation:
    name: str
    args: dict[str, Any]
    result: Any
    latency_ms: int | None = None


@dataclass(slots=True)
class AgentGraphState:
    request: ChatStreamRequest
    session_id: UUID
    trace_id: str
    response_message_id: str
    chat_user_id: UUID | None
    cart_user_id: UUID | None
    previous_state: dict[str, Any]
    started_at: float = field(default_factory=perf_counter)
    router_decision: RouterDecision | None = None
    analysis: dict[str, Any] = field(default_factory=dict)
    search_rewrite: dict[str, Any] = field(default_factory=dict)
    effective_constraints: dict[str, Any] = field(default_factory=dict)
    constraint_conflicts: list[dict[str, Any]] = field(default_factory=list)
    facet_assessment: dict[str, Any] = field(default_factory=dict)
    ranked_products: list[dict[str, Any]] = field(default_factory=list)
    no_result: dict[str, Any] | None = None
    current_state: dict[str, Any] = field(default_factory=dict)
    action: str = ""
    allowed_tools: list[str] = field(default_factory=list)
    tool_requests: list[ToolRequest] = field(default_factory=list)
    tool_results: list[ToolInvocation] = field(default_factory=list)
    assistant_text: str = ""
    assistant_structured_data: dict[str, Any] = field(default_factory=dict)
    product_cards: list[dict[str, Any]] = field(default_factory=list)
    context_items: list[dict[str, Any]] = field(default_factory=list)
    user_message_id: UUID | None = None
    assistant_message_id: UUID | None = None
    guard_block_reason: str | None = None
    memory_preferences: list[dict[str, Any]] = field(default_factory=list)
    memory_candidates: list[dict[str, Any]] = field(default_factory=list)
    context_snapshot: dict[str, Any] = field(default_factory=dict)
    pending_clarification: dict[str, Any] | None = None
    clarification_rounds: int = 0
    clarification_completed: bool = False
    clarification_answer_summary: str | None = None
    max_tool_calls: int = 5
    max_search_attempts: int = 2
