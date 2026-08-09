import json
from typing import Any


def envelope(event_type: str, data: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"type": event_type, "data": data or {}}


def sse_event(event_type: str, data: dict[str, Any] | None = None) -> str:
    return f"event: {event_type}\ndata: {json.dumps(envelope(event_type, data), ensure_ascii=False, default=str)}\n\n"


def start_event(*, message_id: str, session_id: str) -> str:
    return sse_event("start", {"message_id": message_id, "session_id": session_id})


def status_event(*, stage: str, text: str) -> str:
    return sse_event("status", {"stage": stage, "text": text})


def message_event(*, content: str, mode: str = "delta") -> str:
    return sse_event("message", {"content": content, "mode": mode})


def cards_event(*, items: list[dict[str, Any]]) -> str:
    return sse_event("cards", {"items": items})


def clarification_event(
    *,
    question: str,
    options: list[str],
    groups: list[dict[str, Any]] | None = None,
    allow_custom: bool | None = None,
) -> str:
    payload: dict[str, Any] = {"question": question, "options": options}
    if groups is not None:
        payload["groups"] = groups
    if allow_custom is not None:
        payload["allow_custom"] = allow_custom
    return sse_event("clarification", payload)


def compare_table_event(*, columns: list[str], rows: list[list[str]], conclusion: str) -> str:
    return sse_event("compare_table", {"columns": columns, "rows": rows, "conclusion": conclusion})


def cart_update_event(*, action: str, message: str, cart: dict[str, Any]) -> str:
    return sse_event("cart_update", {"action": action, "message": message, "cart": cart})


def trace_ref_event(*, trace_id: str) -> str:
    return sse_event("trace_ref", {"trace_id": trace_id})


def done_event() -> str:
    return sse_event("done", {})


def error_event(*, code: str, message: str) -> str:
    return sse_event("error", {"code": code, "message": message})
