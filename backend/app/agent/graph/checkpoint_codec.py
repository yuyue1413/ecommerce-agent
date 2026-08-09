from typing import Any
from uuid import UUID

from app.agent.graph.state import AgentGraphState, AgentOutputEvent, ToolInvocation, ToolRequest
from app.agent.schemas.intent import RouterDecision
from app.agent.tools.base import ToolResult
from app.modules.chat.schemas import ChatCompareTableEvent, ChatStreamRequest
from app.modules.commerce.cart.schemas import CartResponse
from app.modules.search.schemas import RAGSearchResponse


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
    state.router_decision = (
        RouterDecision.model_validate(raw["router_decision"]) if raw.get("router_decision") else None
    )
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
    elif (
        raw.get("name") == "compare_products"
        and isinstance(result.data, dict)
        and isinstance(result.data.get("table"), dict)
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
