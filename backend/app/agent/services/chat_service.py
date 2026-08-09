from collections.abc import AsyncIterator
from uuid import UUID, uuid4
import logging

from fastapi import HTTPException

from app.agent.errors import AgentError
from app.agent.graph.checkpoint import build_langgraph_checkpointer
from app.agent.graph.runner import AgentGraphRunner
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.tools.catalog import (
    AddToCartTool,
    CompareProductsTool,
    DeleteCartItemTool,
    GetCartTool,
    GetProductDetailTool,
    SearchProductsTool,
    UpdateCartItemTool,
)
from app.agent.tools.context import GetExternalContextTool, GetLocationTool, GetTimeTool, GetWeatherTool
from app.agent.tools.memory import DeleteUserMemoryTool, GetUserMemoryTool, SaveUserMemoryTool, SearchSessionStateTool
from app.agent.tools.registry import ToolRegistry
from app.modules.chat.repository import (
    ensure_chat_session,
    fetch_chat_session_state,
    insert_chat_message,
    insert_message_product_refs,
    update_chat_session_state,
)
from app.core.errors import DatabaseUnavailableError
from app.modules.search.rag_repository import insert_rag_retrieval_log
from app.modules.chat.schemas import ChatStreamRequest
from app.agent.services.llm_service import get_llm_client
from app.modules.commerce.cart.service import add_cart_item, delete_cart_item, list_cart_items, update_cart_item
from app.agent.services.llm_service import LLMUnavailableError
from app.modules.catalog.product_service import fetch_products_by_ids_or_names
from app.modules.search.rag_service import search_products
from app.modules.chat.sse_event_builder import (
    cards_event,
    cart_update_event,
    clarification_event,
    compare_table_event,
    done_event,
    error_event,
    message_event,
    start_event,
    status_event,
    trace_ref_event,
)
from app.agent.services.trace_service import record_agent_trace_step
from app.core.config import get_settings

logger = logging.getLogger(__name__)

_agent_graph_runner: AgentGraphRunner | None = None


async def stream_chat_events(*, request: ChatStreamRequest, base_url: str) -> AsyncIterator[str]:
    trace_enabled = get_settings().enable_debug_trace_api
    trace_id = f"tr_{uuid4().hex}" if trace_enabled else ""
    record_trace = record_agent_trace_step if trace_enabled else _skip_agent_trace_step
    session_id = _session_uuid(request.session_id)
    response_message_id = f"m_{uuid4().hex[:12]}"
    chat_user_id: UUID | None = None
    state: AgentGraphState | None = None

    try:
        yield start_event(message_id=response_message_id, session_id=str(session_id))
        if trace_enabled:
            yield trace_ref_event(trace_id=trace_id)

        chat_user_id = _resolve_chat_user_id(request.user_id)
        previous_state = {}
        if chat_user_id is not None:
            previous_state = await fetch_chat_session_state(session_id=session_id)
            await ensure_chat_session(session_id=session_id, user_id=chat_user_id, current_state=previous_state)
        await record_trace(
            trace_id=trace_id,
            session_id=session_id,
            user_id=chat_user_id,
            step_name="request_received",
            tool_args={
                "message": request.message,
                "user_id": request.user_id,
                "attachment_count": len(request.attachments),
                "input_modalities": _input_modalities(request),
            },
        )
        await record_trace(
            trace_id=trace_id,
            session_id=session_id,
            user_id=chat_user_id,
            step_name="sse_emit",
            observation_summary="start, trace_ref" if trace_enabled else "start",
        )
        state = AgentGraphState(
            request=request,
            session_id=session_id,
            trace_id=trace_id,
            response_message_id=response_message_id,
            chat_user_id=chat_user_id,
            cart_user_id=_authenticated_cart_user_id(request.user_id),
            previous_state=previous_state,
        )
        context = GraphContext(
            base_url=base_url,
            registry=_build_tool_registry(),
            record_trace=record_trace,
            ensure_chat_session=ensure_chat_session if chat_user_id is not None else _guest_ensure_chat_session,
            insert_chat_message=insert_chat_message if chat_user_id is not None else _guest_insert_chat_message,
            update_chat_session_state=update_chat_session_state
            if chat_user_id is not None
            else _guest_update_chat_session_state,
            insert_message_product_refs=insert_message_product_refs
            if chat_user_id is not None
            else _guest_insert_message_product_refs,
            insert_rag_retrieval_log=insert_rag_retrieval_log if chat_user_id is not None else None,
            llm_complete_json=get_llm_client().complete_json,
            client_context=_client_context(request),
        )

        async for event in (await _get_agent_graph_runner()).stream(context, state):
            yield _to_sse(event)
    except HTTPException as exc:
        detail = exc.detail if isinstance(exc.detail, dict) else {"code": "HTTP_ERROR", "message": str(exc.detail)}
        await _record_error(
            record_trace=record_trace,
            trace_id=trace_id,
            session_id=session_id,
            message_id=state.user_message_id if state else None,
            user_id=chat_user_id,
            code=detail.get("code", "HTTP_ERROR"),
            message=detail.get("message", "Request failed"),
        )
        yield error_event(code=detail.get("code", "HTTP_ERROR"), message=detail.get("message", "Request failed"))
    except (DatabaseUnavailableError, LLMUnavailableError) as exc:
        code = "LLM_UNAVAILABLE" if isinstance(exc, LLMUnavailableError) else "DATABASE_UNAVAILABLE"
        message = "LLM service is unavailable" if isinstance(exc, LLMUnavailableError) else "Database is unavailable"
        logger.warning("Chat stream failed: %s", exc)
        await _record_error(
            record_trace=record_trace,
            trace_id=trace_id,
            session_id=session_id,
            message_id=state.user_message_id if state else None,
            user_id=chat_user_id,
            code=code,
            message=message,
        )
        yield error_event(code=code, message=message)
    except AgentError as exc:
        logger.warning("Agent graph failed: %s", exc)
        await _record_error(
            record_trace=record_trace,
            trace_id=trace_id,
            session_id=session_id,
            message_id=state.user_message_id if state else None,
            user_id=chat_user_id,
            code="AGENT_ERROR",
            message=str(exc) or "Agent graph failed",
        )
        yield error_event(code="AGENT_ERROR", message=str(exc) or "Agent graph failed")
    except Exception as exc:
        logger.exception("Unhandled chat stream error: %s", exc)
        await _record_error(
            record_trace=record_trace,
            trace_id=trace_id,
            session_id=session_id,
            message_id=state.user_message_id if state else None,
            user_id=chat_user_id,
            code="INTERNAL_ERROR",
            message=str(exc) or "Chat stream failed",
        )
        yield error_event(code="INTERNAL_ERROR", message=str(exc) or "Chat stream failed")


def _to_sse(event: AgentOutputEvent) -> str:
    if event.kind == "status":
        return status_event(stage=event.data["stage"], text=event.data["text"])
    if event.kind == "message":
        return message_event(content=event.data["content"], mode=event.data.get("mode", "delta"))
    if event.kind == "cards":
        return cards_event(items=event.data["items"])
    if event.kind == "clarification":
        return clarification_event(
            question=event.data["question"],
            options=event.data.get("options", []),
            groups=event.data.get("groups"),
            allow_custom=event.data.get("allow_custom"),
        )
    if event.kind == "compare_table":
        return compare_table_event(
            columns=event.data["columns"], rows=event.data["rows"], conclusion=event.data["conclusion"]
        )
    if event.kind == "cart_update":
        return cart_update_event(action=event.data["action"], message=event.data["message"], cart=event.data["cart"])
    if event.kind == "done":
        return done_event()
    if event.kind == "error":
        return error_event(code=event.data["code"], message=event.data["message"])
    return status_event(stage="unknown", text=f"Ignored unknown agent event: {event.kind}")


def _build_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(SearchProductsTool(search_products_func=search_products))
    registry.register(GetProductDetailTool())
    registry.register(CompareProductsTool(fetch_products_func=fetch_products_by_ids_or_names))
    registry.register(GetCartTool(list_cart_items_func=list_cart_items))
    registry.register(AddToCartTool(add_cart_item_func=add_cart_item))
    registry.register(UpdateCartItemTool(update_cart_item_func=update_cart_item))
    registry.register(DeleteCartItemTool(delete_cart_item_func=delete_cart_item))
    registry.register(GetTimeTool())
    registry.register(GetLocationTool())
    registry.register(GetWeatherTool())
    registry.register(GetExternalContextTool())
    registry.register(GetUserMemoryTool())
    registry.register(SaveUserMemoryTool())
    registry.register(DeleteUserMemoryTool())
    registry.register(SearchSessionStateTool())
    return registry


async def _get_agent_graph_runner() -> AgentGraphRunner:
    global _agent_graph_runner
    if _agent_graph_runner is None:
        _agent_graph_runner = AgentGraphRunner(checkpointer=await build_langgraph_checkpointer())
    return _agent_graph_runner


def _client_context(request: ChatStreamRequest) -> dict:
    return {
        "location_city": request.location_city,
        "location_lat": request.location_lat,
        "location_lng": request.location_lng,
        "client_timezone": request.client_timezone,
        "attachments": [item.model_dump(mode="json") for item in request.attachments],
    }


def _input_modalities(request: ChatStreamRequest) -> list[str]:
    modalities = ["text"] if request.message.strip() else []
    if any(item.type == "image" for item in request.attachments):
        modalities.append("image")
    return modalities


async def _record_error(
    *,
    record_trace,
    trace_id: str,
    session_id: UUID,
    message_id: UUID | None,
    user_id: UUID | None,
    code: str,
    message: str,
) -> None:
    await record_trace(
        trace_id=trace_id,
        session_id=session_id,
        message_id=message_id,
        user_id=user_id,
        step_name="error",
        status="error",
        error_code=code,
        error_message=message,
    )


async def _skip_agent_trace_step(**kwargs) -> None:
    return None


def _session_uuid(session_id: str | None) -> UUID:
    if not session_id:
        return uuid4()
    try:
        return UUID(session_id)
    except ValueError:
        return uuid4()


def _resolve_chat_user_id(user_id: str) -> UUID | None:
    try:
        return UUID(user_id)
    except ValueError:
        return None


def _authenticated_cart_user_id(user_id: str) -> UUID | None:
    try:
        return UUID(user_id)
    except ValueError:
        return None


async def _guest_ensure_chat_session(**kwargs) -> None:
    return None


async def _guest_insert_chat_message(**kwargs) -> UUID:
    return uuid4()


async def _guest_update_chat_session_state(**kwargs) -> None:
    return None


async def _guest_insert_message_product_refs(**kwargs) -> None:
    return None
