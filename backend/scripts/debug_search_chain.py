from __future__ import annotations

import argparse
import asyncio
import json
import re
import shutil
import sys
import traceback
from dataclasses import is_dataclass, asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from time import perf_counter
from typing import Any
from uuid import UUID, uuid4


try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_ROOT / ".env")
except Exception:
    pass


from app.agent.graph.nodes.compose import ComposeNode  # noqa: E402
from app.agent.graph.nodes.constraint import ConstraintMergeNode  # noqa: E402
from app.agent.graph.nodes.guard import GuardNode  # noqa: E402
from app.agent.graph.nodes.image_understand import ImageUnderstandNode  # noqa: E402
from app.agent.graph.nodes.rerank import RerankNode  # noqa: E402
from app.agent.graph.nodes.search_request_builder import SearchRequestBuilderNode  # noqa: E402
from app.agent.graph.nodes.tools import SearchToolNode  # noqa: E402
from app.agent.graph.nodes.unified_planning import UnifiedPlanningNode  # noqa: E402
from app.agent.graph.nodes.visual_category import VisualCategoryInferNode  # noqa: E402
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext  # noqa: E402
from app.agent.services.llm_service import get_llm_client  # noqa: E402
from app.agent.tools.registry import build_default_tool_registry  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.modules.chat.schemas import ChatAttachment, ChatStreamRequest  # noqa: E402


DEFAULT_QUESTIONS = [
    "推荐300元以内适合通勤的衬衫，最好不容易皱",
    "想买控油清爽的洗面奶，不要酒精，适合油皮",
    "预算4000以内，拍照好一点的手机，日常用",
    "敏感肌能用的保湿面霜，尽量温和一点",
    "夏天通勤用的防晒，最好清爽不油腻",
]


DEFAULT_IMAGE_CASES = [
    {
        "question": "看这张图，帮我找同款或相似的精华，最好适合夜间修护。",
        "image": "1.jpg",
        "label": "image_case_1_estee_lauder_style_serum",
    },
    {
        "question": "这张图里的红色泵头精华，想找相似包装和功效方向的护肤品。",
        "image": "2.jpg",
        "label": "image_case_2_red_pump_serum",
    },
    {
        "question": "参考这张黑银瓶身的精华，帮我推荐同款风格或相似精华。",
        "image": "3.jpg",
        "label": "image_case_3_black_silver_serum",
    },
]


class TraceCollector:
    def __init__(self) -> None:
        self.items: list[dict[str, Any]] = []

    async def record_trace(self, **kwargs: Any) -> None:
        self.items.append(_jsonable(kwargs))


async def _noop(*args: Any, **kwargs: Any) -> None:
    return None


async def _fake_insert_chat_message(*args: Any, **kwargs: Any) -> UUID:
    return uuid4()


def _llm_hooks() -> tuple[Any, Any]:
    client = get_llm_client()

    async def complete_json(messages: list[dict[str, str]]) -> dict[str, Any]:
        return await client.complete_json(messages)

    async def stream_chat(messages: list[dict[str, str]]):
        async for delta in client.stream_chat(messages):
            yield delta

    return complete_json, stream_chat


async def _drain(node: Any, context: GraphContext, state: AgentGraphState) -> list[AgentOutputEvent]:
    events: list[AgentOutputEvent] = []
    async for event in node.run(context, state):
        events.append(event)
    return events


async def _drain_with_timeout(
    node: Any,
    context: GraphContext,
    state: AgentGraphState,
    *,
    timeout_seconds: float,
) -> list[AgentOutputEvent]:
    try:
        return await asyncio.wait_for(_drain(node, context, state), timeout=timeout_seconds)
    except TimeoutError as exc:
        raise TimeoutError(f"{node.__class__.__name__} timed out after {timeout_seconds}s") from exc


async def _run_timed_node(
    label: str,
    node: Any,
    context: GraphContext,
    state: AgentGraphState,
    *,
    timeout_seconds: float,
    node_timings: dict[str, float],
) -> list[AgentOutputEvent]:
    started = perf_counter()
    try:
        return await _drain_with_timeout(node, context, state, timeout_seconds=timeout_seconds)
    finally:
        node_timings[label] = round((perf_counter() - started) * 1000, 2)


async def _run_image_understand_or_timeout(
    context: GraphContext,
    state: AgentGraphState,
    *,
    timeout_seconds: float,
    node_timings: dict[str, float],
) -> list[AgentOutputEvent]:
    started = perf_counter()
    try:
        return await _drain_with_timeout(
            ImageUnderstandNode(),
            context,
            state,
            timeout_seconds=timeout_seconds,
        )
    except TimeoutError as exc:
        elapsed_ms = round((perf_counter() - started) * 1000)
        image_refs = _valid_image_refs_for_debug(state)
        result = {
            "enabled": True,
            "used": False,
            "reason": "vision_llm_timeout",
            "error_code": "TimeoutError",
            "error": str(exc),
            "image_refs": image_refs,
            "visual_terms": [],
            "visual_attributes": {},
            "image_intent": state.analysis.get("image_intent")
            or (
                (state.analysis.get("execution_plan") or {}).get("image_intent")
                if isinstance(state.analysis.get("execution_plan"), dict)
                else None
            )
            or "same_product",
            "same_product_likelihood": None,
            "style_summary": None,
            "source": "debug_search_chain_timeout",
        }
        state.analysis["image_understanding"] = result
        state.analysis["image_understanding_warning"] = "vision_llm_timeout"
        state.analysis["image_refs"] = image_refs
        state.analysis["image_intent"] = result["image_intent"]
        state.current_state["image_understanding"] = result
        state.current_state["image_understanding_warning"] = "vision_llm_timeout"
        state.current_state["image_intent"] = result["image_intent"]
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name="image_understand",
            status="error",
            latency_ms=elapsed_ms,
            tool_args={
                "image_ref_count": len(image_refs),
                "enabled": True,
                "used": False,
                "reason": "vision_llm_timeout",
                "error_code": "TimeoutError",
            },
            error_code="TimeoutError",
            error_message=str(exc),
            observation_summary="vision_llm_timeout; continuing with image vector and visual-text fallback",
        )
        return []
    finally:
        node_timings["ImageUnderstandNode"] = round((perf_counter() - started) * 1000, 2)


async def _compose_or_fallback(
    context: GraphContext,
    state: AgentGraphState,
    *,
    timeout_seconds: float,
) -> list[AgentOutputEvent]:
    try:
        return await _drain_with_timeout(ComposeNode(), context, state, timeout_seconds=timeout_seconds)
    except TimeoutError as exc:
        if "ComposeNode timed out" not in str(exc):
            raise
        state.assistant_text = _debug_compose_fallback(state)
        state.assistant_structured_data = {
            **(state.assistant_structured_data or {}),
            "debug_compose_fallback": {"reason": "compose_timeout"},
        }
        return [AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})]


async def _compose_timed(
    context: GraphContext,
    state: AgentGraphState,
    *,
    timeout_seconds: float,
    node_timings: dict[str, float],
) -> list[AgentOutputEvent]:
    started = perf_counter()
    try:
        return await _compose_or_fallback(context, state, timeout_seconds=timeout_seconds)
    finally:
        node_timings["ComposeNode"] = round((perf_counter() - started) * 1000, 2)


def _new_state(
    question: str,
    *,
    base_url: str,
    previous_state: dict[str, Any] | None = None,
    attachments: list[ChatAttachment] | None = None,
) -> AgentGraphState:
    session_id = uuid4()
    return AgentGraphState(
        request=ChatStreamRequest(
            message=question,
            session_id=str(session_id),
            user_id="debug-search-chain",
            attachments=attachments or [],
        ),
        session_id=session_id,
        trace_id=f"debug-{uuid4().hex[:12]}",
        response_message_id=str(uuid4()),
        chat_user_id=None,
        cart_user_id=None,
        previous_state=previous_state or {},
    )


def _debug_attachment_for_image(image_name: str, *, base_url: str) -> ChatAttachment:
    source = (BACKEND_ROOT / "var" / image_name).resolve()
    if not source.exists() or not source.is_file():
        raise FileNotFoundError(f"debug image not found: {source}")

    user_id = "debug-search-chain"
    attachment_id = f"debug_{source.stem}"
    target_dir = _chat_attachment_storage_root() / user_id
    target_dir.mkdir(parents=True, exist_ok=True)
    target_file = target_dir / f"{attachment_id}{source.suffix.lower()}"
    target_meta = target_dir / f"{attachment_id}.json"
    if not target_file.exists() or target_file.read_bytes() != source.read_bytes():
        shutil.copyfile(source, target_file)
    target_meta.write_text(
        json.dumps(
            {
                "id": attachment_id,
                "filename": source.name,
                "mime_type": _mime_type_for_path(source),
                "path": target_file.name,
                "user_id": user_id,
                "source": "debug_search_chain",
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return ChatAttachment(
        id=attachment_id,
        type="image",
        url=f"{base_url.rstrip('/')}/api/chat/attachments/{attachment_id}?user_id={user_id}",
        mime_type=_mime_type_for_path(source),
        source="debug_search_chain",
    )


def _chat_attachment_storage_root() -> Path:
    raw = Path(get_settings().chat_attachment_storage_dir)
    return (raw if raw.is_absolute() else BACKEND_ROOT / raw).resolve()


def _mime_type_for_path(path: Path) -> str:
    return {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }.get(path.suffix.lower(), "image/jpeg")


async def _run_case(
    question: str,
    *,
    base_url: str,
    planning_timeout: float,
    image_timeout: float,
    search_timeout: float,
    compose_timeout: float,
    attachments: list[ChatAttachment] | None = None,
    case_label: str | None = None,
) -> dict[str, Any]:
    case_started = perf_counter()
    traces = TraceCollector()
    complete_json, stream_chat = _llm_hooks()
    context = GraphContext(
        base_url=base_url,
        registry=build_default_tool_registry(),
        record_trace=traces.record_trace,
        ensure_chat_session=_noop,
        insert_chat_message=_fake_insert_chat_message,
        update_chat_session_state=_noop,
        insert_message_product_refs=_noop,
        insert_rag_retrieval_log=_noop,
        llm_complete_json=complete_json,
        llm_stream_chat=stream_chat,
        client_context={"debug_script": "debug_search_chain"},
    )
    state = _new_state(question, base_url=base_url, attachments=attachments)
    events: list[AgentOutputEvent] = []
    error: dict[str, Any] | None = None
    node_timings: dict[str, float] = {}

    try:
        events.extend(
            await _run_timed_node(
                "UnifiedPlanningNode",
                UnifiedPlanningNode(),
                context,
                state,
                timeout_seconds=planning_timeout,
                node_timings=node_timings,
            )
        )

        route = _planning_next_route(state)
        execution_plan = (
            state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
        )
        need_image = bool(execution_plan.get("need_image_understand"))
        if route == "shopping_text":
            events.extend(
                await _run_timed_node(
                    "SearchRequestBuilderNode",
                    SearchRequestBuilderNode(),
                    context,
                    state,
                    timeout_seconds=30,
                    node_timings=node_timings,
                )
            )
            if not state.guard_block_reason:
                events.extend(
                    await _run_timed_node(
                        "GuardNode",
                        GuardNode(),
                        context,
                        state,
                        timeout_seconds=30,
                        node_timings=node_timings,
                    )
                )
            if state.tool_requests:
                events.extend(
                    await _run_timed_node(
                        "SearchToolNode",
                        SearchToolNode(),
                        context,
                        state,
                        timeout_seconds=search_timeout,
                        node_timings=node_timings,
                    )
                )
                events.extend(
                    await _run_timed_node(
                        "RerankNode",
                        RerankNode(),
                        context,
                        state,
                        timeout_seconds=30,
                        node_timings=node_timings,
                    )
                )
            events.extend(
                await _compose_timed(context, state, timeout_seconds=compose_timeout, node_timings=node_timings)
            )
        elif route == "shopping_image" or need_image:
            events.extend(
                await _run_image_understand_or_timeout(
                    context,
                    state,
                    timeout_seconds=image_timeout,
                    node_timings=node_timings,
                )
            )
            if not state.guard_block_reason:
                events.extend(
                    await _run_timed_node(
                        "VisualCategoryInferNode",
                        VisualCategoryInferNode(),
                        context,
                        state,
                        timeout_seconds=30,
                        node_timings=node_timings,
                    )
                )
                events.extend(
                    await _run_timed_node(
                        "ConstraintMergeNode",
                        ConstraintMergeNode(),
                        context,
                        state,
                        timeout_seconds=30,
                        node_timings=node_timings,
                    )
                )
                events.extend(
                    await _run_timed_node(
                        "SearchRequestBuilderNode",
                        SearchRequestBuilderNode(),
                        context,
                        state,
                        timeout_seconds=30,
                        node_timings=node_timings,
                    )
                )
                if not state.guard_block_reason:
                    events.extend(
                        await _run_timed_node(
                            "GuardNode",
                            GuardNode(),
                            context,
                            state,
                            timeout_seconds=30,
                            node_timings=node_timings,
                        )
                    )
                if state.tool_requests:
                    events.extend(
                        await _run_timed_node(
                            "SearchToolNode",
                            SearchToolNode(),
                            context,
                            state,
                            timeout_seconds=search_timeout,
                            node_timings=node_timings,
                        )
                    )
                    events.extend(
                        await _run_timed_node(
                            "RerankNode",
                            RerankNode(),
                            context,
                            state,
                            timeout_seconds=30,
                            node_timings=node_timings,
                        )
                    )
            events.extend(
                await _compose_timed(context, state, timeout_seconds=compose_timeout, node_timings=node_timings)
            )
        elif route in {"static", "general", "out_of_scope", "compose", "blocked", "clarify"}:
            events.extend(
                await _compose_timed(context, state, timeout_seconds=compose_timeout, node_timings=node_timings)
            )
        else:
            events.extend(
                await _run_timed_node(
                    "ConstraintMergeNode",
                    ConstraintMergeNode(),
                    context,
                    state,
                    timeout_seconds=30,
                    node_timings=node_timings,
                )
            )
            events.extend(
                await _run_timed_node(
                    "GuardNode",
                    GuardNode(),
                    context,
                    state,
                    timeout_seconds=30,
                    node_timings=node_timings,
                )
            )
            if state.tool_requests:
                events.extend(
                    await _run_timed_node(
                        "SearchToolNode",
                        SearchToolNode(),
                        context,
                        state,
                        timeout_seconds=search_timeout,
                        node_timings=node_timings,
                    )
                )
                events.extend(
                    await _run_timed_node(
                        "RerankNode",
                        RerankNode(),
                        context,
                        state,
                        timeout_seconds=30,
                        node_timings=node_timings,
                    )
                )
            events.extend(
                await _compose_timed(context, state, timeout_seconds=compose_timeout, node_timings=node_timings)
            )
    except Exception as exc:  # noqa: BLE001 - diagnostic script should keep going.
        error = {
            "type": type(exc).__name__,
            "message": str(exc),
            "traceback": traceback.format_exc(limit=8),
        }

    search_request = _first_search_request(state)
    search_response = _last_search_response(state)
    metadata = getattr(search_response, "metadata", {}) if search_response is not None else {}
    items = getattr(search_response, "items", []) if search_response is not None else []
    planning = state.current_state.get("unified_planning") or {}
    search_args = search_request.args if search_request else None
    plan_diff = _plan_to_search_diff(planning.get("search_plan") or {}, search_args or {})

    return {
        "case_label": case_label,
        "input": {
            "message": question,
            "case_type": "image_text" if attachments else "text",
            "attachments": _summarize_attachments(attachments or []),
        },
        "question": question,
        "error": error,
        "planning": planning,
        "unified_planning_timing": state.current_state.get("unified_planning_timing")
        or state.analysis.get("unified_planning_timing")
        or {},
        "planning_source": (state.analysis or {}).get("planning_source"),
        "router": state.router_decision.model_dump(mode="json") if state.router_decision else None,
        "action": state.action,
        "allowed_tools": state.allowed_tools,
        "guard_block_reason": state.guard_block_reason,
        "search_request_builder": state.current_state.get("search_request_builder") or {},
        "image_understanding": state.current_state.get("image_understanding")
        or state.analysis.get("image_understanding")
        or {},
        "visual_terms": state.current_state.get("visual_terms") or state.analysis.get("visual_terms") or [],
        "visual_attributes": state.current_state.get("visual_attributes")
        or state.analysis.get("visual_attributes")
        or {},
        "visual_category_infer": state.current_state.get("visual_category_infer")
        or state.analysis.get("visual_category_infer")
        or {},
        "effective_constraints": state.current_state.get("effective_constraints")
        or state.analysis.get("effective_constraints")
        or state.effective_constraints,
        "search_rewrite": state.current_state.get("last_search_rewrite")
        or state.analysis.get("search_rewrite")
        or state.search_rewrite,
        "tool_requests": [{"name": item.name, "args": item.args} for item in state.tool_requests],
        "search_products_args": search_args,
        "plan_to_search_diff": plan_diff,
        "rule_added_terms": plan_diff["rule_added_terms"],
        "rule_removed_terms": plan_diff["rule_removed_terms"],
        "search_arg_source_map": (
            state.current_state.get("search_arg_source_map") or state.analysis.get("search_arg_source_map") or {}
        ),
        "search_metadata": metadata if isinstance(metadata, dict) else {},
        "search_items": _summarize_items(items),
        "ranked_products": _summarize_ranked(state.ranked_products),
        "ranking_summary": _ranking_summary(state.ranked_products, node_timings.get("RerankNode")),
        "node_timing_summary": _node_timing_summary(node_timings, case_started),
        "events": [_jsonable({"kind": event.kind, "data": event.data}) for event in events],
        "assistant_text": state.assistant_text,
        "assistant_structured_data": state.assistant_structured_data,
        "compose_status": state.analysis.get("compose_status"),
        "traces": traces.items,
        "trace_summary": _trace_summary(traces.items),
    }


def _planning_next_route(state: AgentGraphState) -> str:
    plan = state.analysis.get("execution_plan") if isinstance(state.analysis.get("execution_plan"), dict) else {}
    return str(plan.get("next_route") or "")


def _valid_image_refs_for_debug(state: AgentGraphState) -> list[str]:
    refs: list[str] = []
    refs.extend(state.analysis.get("image_refs") or [])
    for attachment in getattr(state.request, "attachments", []) or []:
        if getattr(attachment, "type", "") == "image":
            refs.append(getattr(attachment, "url", ""))
    result: list[str] = []
    for ref in refs:
        text = str(ref or "").strip()
        if text and text not in result:
            result.append(text)
    return result[:3]


def _summarize_attachments(attachments: list[ChatAttachment]) -> list[dict[str, Any]]:
    return [
        {
            "id": item.id,
            "type": item.type,
            "url": item.url,
            "mime_type": item.mime_type,
            "source": item.source,
        }
        for item in attachments
    ]


def _trace_summary(traces: list[dict[str, Any]]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in traces:
        result.append(
            {
                "step_name": item.get("step_name"),
                "status": item.get("status"),
                "latency_ms": item.get("latency_ms"),
                "intent": item.get("intent"),
                "error_code": item.get("error_code"),
                "observation_summary": item.get("observation_summary"),
                "tool_args": _compact_trace_tool_args(item.get("tool_args")),
            }
        )
    return result


def _compact_trace_tool_args(value: Any) -> Any:
    if not isinstance(value, dict):
        return value
    kept: dict[str, Any] = {}
    for key in (
        "image_ref_count",
        "enabled",
        "used",
        "reason",
        "error_code",
        "image_intent",
        "visual_terms",
        "inferred",
        "query",
        "search_constraints",
        "source_map",
        "decision",
    ):
        if key in value:
            kept[key] = value[key]
    return kept or value


def _first_search_request(state: AgentGraphState):
    for request in state.tool_requests:
        if request.name == "search_products":
            return request
    return None


def _last_search_response(state: AgentGraphState) -> Any | None:
    for invocation in reversed(state.tool_results):
        if invocation.name != "search_products":
            continue
        result = invocation.result
        return getattr(result, "data", None)
    return None


def _summarize_items(items: list[Any], *, limit: int = 5) -> list[dict[str, Any]]:
    summary: list[dict[str, Any]] = []
    for item in items[:limit]:
        product = getattr(item, "product", None)
        evidence = getattr(item, "evidence", []) or []
        summary.append(
            {
                "product_id": getattr(product, "id", None),
                "name": getattr(product, "name", None),
                "category": getattr(product, "category", None),
                "price": getattr(product, "price", None),
                "score": getattr(item, "score", None),
                "evidence": [
                    {
                        "chunk_type": getattr(piece, "chunk_type", None),
                        "score": getattr(piece, "score", None),
                        "topic": getattr(piece, "topic", None),
                        "content": _truncate(str(getattr(piece, "content", "") or ""), 90),
                    }
                    for piece in evidence[:3]
                ],
                "metadata": _compact_item_metadata(getattr(item, "metadata", None)),
            }
        )
    return _jsonable(summary)


def _compact_item_metadata(metadata: Any) -> dict[str, Any]:
    if not isinstance(metadata, dict):
        return {}
    return {
        "brand": metadata.get("brand"),
        "sub_category": metadata.get("sub_category"),
        "feature_tags": _limit_list(metadata.get("feature_tags"), 8),
        "suitable_groups": _limit_list(metadata.get("suitable_groups"), 6),
        "risk_groups": _limit_list(metadata.get("risk_groups"), 6),
        "recall_source": metadata.get("recall_source"),
        "match_sources": metadata.get("match_sources") or [],
        "score_breakdown": metadata.get("score_breakdown"),
    }


def _summarize_ranked(items: list[dict[str, Any]], *, limit: int = 5) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for item in items[:limit]:
        product = item.get("product") or {}
        result.append(
            {
                "product_id": product.get("id"),
                "name": product.get("name"),
                "rank_score": item.get("rank_score"),
                "score_breakdown": item.get("score_breakdown"),
            }
        )
    return _jsonable(result)


def _ranking_summary(items: list[dict[str, Any]], elapsed_ms: float | None) -> dict[str, Any]:
    score_fields: set[str] = set()
    for item in items[:5]:
        score_fields.update(str(key) for key in (item.get("score_breakdown") or {}).keys())
    return {
        "ranked_count": len(items),
        "top_n": [((item.get("product") or {}).get("id")) for item in items[:5]],
        "ranking_elapsed_ms": elapsed_ms,
        "score_fields": sorted(score_fields),
        "rank_source": "RerankNode",
    }


def _node_timing_summary(node_timings: dict[str, float], case_started: float) -> dict[str, Any]:
    ordered = [
        "UnifiedPlanningNode",
        "ImageUnderstandNode",
        "VisualCategoryInferNode",
        "SearchRequestBuilderNode",
        "ConstraintMergeNode",
        "GuardNode",
        "SearchToolNode",
        "RerankNode",
        "ComposeNode",
    ]
    return {
        **{name: node_timings[name] for name in ordered if name in node_timings},
        "total_case_ms": round((perf_counter() - case_started) * 1000, 2),
    }


def _plan_to_search_diff(search_plan: dict[str, Any], search_args: dict[str, Any]) -> dict[str, Any]:
    if not search_plan or not search_args:
        return {
            "matched": False,
            "mismatches": ["missing_search_plan_or_search_args"],
            "rule_added_terms": {},
            "rule_removed_terms": {},
        }
    scalar_keys = ["query", "category", "subcategory", "brand", "min_price", "max_price", "question_type"]
    list_keys = [
        "query_expansion_terms",
        "recall_terms",
        "boost_terms",
        "retrieval_focus",
        "excluded_terms",
    ]
    mismatches: list[dict[str, Any]] = []
    for key in scalar_keys:
        planned = _normalize_scalar(search_plan.get(key))
        actual = _normalize_scalar(search_args.get(key))
        if key == "question_type" and planned is None and actual == "recommendation":
            continue
        if planned != actual:
            mismatches.append({"field": key, "planning": planned, "search_args": actual})
    rule_added_terms: dict[str, list[str]] = {}
    rule_removed_terms: dict[str, list[str]] = {}
    for key in list_keys:
        planned_list = _unique_texts(search_plan.get(key) or [])
        actual_list = _unique_texts(search_args.get(key) or [])
        added = [term for term in actual_list if term not in planned_list]
        removed = [term for term in planned_list if term not in actual_list]
        if added:
            rule_added_terms[key] = added
        if removed:
            rule_removed_terms[key] = removed
        if added or removed:
            mismatches.append({"field": key, "planning": planned_list, "search_args": actual_list})
    return {
        "matched": not mismatches,
        "mismatches": mismatches,
        "rule_added_terms": rule_added_terms,
        "rule_removed_terms": rule_removed_terms,
    }


def _normalize_scalar(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if value in (None, ""):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _unique_texts(value: list[Any]) -> list[str]:
    result: list[str] = []
    for item in value:
        text = str(item or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _recall_report(
    metadata: dict[str, Any],
    items: list[dict[str, Any]],
    ranking_summary: dict[str, Any] | None = None,
    node_timing_summary: dict[str, Any] | None = None,
) -> dict[str, Any]:
    counts = {
        "rag_hits": metadata.get("rag_hits"),
        "catalog_hits": metadata.get("catalog_hits"),
        "final_hits": metadata.get("final_hits"),
        "valid_hits": metadata.get("valid_hits"),
        "invalid_hits": metadata.get("invalid_hits"),
        "candidate_count": metadata.get("candidate_count"),
        "channel_counts": metadata.get("channel_counts") or {},
    }
    stage_attempts = []
    for attempt in metadata.get("stage_attempts") or []:
        if not isinstance(attempt, dict):
            continue
        stage_attempts.append(
            {
                "stage": attempt.get("stage"),
                "query": attempt.get("query"),
                "category": attempt.get("category"),
                "subcategory": attempt.get("subcategory"),
                "rag_hits": attempt.get("rag_hits"),
                "catalog_hits": attempt.get("catalog_hits"),
                "final_hits": attempt.get("final_hits"),
                "valid_hits": attempt.get("valid_hits"),
                "invalid_hits": attempt.get("invalid_hits"),
                "valid_products": attempt.get("valid_products"),
                "filtered_products": attempt.get("filtered_products"),
                "invalid_reasons": attempt.get("invalid_reasons"),
                "relaxed_constraints": attempt.get("relaxed_constraints"),
                "dropped_soft_terms": attempt.get("dropped_soft_terms"),
                "channel_counts": attempt.get("channel_counts"),
                "recall_channels": attempt.get("recall_channels"),
                "executed_tiers": attempt.get("executed_tiers"),
                "skipped_tiers": attempt.get("skipped_tiers"),
                "early_stop_reason": attempt.get("early_stop_reason"),
                "tier_attempts": attempt.get("tier_attempts"),
                "channel_timings": attempt.get("channel_timings"),
                "skip_reason": attempt.get("skip_reason"),
                "zero_reason": attempt.get("zero_reason"),
                "zero_scope": attempt.get("zero_scope"),
                "stage_pre_filter_summary": attempt.get("stage_pre_filter_summary")
                or attempt.get("pre_filter_summary"),
                "pre_filter_summary": attempt.get("pre_filter_summary"),
                "stage_timing_summary": attempt.get("stage_timing_summary"),
                "tier_parallelism_summary": attempt.get("tier_parallelism_summary"),
                "fusion_summary": attempt.get("fusion_summary"),
                "product_validation": attempt.get("product_validation"),
            }
        )
    return {
        "summary": {
            "final_stage": metadata.get("final_stage"),
            "fallback_used": metadata.get("fallback_used"),
            "search_degradation": metadata.get("search_degradation") or {},
        },
        "queries": {
            "input": metadata.get("input") or {},
            "executed": metadata.get("executed") or {},
            "terms": (metadata.get("search_degradation") or {}).get("terms")
            if isinstance(metadata.get("search_degradation"), dict)
            else [],
        },
        "filters": {
            "filters": metadata.get("filters") or {},
            "constraints": metadata.get("constraints") or {},
            "relaxed_constraints": (metadata.get("search_degradation") or {}).get("relaxed_constraints")
            if isinstance(metadata.get("search_degradation"), dict)
            else [],
            "dropped_soft_terms": (metadata.get("search_degradation") or {}).get("dropped_soft_terms")
            if isinstance(metadata.get("search_degradation"), dict)
            else [],
            "price_relaxation_allowed": metadata.get("price_relaxation_allowed"),
            "product_validation": metadata.get("product_validation") or {},
            "core_product_type": metadata.get("core_product_type"),
            "taxonomy_path": metadata.get("taxonomy_path") or [],
        },
        "counts": counts,
        "recall_branches": {
            "recall_channels": metadata.get("recall_channels"),
            "fallback": metadata.get("search_degradation") or {},
        },
        "execution_policy": metadata.get("execution_policy") or {},
        "node_timing_summary": node_timing_summary or {},
        "global_pre_filter_summary": metadata.get("global_pre_filter_summary") or {},
        "rag_timing_summary": metadata.get("rag_timing_summary") or {},
        "zero_reason": metadata.get("zero_reason"),
        "zero_scope": metadata.get("zero_scope"),
        "stop_search": metadata.get("stop_search"),
        "stage_pre_filter_summary": metadata.get("stage_pre_filter_summary")
        or metadata.get("pre_filter_summary")
        or {},
        "pre_filter_summary": metadata.get("pre_filter_summary") or {},
        "stage_timing_summary": metadata.get("stage_timing_summary") or {},
        "tier_parallelism_summary": metadata.get("tier_parallelism_summary") or {},
        "fusion_summary": metadata.get("fusion_summary") or {},
        "ranking_summary": ranking_summary or {},
        "skip_reason": metadata.get("skip_reason"),
        "channel_timings": metadata.get("channel_timings") or {},
        "stage_attempts": stage_attempts[:8],
        "score_breakdown": metadata.get("score_breakdown") or {},
        "valid_products": metadata.get("valid_products") or [],
        "filtered_products": metadata.get("filtered_products") or [],
        "invalid_reasons": metadata.get("invalid_reasons") or {},
        "final_recall_results": items,
    }


def _chain_assessment(case: dict[str, Any]) -> list[str]:
    result: list[str] = []
    planning = case.get("planning") or {}
    planning_timing = case.get("unified_planning_timing") or {}
    execution = planning.get("execution_plan") or {}
    input_payload = case.get("input") if isinstance(case.get("input"), dict) else {}
    attachments = input_payload.get("attachments") if isinstance(input_payload, dict) else []
    has_image_attachment = bool(attachments)
    image_understanding = case.get("image_understanding") if isinstance(case.get("image_understanding"), dict) else {}
    visual_terms = case.get("visual_terms") if isinstance(case.get("visual_terms"), list) else []
    visual_category = case.get("visual_category_infer") if isinstance(case.get("visual_category_infer"), dict) else {}
    args = case.get("search_products_args")
    metadata = case.get("search_metadata") or {}
    assistant_text = str(case.get("assistant_text") or "").strip()
    diff = case.get("plan_to_search_diff") or {}
    valid_hits = int(metadata.get("valid_hits") or 0) if metadata else 0
    invalid_hits = int(metadata.get("invalid_hits") or 0) if metadata else 0
    final_hits = int(metadata.get("final_hits") or 0) if metadata else 0
    compose_status = str(case.get("compose_status") or "").strip() or "unknown"
    execution_policy = metadata.get("execution_policy") if isinstance(metadata.get("execution_policy"), dict) else {}

    source = case.get("planning_source")
    result.append("✅ UnifiedPlanning 已输出结构化 planning。" if planning else "❌ 没有拿到 unified planning 输出。")
    result.append("✅ UnifiedPlanning 内部耗时已记录。" if planning_timing else "❌ 缺少 UnifiedPlanning 内部耗时。")
    if source in {"llm", "hot_cache"}:
        result.append(f"✅ Planning source={source}，第一步没有走 deterministic fallback。")
    else:
        result.append(f"⚠️ Planning source={source or 'unknown'}，本例第一步不是稳定 LLM 路径。")
    if has_image_attachment:
        result.append(f"✅ 本例包含图文输入：attachment_count={len(attachments)}。")
        if execution.get("need_image_understand"):
            result.append("✅ planning 将图文请求路由到 image_understand。")
        else:
            result.append("❌ 本例有图片附件，但 planning 没有要求 image_understand。")
        if image_understanding:
            used = bool(image_understanding.get("used"))
            reason = image_understanding.get("reason")
            result.append(
                f"{'✅' if used else '⚠️'} ImageUnderstandNode 已记录结果：used={used}，reason={reason or 'none'}，visual_terms={_join_terms(visual_terms) or '未提取'}。"
            )
        else:
            result.append("❌ 图文用例没有记录 image_understanding 输出。")
        if visual_category:
            result.append(
                f"✅ VisualCategoryInferNode 推断类目：category={visual_category.get('category') or '未提供'}，subcategory={visual_category.get('subcategory') or '未提供'}。"
            )
        elif visual_terms:
            result.append("⚠️ 已提取 visual_terms，但未推断出明确视觉类目。")
        if args:
            image_args_ok = bool(args.get("image_refs") and args.get("image_intent"))
            result.append(
                "✅ search_products 参数包含 image_refs/image_intent。"
                if image_args_ok
                else "❌ search_products 参数缺少 image_refs 或 image_intent。"
            )
    elif execution.get("need_image_understand"):
        result.append("⚠️ planning 要求 image_understand，但本例没有图片附件。")
    else:
        result.append("✅ 无图片请求没有进入 image_understand。")
    if execution.get("need_memory_load"):
        result.append("⚠️ 本轮普通推荐触发了 memory_load，和默认跳过记忆的预期不一致。")
    else:
        result.append("✅ 默认没有触发 memory_load。")
    if execution.get("need_search") and args:
        result.append("✅ need_search=true 且 SearchRequestBuilder 生成了 search_products 参数。")
        if diff.get("matched"):
            result.append("✅ search_products 参数与 UnifiedPlanning.search_plan 保持一致，没有规则扩词/删词。")
        elif has_image_attachment:
            result.append(
                f"提示：图文路径中，visual_category/guard 会基于图片信号改写 search_products 参数：{diff.get('mismatches')}"
            )
        else:
            result.append(f"❌ search_products 参数与 planning 不一致：{diff.get('mismatches')}")
    elif execution.get("need_search"):
        result.append("❌ planning 要求搜索，但 Guard 没有生成 search_products。")
    else:
        result.append("⚠️ planning 没要求搜索，本例不会验证 RAG 检索。")
    if metadata:
        result.append(
            f"✅ search_products 返回 metadata：final_hits={final_hits}，valid_hits={valid_hits}，invalid_hits={invalid_hits}。"
        )
        required_debug_fields = ["global_pre_filter_summary", "rag_timing_summary"]
        if metadata.get("stage_attempts"):
            required_debug_fields.extend(
                [
                    "stage_pre_filter_summary",
                    "stage_timing_summary",
                    "tier_parallelism_summary",
                    "fusion_summary",
                ]
            )
        missing = [field for field in required_debug_fields if not metadata.get(field)]
        ranking_missing = not case.get("ranking_summary")
        node_timing_missing = not case.get("node_timing_summary")
        if missing or ranking_missing or node_timing_missing:
            extra = [
                *missing,
                *(["ranking_summary"] if ranking_missing else []),
                *(["node_timing_summary"] if node_timing_missing else []),
            ]
            result.append(f"❌ 调试报告缺少验收字段：{extra}。")
        else:
            result.append(
                "✅ 调试报告包含 global/stage pre-filter、RAG timing、node timing、parallelism、fusion/ranking 摘要。"
            )
        if execution_policy:
            result.append(
                "✅ RAG execution_policy 已记录："
                + _inline_kv(
                    {
                        "required_count": execution_policy.get("required_count"),
                        "executed_tiers": execution_policy.get("executed_tiers") or [],
                        "skipped_tiers": execution_policy.get("skipped_tiers") or [],
                        "early_stop_reason": execution_policy.get("early_stop_reason"),
                    }
                )
            )
        if valid_hits > 0:
            result.append("✅ 有效推荐成功：RAG 返回了通过 product validation 的商品。")
        elif final_hits > 0:
            result.append("⚠️ 召回有原始候选，但有效推荐为 0，说明候选被核心商品类型/硬约束/负向约束过滤。")
        else:
            result.append("⚠️ 召回没有找到原始候选，将进入零结果说明。")
    elif args:
        if _is_external_dependency_error(case.get("error")):
            result.append("⚠️ search_products 已生成参数，但外部 LLM/Embedding 服务不可用，未拿到 RAG metadata。")
        else:
            result.append("❌ search_products 已调用但没有返回 metadata。")
    if assistant_text and not _looks_like_bad_compose_text(assistant_text):
        result.append(f"✅ Compose 生成了最终用户回复，compose_status={compose_status}。")
        result.extend(_reply_product_id_assertions(case))
    elif _is_external_dependency_error(case.get("error")):
        result.append("⚠️ 外部依赖失败，Compose 未继续生成最终回复。")
    else:
        result.append("❌ Compose 没有生成最终回复。")
    result.extend(_case_specific_assertions(case))
    return result


def _case_specific_assertions(case: dict[str, Any]) -> list[str]:
    question = str(case.get("question") or "")
    metadata = case.get("search_metadata") or {}
    args = case.get("search_products_args") or {}
    assistant_text = str(case.get("assistant_text") or "")
    stage_attempts = metadata.get("stage_attempts") or []
    stage_names = [str(item.get("stage") or "") for item in stage_attempts if isinstance(item, dict)]
    result: list[str] = []
    if "衬衫" in question:
        if metadata.get("final_stage") == "global_pre_filter" and metadata.get("stop_search"):
            result.append(
                f"✅ Case 1 global_pre_filter 因不可放宽约束直接停止，zero_reason={metadata.get('zero_reason') or 'unknown'}，没有进入无意义召回。"
            )
        elif len(stage_names) > 1 or (metadata.get("valid_hits") or 0) > 0:
            result.append(f"✅ Case 1 strict 后有继续 fallback/召回，stages={stage_names}。")
        else:
            result.append(f"❌ Case 1 仍停在 strict，stages={stage_names}。")
        bad_terms = {"T恤", "短袖", "连衣裙"}
        all_terms = _flatten_terms([metadata.get("valid_products"), assistant_text])
        leaked = sorted(term for term in bad_terms if any(term in value for value in all_terms))
        result.append(
            "✅ Case 1 有效推荐/回复未出现 T恤/短袖/连衣裙 补位。"
            if not leaked
            else f"❌ Case 1 有效结果出现跨类型补位：{leaked}"
        )
        candidate_terms = _flatten_terms([metadata.get("filtered_products"), metadata.get("valid_products")])
        candidate_leaked = sorted(term for term in bad_terms if any(term in value for value in candidate_terms))
        result.append(
            "✅ Case 1 候选池未引入 T恤/短袖/连衣裙。"
            if not candidate_leaked
            else f"❌ Case 1 候选池仍有跨类型商品：{candidate_leaked}"
        )
        result.append(
            "✅ Case 1 回复没有建议直接涨预算。"
            if "6000" not in assistant_text and "放宽到" not in assistant_text
            else "❌ Case 1 回复出现了预算放宽建议。"
        )
    if "酒精" in question:
        metadata_constraints = metadata.get("constraints") if isinstance(metadata.get("constraints"), dict) else {}
        negatives = _flatten_terms([args.get("negative_constraints"), metadata_constraints.get("negative")])
        result.append(
            "✅ Case 2 酒精进入 negative_constraints。"
            if any("酒精" in term for term in negatives)
            else "❌ Case 2 未看到酒精负向约束。"
        )
    if "拍照" in question and "手机" in question:
        result.append(
            "✅ Case 3 未触发 image_unavailable。"
            if case.get("guard_block_reason") != "image_unavailable"
            else "❌ Case 3 被误判为图片不可用。"
        )
        metadata_constraints = metadata.get("constraints") if isinstance(metadata.get("constraints"), dict) else {}
        hard_terms = _flatten_terms([args.get("hard_constraints"), metadata_constraints.get("hard")])
        result.append(
            "✅ Case 3 预算 4000 进入硬约束。"
            if any("4000" in term or "max_price" in term for term in hard_terms)
            else "❌ Case 3 预算没有进入硬约束。"
        )
        result.append(
            "✅ Case 3 回复没有建议直接涨到 6000。" if "6000" not in assistant_text else "❌ Case 3 回复建议涨到 6000。"
        )
    if "敏感肌" in question:
        ranked = case.get("ranked_products") or []
        has_risk_field = any("risk_penalty" in (item.get("score_breakdown") or {}) for item in ranked)
        result.append(
            "✅ Case 4 rerank 输出 risk_penalty 字段。" if has_risk_field else "❌ Case 4 未看到 rerank 风险分。"
        )
    if "防晒" in question:
        core_type = str(metadata.get("core_product_type") or args.get("core_product_type") or "")
        valid_terms = _flatten_terms([metadata.get("valid_products"), assistant_text])
        has_sunscreen = core_type == "sunscreen" or any("防晒" in term for term in valid_terms)
        result.append("✅ Case 5 有效结果保持防晒核心类型。" if has_sunscreen else "❌ Case 5 未确认防晒核心类型。")
    return result


def _flatten_terms(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values:
        if isinstance(value, dict):
            result.extend(_flatten_terms(list(value.values())))
        elif isinstance(value, list):
            result.extend(_flatten_terms(value))
        elif value not in (None, ""):
            result.append(str(value))
    return result


def _reply_product_id_assertions(case: dict[str, Any]) -> list[str]:
    text = str(case.get("assistant_text") or "")
    emitted_ids = set(_extract_product_card_ids(text))
    metadata = case.get("search_metadata") or {}
    valid_ids = {
        str(item.get("product_id") or "").strip()
        for item in (metadata.get("valid_products") or [])
        if isinstance(item, dict) and str(item.get("product_id") or "").strip()
    }
    if not emitted_ids:
        if int(metadata.get("valid_hits") or 0) > 0:
            return ["⚠️ 最终回复没有显式 PRODUCT_CARD 标记，无法校验卡片 ID 白名单。"]
        return ["✅ 最终回复没有引用无效商品卡片。"]
    leaked = sorted(item for item in emitted_ids if item not in valid_ids)
    if leaked:
        return [f"❌ 最终回复引用了未通过 validation 的商品 ID：{leaked}。"]
    return ["✅ 最终回复引用的商品 ID 都来自 valid_products。"]


def _extract_product_card_ids(text: str) -> list[str]:
    return [item.strip() for item in re.findall(r"\[\[PRODUCT_CARD:([^\]]+)\]\]", text or "") if item.strip()]


def _is_external_dependency_error(error: Any) -> bool:
    if not isinstance(error, dict):
        return False
    text = f"{error.get('type') or ''} {error.get('message') or ''} {error.get('traceback') or ''}"
    return any(
        marker in text
        for marker in ["EMBEDDING_UNAVAILABLE", "Embedding service request failed", "LLM service request failed"]
    )


def _format_error_summary(error: dict[str, Any]) -> str:
    message = str(error.get("message") or "未知错误")
    lines = [
        f"- 类型：`{error.get('type') or 'UnknownError'}`",
        f"- 消息：`{_truncate(message, 180)}`",
    ]
    if _is_external_dependency_error(error):
        lines.append(
            "- 说明：这是外部 LLM/Embedding 服务不可用导致的执行中断；下方仍会基于 search_products 参数展示计划中的 RAG 召回方式。"
        )
    else:
        traceback_text = str(error.get("traceback") or "").strip()
        if traceback_text:
            lines.append(
                f"- traceback 摘要：`{_truncate(traceback_text.splitlines()[-1] if traceback_text.splitlines() else traceback_text, 180)}`"
            )
    return "\n".join(lines)


def _format_case(index: int, case: dict[str, Any]) -> str:
    lines = [
        f"## Case {index}: {case['question']}",
        "",
    ]
    if case.get("error"):
        lines.extend(
            [
                "### 运行错误摘要",
                _format_error_summary(case["error"]),
                "",
            ]
        )
    lines.extend(
        [
            "### 输入",
            "```json",
            _dumps(case.get("input") or {"message": case.get("question")}),
            "```",
            "",
            "### 0. 节点耗时总览",
            "```json",
            _dumps(case.get("node_timing_summary") or {}),
            "```",
            "",
            "### 0.5 UnifiedPlanningNode 内部耗时",
            "```json",
            _dumps(case.get("unified_planning_timing") or {}),
            "```",
            "",
        ]
    )
    lines.extend(
        [
            "### 1. UnifiedPlanningNode 输出",
            "```json",
            _dumps(
                {
                    "source": case.get("planning_source"),
                    "action": case.get("action"),
                    "allowed_tools": case.get("allowed_tools"),
                    "guard_block_reason": case.get("guard_block_reason"),
                    "unified_planning_timing": case.get("unified_planning_timing"),
                    "planning": case.get("planning"),
                    "router": case.get("router"),
                }
            ),
            "```",
            "",
            "### 1.2 图文理解与视觉类目推断",
            "```json",
            _dumps(
                {
                    "image_understanding": case.get("image_understanding") or {},
                    "visual_terms": case.get("visual_terms") or [],
                    "visual_attributes": case.get("visual_attributes") or {},
                    "visual_category_infer": case.get("visual_category_infer") or {},
                }
            ),
            "```",
            "",
            "### 1.5 SearchRequestBuilder 输出",
            "```json",
            _dumps(case.get("search_request_builder") or "未经过 SearchRequestBuilder"),
            "```",
            "",
            "### 1.8 Constraint/Guard 输出",
            "```json",
            _dumps(
                {
                    "effective_constraints": case.get("effective_constraints") or {},
                    "search_rewrite": case.get("search_rewrite") or {},
                    "tool_requests": case.get("tool_requests") or [],
                    "guard_block_reason": case.get("guard_block_reason"),
                }
            ),
            "```",
            "",
            "### 2. 传给 search_products 的参数",
            "```json",
            _dumps(case.get("search_products_args") or "未触发 search_products"),
            "```",
            "",
            "#### planning -> search diff",
            "```json",
            _dumps(
                {
                    "plan_to_search_diff": case.get("plan_to_search_diff"),
                    "rule_added_terms": case.get("rule_added_terms"),
                    "rule_removed_terms": case.get("rule_removed_terms"),
                    "search_arg_source_map": case.get("search_arg_source_map"),
                }
            ),
            "```",
            "",
            "### 3. search_products 检索方式与召回结果",
            "",
            "#### 3.1 RAG 召回过程（可读版）",
            "",
            _format_rag_steps(
                case.get("search_metadata") or {},
                case.get("search_products_args") or {},
                case.get("search_items") or [],
                case.get("ranking_summary") or {},
                case.get("node_timing_summary") or {},
            ),
            "",
            "#### 3.2 RAG 原始调试结构",
            "```json",
            _dumps(
                _recall_report(
                    case.get("search_metadata") or {},
                    case.get("search_items") or [],
                    case.get("ranking_summary") or {},
                    case.get("node_timing_summary") or {},
                )
            ),
            "```",
            "",
            "### 3.3 Trace 摘要",
            "```json",
            _dumps(case.get("trace_summary") or []),
            "```",
            "",
            "### 4. 最终 Compose 回复",
            f"- compose_status：`{case.get('compose_status') or 'unknown'}`",
            "",
            case.get("assistant_text") or "未生成回复",
            "",
            "### 5. 链路判断",
        ]
    )
    lines.extend(f"- {item}" for item in _chain_assessment(case))
    lines.append("")
    return "\n".join(lines)


CHANNEL_ORDER = [
    "dense_primary_recall",
    "bm25_keyword_recall",
    "exact_title_tag_recall",
    "attribute_recall",
    "expansion_recall",
    "visual_text_recall",
    "image_recall",
    "catalog_same_category_recall",
]


CHANNEL_LABELS = {
    "dense_primary_recall": "主向量召回",
    "bm25_keyword_recall": "关键词召回",
    "exact_title_tag_recall": "精确标题/标签召回",
    "attribute_recall": "属性召回",
    "expansion_recall": "扩展词召回",
    "visual_text_recall": "视觉文本召回",
    "image_recall": "图片向量召回",
    "catalog_same_category_recall": "同类目 catalog 兜底",
}


def _format_rag_steps(
    metadata: dict[str, Any],
    search_args: dict[str, Any],
    items: list[dict[str, Any]],
    ranking_summary: dict[str, Any] | None = None,
    node_timing_summary: dict[str, Any] | None = None,
) -> str:
    if not metadata:
        if search_args:
            return _format_planned_rag_steps(search_args)
        return "未触发 search_products，因此没有 RAG 召回过程。"
    lines: list[str] = []
    degradation = metadata.get("search_degradation") if isinstance(metadata.get("search_degradation"), dict) else {}
    execution_policy = metadata.get("execution_policy") if isinstance(metadata.get("execution_policy"), dict) else {}
    global_pre_filter = (
        metadata.get("global_pre_filter_summary") if isinstance(metadata.get("global_pre_filter_summary"), dict) else {}
    )
    rag_timing = metadata.get("rag_timing_summary") if isinstance(metadata.get("rag_timing_summary"), dict) else {}
    lines.extend(
        [
            f"1. 最终阶段：`{metadata.get('final_stage') or 'unknown'}`；是否使用 fallback：`{bool(metadata.get('fallback_used'))}`；"
            f"原始候选：`{metadata.get('final_hits', 0)}`；有效商品：`{metadata.get('valid_hits', 0)}`；过滤商品：`{metadata.get('invalid_hits', 0)}`。",
            f"2. search_products 输入：{_inline_kv(_compact_search_input(search_args))}",
            f"3. 最终执行查询：{_inline_kv(metadata.get('executed') or {})}",
            f"4. 节点耗时：{_inline_kv(node_timing_summary or {})}",
        ]
    )
    if global_pre_filter:
        lines.append("5. Global Pre-filter：" + _inline_kv(_pre_filter_display(global_pre_filter)))
    if rag_timing:
        lines.append("6. RAG 总耗时：" + _inline_kv(rag_timing))
    if execution_policy:
        lines.append(
            "7. 分层召回策略："
            + _inline_kv(
                {
                    "required_count": execution_policy.get("required_count"),
                    "executed_tiers": execution_policy.get("executed_tiers") or [],
                    "skipped_tiers": execution_policy.get("skipped_tiers") or [],
                    "early_stop_reason": execution_policy.get("early_stop_reason"),
                }
            )
        )
    multimodal = _multimodal_recall_display(metadata)
    if multimodal:
        lines.append("7.5 多模态召回诊断：" + _inline_kv(multimodal))
    if degradation:
        lines.append(
            "8. 放宽/丢弃情况："
            + _inline_kv(
                {
                    "relaxed_constraints": degradation.get("relaxed_constraints") or [],
                    "dropped_soft_terms": degradation.get("dropped_soft_terms") or [],
                    "price_relaxation_allowed": degradation.get("price_relaxation_allowed"),
                    "terms": degradation.get("terms") or [],
                }
            )
        )
    stages = metadata.get("stage_attempts") or []
    if not stages:
        lines.append("9. 没有记录 fallback stage 明细。")
    for index, attempt in enumerate(stages, start=1):
        if not isinstance(attempt, dict):
            continue
        lines.extend(
            [
                "",
                f"##### Stage {index}: `{attempt.get('stage')}`",
                "",
                _format_pre_filter_summary(
                    attempt.get("stage_pre_filter_summary") or attempt.get("pre_filter_summary") or {}
                ),
                _format_stage_timing_summary(attempt.get("stage_timing_summary") or {}),
                f"- 本阶段查询：{_inline_kv(_stage_summary(attempt))}",
                f"- 本阶段结果：RAG 命中 `{attempt.get('rag_hits', 0)}`，catalog 命中 `{attempt.get('catalog_hits', 0)}`，"
                f"合并候选 `{attempt.get('final_hits', 0)}`，有效 `{attempt.get('valid_hits', 0)}`，过滤 `{attempt.get('invalid_hits', 0)}`。",
                f"- 条件变化：{_inline_kv({'relaxed_constraints': attempt.get('relaxed_constraints') or [], 'dropped_soft_terms': attempt.get('dropped_soft_terms') or []})}",
                f"- zero_reason：`{attempt.get('zero_reason') or attempt.get('skip_reason') or '无'}`；zero_scope：`{attempt.get('zero_scope') or '无'}`",
            ]
        )
        lines.extend(_format_tier_attempts(attempt.get("tier_attempts") or []))
        lines.extend(_format_parallelism_summary(attempt.get("tier_parallelism_summary") or {}))
        validation = attempt.get("product_validation") if isinstance(attempt.get("product_validation"), dict) else {}
        if validation:
            lines.append(
                "- Product validation："
                + _inline_kv(
                    {
                        "valid_hits": validation.get("valid_hits"),
                        "invalid_hits": validation.get("invalid_hits"),
                        "invalid_reasons": validation.get("invalid_reasons") or {},
                        "non_relaxable_constraints": validation.get("non_relaxable_constraints") or [],
                    }
                )
            )
        lines.extend(_format_channel_table(attempt.get("recall_channels") or {}, attempt.get("channel_timings") or {}))
        fusion = attempt.get("fusion_summary") if isinstance(attempt.get("fusion_summary"), dict) else {}
        if fusion:
            lines.append("- Fusion 摘要：" + _inline_kv(fusion))
        lines.extend(_format_product_validation_lists(attempt))
    lines.extend(
        [
            "",
            "##### 最终有效商品",
            "",
        ]
    )
    valid_products = metadata.get("valid_products") or []
    filtered_products = metadata.get("filtered_products") or []
    if not items and not valid_products:
        lines.append("- 没有最终有效商品，Compose 会基于失败阶段说明未命中原因。")
    else:
        for index, item in enumerate(items[:5], start=1):
            evidence = item.get("evidence") or []
            metadata_payload = item.get("metadata") or {}
            lines.append(
                f"{index}. `{item.get('product_id')}` {item.get('name')}，类目：{item.get('category')}，价格：{item.get('price')}，"
                f"召回来源：{', '.join(metadata_payload.get('match_sources') or []) or metadata_payload.get('recall_source') or '未提供'}，"
                f"证据：{_join_terms([piece.get('chunk_type') for piece in evidence])}。"
            )
        if valid_products:
            lines.append(
                "- 保留原因：" + _inline_kv({"valid_products": _product_reason_lines(valid_products, "kept_reasons")})
            )
    if filtered_products:
        lines.extend(["", "##### 最终过滤商品", ""])
        for line in _product_reason_lines(filtered_products, "invalid_reasons")[:8]:
            lines.append(f"- {line}")
    final_fusion = metadata.get("fusion_summary") if isinstance(metadata.get("fusion_summary"), dict) else {}
    if final_fusion or ranking_summary:
        lines.extend(["", "##### 最终 Fusion / Ranking 摘要", ""])
        lines.append("- Fusion：" + _inline_kv(final_fusion or {}))
        lines.append("- Ranking：" + _inline_kv(ranking_summary or {}))
    return "\n".join(lines)


def _multimodal_recall_display(metadata: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "image_vector_recall_enabled",
        "image_vector_recall_used",
        "image_vector_recall_error",
        "image_embedding_dimension",
        "product_image_embedding_coverage",
        "product_image_embedding_dimension",
        "image_recall_raw_hits",
        "image_recall_valid_hits",
        "visual_text_recall_raw_hits",
        "visual_text_recall_valid_hits",
    ]
    result = {key: metadata.get(key) for key in keys if key in metadata and metadata.get(key) not in (None, "", [], {})}
    if result:
        for key in (
            "image_recall_raw_hits",
            "image_recall_valid_hits",
            "visual_text_recall_raw_hits",
            "visual_text_recall_valid_hits",
        ):
            result.setdefault(key, int(metadata.get(key) or 0))
    return result


def _format_planned_rag_steps(search_args: dict[str, Any]) -> str:
    lines = [
        "search_products 已生成参数，但本次没有返回 RAG metadata；下面根据输入参数展示计划中的召回过程，方便定位外部服务失败前链路准备了什么。",
        "",
        f"1. search_products 输入：{_inline_kv(_compact_search_input(search_args))}",
        "2. 计划 fallback 顺序：`strict -> drop_soft -> expansion -> same_category_catalog -> drop_subcategory`；价格默认作为硬约束，不主动放宽。",
    ]
    stages = _planned_stage_summaries(search_args)
    for index, stage in enumerate(stages, start=1):
        lines.extend(
            [
                "",
                f"##### 计划 Stage {index}: `{stage['stage']}`",
                "",
                f"- 本阶段会使用：{_inline_kv(stage['summary'])}",
                f"- 条件变化：{_inline_kv({'relaxed_constraints': stage['relaxed_constraints'], 'dropped_soft_terms': stage['dropped_soft_terms']})}",
            ]
        )
        lines.extend(_format_channel_table(_planned_recall_channels(search_args, stage["stage"])))
    lines.extend(
        [
            "",
            "##### 最终召回商品",
            "",
            "- 本次未拿到 RAG metadata，因此没有真实召回结果；请优先检查运行错误摘要中的外部依赖。",
        ]
    )
    return "\n".join(lines)


def _format_product_validation_lists(attempt: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    valid_products = attempt.get("valid_products") if isinstance(attempt.get("valid_products"), list) else []
    filtered_products = attempt.get("filtered_products") if isinstance(attempt.get("filtered_products"), list) else []
    if valid_products:
        lines.append("")
        lines.append("- 本阶段保留商品：")
        for line in _product_reason_lines(valid_products, "kept_reasons")[:5]:
            lines.append(f"  - {line}")
    if filtered_products:
        lines.append("")
        lines.append("- 本阶段过滤商品：")
        for line in _product_reason_lines(filtered_products, "invalid_reasons")[:8]:
            lines.append(f"  - {line}")
    return lines


def _format_pre_filter_summary(summary: dict[str, Any]) -> str:
    if not summary:
        return "- Stage Pre-filter：未记录"
    return "- Stage Pre-filter：" + _inline_kv(_pre_filter_display(summary))


def _pre_filter_display(summary: dict[str, Any]) -> dict[str, Any]:
    return {
        "candidate_count": summary.get("candidate_count"),
        "elapsed_ms": summary.get("elapsed_ms"),
        "applied_core_product_type": summary.get("applied_core_product_type"),
        "zero_reason": summary.get("zero_reason") or summary.get("empty_reason"),
        "zero_scope": summary.get("zero_scope"),
        "stop_search": summary.get("stop_search"),
        "filters": summary.get("filters") or {},
    }


def _format_stage_timing_summary(summary: dict[str, Any]) -> str:
    if not summary:
        return "- Stage 耗时：未记录"
    return "- Stage 耗时：" + _inline_kv(summary)


def _format_parallelism_summary(summary: dict[str, Any]) -> list[str]:
    if not summary:
        return ["- 并行证据：未记录"]
    lines = ["- 并行证据："]
    for tier, payload in summary.items():
        if isinstance(payload, dict):
            lines.append(f"  - {tier}：" + _inline_kv(payload))
    return lines


def _format_tier_attempts(tiers: list[Any]) -> list[str]:
    if not tiers:
        return ["- Tier 执行：未记录"]
    lines = ["- Tier 执行："]
    for item in tiers:
        if not isinstance(item, dict):
            continue
        lines.append(
            "  - "
            + _inline_kv(
                {
                    "tier": item.get("tier"),
                    "elapsed_ms": item.get("elapsed_ms"),
                    "final_hits": item.get("final_hits"),
                    "valid_hits": item.get("valid_hits"),
                    "invalid_hits": item.get("invalid_hits"),
                    "channel_hits": item.get("channel_hits") or {},
                }
            )
        )
    return lines


def _product_reason_lines(products: list[Any], reason_key: str) -> list[str]:
    lines: list[str] = []
    for item in products:
        if not isinstance(item, dict):
            continue
        reasons = item.get(reason_key) or []
        if isinstance(reasons, dict):
            reasons = [f"{key}:{value}" for key, value in reasons.items()]
        lines.append(
            f"`{item.get('product_id')}` {item.get('name') or '未提供'}"
            f"（{item.get('category') or '未提供'}/{item.get('subcategory') or '未提供'}，价格 {item.get('price') or '未提供'}）："
            f"{_join_terms(reasons) or '未提供'}"
        )
    return lines


def _planned_stage_summaries(search_args: dict[str, Any]) -> list[dict[str, Any]]:
    base = {
        "query": search_args.get("query"),
        "category": search_args.get("category"),
        "subcategory": search_args.get("subcategory"),
        "min_price": search_args.get("min_price"),
        "max_price": search_args.get("max_price"),
        "excluded_terms": search_args.get("excluded_terms") or [],
        "core_product_type": search_args.get("core_product_type"),
        "taxonomy_path": search_args.get("taxonomy_path") or [],
        "non_relaxable_constraints": search_args.get("non_relaxable_constraints") or [],
    }
    soft_terms = _unique_texts([*(search_args.get("boost_terms") or []), *(search_args.get("soft_constraints") or [])])
    return [
        {"stage": "strict", "summary": base, "relaxed_constraints": [], "dropped_soft_terms": []},
        {
            "stage": "drop_soft",
            "summary": base,
            "relaxed_constraints": ["soft_preferences"],
            "dropped_soft_terms": soft_terms,
        },
        {
            "stage": "expansion",
            "summary": {**base, "query_expansion_terms": search_args.get("query_expansion_terms") or []},
            "relaxed_constraints": ["soft_preferences", "query_expansion_terms"],
            "dropped_soft_terms": soft_terms,
        },
        {
            "stage": "same_category_catalog",
            "summary": base,
            "relaxed_constraints": ["soft_preferences", "catalog_same_category"],
            "dropped_soft_terms": soft_terms,
        },
        {
            "stage": "drop_subcategory",
            "summary": {key: value for key, value in base.items() if key != "subcategory"},
            "relaxed_constraints": ["subcategory", "soft_preferences"],
            "dropped_soft_terms": soft_terms,
        },
    ]


def _planned_recall_channels(search_args: dict[str, Any], stage: str) -> dict[str, Any]:
    base_terms = _unique_texts(
        [
            search_args.get("query"),
            search_args.get("category"),
            search_args.get("subcategory") if stage != "drop_subcategory" else None,
            *(search_args.get("recall_terms") or []),
            *(search_args.get("boost_terms") or []),
        ]
    )
    expansion_terms = _unique_texts(search_args.get("query_expansion_terms") or [])
    embedding_terms = _unique_texts(
        [*base_terms, *(expansion_terms if stage in {"expansion", "same_category_catalog", "drop_subcategory"} else [])]
    )
    channels: dict[str, Any] = {
        "dense_primary_recall": {
            "hits": "未执行",
            "fields": ["query", "category", "subcategory", "recall_terms", "boost_terms"],
            "query": " ".join(embedding_terms),
            "terms": embedding_terms,
            "method": "向量召回，在 product_chunks 上用 embedding_query 做语义相似度检索",
            "top_products": ["未执行"],
        },
        "bm25_keyword_recall": {
            "hits": "未执行",
            "fields": ["title", "description", "tags", "review_summary", "chunk_content"],
            "terms": _unique_texts(
                [
                    search_args.get("query"),
                    *(search_args.get("recall_terms") or []),
                    *(search_args.get("boost_terms") or []),
                ]
            ),
            "method": "关键词召回，在标题/描述/标签/口碑摘要/chunk 文本上做关键词匹配",
            "top_products": ["未执行"],
        },
        "exact_title_tag_recall": {
            "hits": "未执行",
            "fields": ["title", "category", "subcategory", "tags"],
            "terms": _unique_texts(
                [search_args.get("subcategory"), search_args.get("category"), *(search_args.get("recall_terms") or [])]
            ),
            "method": "精确标题/标签召回，用类目词、细类词、商品名词和标签做精确或近精确匹配",
            "top_products": ["未执行"],
        },
        "attribute_recall": {
            "hits": "未执行",
            "fields": ["feature_tags", "suitable_groups", "risk_groups", "review_summary", "attributes"],
            "terms": _unique_texts(
                [
                    *(search_args.get("hard_constraints") or []),
                    *(search_args.get("soft_constraints") or []),
                    *(search_args.get("negative_constraints") or []),
                    *(search_args.get("inferred_constraints") or []),
                    *(search_args.get("relaxable_constraints") or []),
                    *(search_args.get("retrieval_focus") or []),
                ]
            ),
            "method": "属性召回，用硬约束、软偏好、负向约束和 retrieval_focus 匹配商品标签/摘要",
            "top_products": ["未执行"],
        },
        "catalog_same_category_recall": {
            "hits": "未执行",
            "fields": ["category", "subcategory", "min_price", "max_price", "excluded_terms"],
            "terms": embedding_terms,
            "method": "同类目 catalog 兜底，RAG 召回为空时按类目/价格/排除词取同类商品并只排序不跨类目",
            "top_products": ["未执行"],
        },
    }
    if expansion_terms:
        channels["expansion_recall"] = {
            "hits": "未执行",
            "fields": ["query_expansion_terms"],
            "terms": expansion_terms,
            "method": "扩展词低权重召回，只使用 UnifiedPlanning 给出的 query_expansion_terms",
            "top_products": ["未执行"],
        }
    return channels


def _debug_compose_fallback(state: AgentGraphState) -> str:
    ranked = state.ranked_products or []
    if state.no_result or state.analysis.get("no_result"):
        no_result = state.no_result or state.analysis.get("no_result") or {}
        category = no_result.get("category") or "商品"
        return f"我已完成检索，但当前没有找到足够匹配的{category}。可以参考上方 RAG 召回过程中的失败阶段和放宽条件。"
    if not ranked:
        return "我已完成链路执行，但没有可用于生成回复的候选商品。请查看上方 RAG 召回过程。"
    lines = ["Compose LLM 超时，调试脚本使用已召回并重排的商品生成兜底回复："]
    for index, item in enumerate(ranked[:3], start=1):
        product = item.get("product") or {}
        breakdown = item.get("score_breakdown") or {}
        lines.append(
            f"{index}. {product.get('name') or product.get('id')}，价格：{product.get('price', '未提供')}，"
            f"rank_score={item.get('rank_score')}，主要分数：hard={breakdown.get('hard_constraint_score')}，"
            f"soft={breakdown.get('soft_constraint_score')}，risk={breakdown.get('risk_penalty')}。"
        )
    return "\n".join(lines)


def _format_channel_table(channels: dict[str, Any], timings: dict[str, Any] | None = None) -> list[str]:
    timings = timings or {}
    lines = [
        "",
        "| 序号 | 召回通道 | 使用字段 | 使用查询/词 | 如何召回 | 命中 | 耗时/状态 | 召回到的信息 |",
        "| --- | --- | --- | --- | --- | ---: | --- | --- |",
    ]
    ordered_names = [name for name in CHANNEL_ORDER if name in channels]
    ordered_names.extend(name for name in channels if name not in ordered_names)
    if not ordered_names:
        lines.append("| 1 | 未记录 | - | - | - | 0 | - |")
        return lines
    for index, name in enumerate(ordered_names, start=1):
        payload = channels.get(name) if isinstance(channels.get(name), dict) else {}
        timing = timings.get(name) if isinstance(timings.get(name), dict) else {}
        lines.append(
            "| "
            + " | ".join(
                [
                    str(index),
                    _escape_table(CHANNEL_LABELS.get(name, name)),
                    _escape_table(_join_terms(payload.get("fields") or [])),
                    _escape_table(_channel_query_terms(payload)),
                    _escape_table(str(payload.get("method") or "")),
                    str(payload.get("hits", 0)),
                    _escape_table(_channel_timing_text(timing)),
                    _escape_table(_join_terms(payload.get("top_products") or []) or "未命中"),
                ]
            )
            + " |"
        )
    return lines


def _channel_timing_text(timing: dict[str, Any]) -> str:
    if not timing:
        return "未记录"
    parts = []
    if timing.get("tier"):
        parts.append(f"tier={timing.get('tier')}")
    if timing.get("elapsed_ms") is not None:
        parts.append(f"{timing.get('elapsed_ms')}ms")
    if timing.get("timeout"):
        parts.append("timeout")
    if timing.get("error"):
        parts.append(f"error={timing.get('error')}")
    if timing.get("valid_hits") is not None or timing.get("invalid_hits") is not None:
        parts.append(f"valid={int(timing.get('valid_hits') or 0)}")
        parts.append(f"invalid={int(timing.get('invalid_hits') or 0)}")
    return "；".join(parts) or "ok"


def _compact_search_input(search_args: dict[str, Any]) -> dict[str, Any]:
    keys = [
        "query",
        "category",
        "subcategory",
        "brand",
        "min_price",
        "max_price",
        "excluded_terms",
        "recall_terms",
        "boost_terms",
        "query_expansion_terms",
        "retrieval_focus",
        "hard_constraints",
        "soft_constraints",
        "negative_constraints",
        "inferred_constraints",
        "relaxable_constraints",
        "non_relaxable_constraints",
        "core_product_type",
        "core_product_aliases",
        "must_match_product_type",
        "taxonomy_path",
        "blocked_product_types",
        "allowed_product_type_aliases",
    ]
    return {key: search_args.get(key) for key in keys if search_args.get(key) not in (None, "", [], {})}


def _stage_summary(attempt: dict[str, Any]) -> dict[str, Any]:
    return {
        "query": attempt.get("query"),
        "category": attempt.get("category"),
        "subcategory": attempt.get("subcategory"),
    }


def _channel_query_terms(payload: dict[str, Any]) -> str:
    parts: list[str] = []
    if payload.get("query"):
        parts.append(f"query={payload.get('query')}")
    if payload.get("terms"):
        parts.append(f"terms={_join_terms(payload.get('terms') or [])}")
    if payload.get("rank_terms"):
        parts.append(f"rank_terms={_join_terms(payload.get('rank_terms') or [])}")
    if payload.get("filters"):
        parts.append(f"filters={_inline_kv(payload.get('filters') or {})}")
    return "；".join(part for part in parts if part) or "-"


def _inline_kv(payload: dict[str, Any]) -> str:
    if not isinstance(payload, dict) or not payload:
        return "无"
    parts: list[str] = []
    for key, value in payload.items():
        if value in (None, "", [], {}):
            continue
        if isinstance(value, list):
            parts.append(f"{key}=[{_join_terms(value)}]")
        elif isinstance(value, dict):
            parts.append(f"{key}={{{_inline_kv(value)}}}")
        else:
            parts.append(f"{key}={value}")
    return "；".join(parts) or "无"


def _join_terms(values: list[Any]) -> str:
    return "、".join(str(value) for value in values if value not in (None, ""))


def _escape_table(value: str) -> str:
    return str(value or "").replace("|", "\\|").replace("\n", " ")


def _limit_list(value: Any, limit: int) -> Any:
    if isinstance(value, list):
        return value[:limit]
    return value


def _truncate(value: str, limit: int) -> str:
    text = value.replace("\n", " ").strip()
    return text if len(text) <= limit else f"{text[:limit]}..."


def _looks_like_bad_compose_text(text: str) -> bool:
    markers = [
        "请生成导购回复",
        "基于你的原则和事实边界",
        "请用自然中文生成简洁导购回复",
        "请基于候选商品 JSON",
        "候选商品 JSON",
        "不要输出 JSON",
    ]
    return any(marker in text for marker in markers)


def _jsonable(value: Any) -> Any:
    if isinstance(value, str):
        return _redact_large_data_url(value)
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    if is_dataclass(value):
        return _jsonable(asdict(value))
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (UUID, Decimal)):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    return value


def _redact_large_data_url(value: str) -> str:
    text = str(value)
    if text.startswith("data:image/"):
        prefix = text.split(",", 1)[0]
        return f"{prefix},<redacted>"
    return text


def _dumps(value: Any) -> str:
    return json.dumps(_jsonable(value), ensure_ascii=False, indent=2, default=str)


def _custom_image_cases(values: list[str]) -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    for index, value in enumerate(values, start=1):
        image, separator, question = str(value or "").partition("::")
        if not separator or not image.strip() or not question.strip():
            raise ValueError("--image-case must use IMAGE::QUESTION format")
        cases.append(
            {
                "case_type": "image_text",
                "question": question.strip(),
                "image": image.strip(),
                "label": f"custom_image_case_{index}",
            }
        )
    return cases


def _attachments_for_run_case(run_case: dict[str, Any], *, base_url: str) -> list[ChatAttachment]:
    if run_case.get("case_type") != "image_text":
        return []
    image = run_case.get("image")
    images = run_case.get("images") if isinstance(run_case.get("images"), list) else ([image] if image else [])
    attachments: list[ChatAttachment] = []
    for item in images[:3]:
        image_path = Path(str(item))
        image_name = str(image_path if image_path.is_absolute() else image_path.name)
        attachments.append(_debug_attachment_for_image(image_name, base_url=base_url))
    return attachments


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run text and image-text debug questions through the agent search chain."
    )
    parser.add_argument(
        "--base-url", default="http://localhost:8000", help="Base URL used to build public product/image URLs."
    )
    parser.add_argument("--output", help="Optional markdown output path.")
    parser.add_argument(
        "--question", action="append", help="Override default questions. Repeat this flag for multiple cases."
    )
    parser.add_argument(
        "--image-case",
        action="append",
        metavar="IMAGE::QUESTION",
        help="Add an image-text case. IMAGE is relative to backend/var unless absolute. Repeat for multiple cases.",
    )
    parser.add_argument(
        "--skip-default-image-cases",
        action="store_true",
        help="Run only text questions and custom --image-case values.",
    )
    parser.add_argument("--planning-timeout", type=float, default=75.0, help="Per-case UnifiedPlanningNode timeout.")
    parser.add_argument("--image-timeout", type=float, default=45.0, help="Per-case ImageUnderstandNode timeout.")
    parser.add_argument("--search-timeout", type=float, default=90.0, help="Per-case SearchToolNode timeout.")
    parser.add_argument("--compose-timeout", type=float, default=120.0, help="Per-case ComposeNode timeout.")
    args = parser.parse_args()

    questions = args.question or DEFAULT_QUESTIONS
    run_cases: list[dict[str, Any]] = [{"question": question, "case_type": "text"} for question in questions]
    if not args.skip_default_image_cases:
        run_cases.extend({"case_type": "image_text", **case} for case in DEFAULT_IMAGE_CASES)
    run_cases.extend(_custom_image_cases(args.image_case or []))
    cases: list[dict[str, Any]] = []
    output_path = Path(args.output) if args.output else None
    if output_path is not None:
        if not output_path.is_absolute():
            output_path = Path.cwd() / output_path
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            "\n".join(
                [
                    "# Agent Search Chain Debug Report",
                    "",
                    f"- generated_at: {datetime.now().isoformat(timespec='seconds')}",
                    f"- cases: {len(run_cases)}",
                    f"- text_cases: {sum(1 for item in run_cases if item.get('case_type') == 'text')}",
                    f"- image_text_cases: {sum(1 for item in run_cases if item.get('case_type') == 'image_text')}",
                    "",
                ]
            ),
            encoding="utf-8",
        )
    for index, run_case in enumerate(run_cases, start=1):
        question = str(run_case["question"])
        attachments = _attachments_for_run_case(run_case, base_url=args.base_url)
        print(f"[debug_search_chain] running case {index}/{len(run_cases)}: {question}", file=sys.stderr)
        case = await _run_case(
            question,
            base_url=args.base_url,
            planning_timeout=args.planning_timeout,
            image_timeout=args.image_timeout,
            search_timeout=args.search_timeout,
            compose_timeout=args.compose_timeout,
            attachments=attachments,
            case_label=run_case.get("label"),
        )
        cases.append(case)
        if output_path is not None:
            with output_path.open("a", encoding="utf-8") as handle:
                handle.write(_format_case(index, case))
                handle.write("\n")

    lines = [
        "# Agent Search Chain Debug Report",
        "",
        f"- generated_at: {datetime.now().isoformat(timespec='seconds')}",
        f"- cases: {len(cases)}",
        f"- text_cases: {sum(1 for item in cases if (item.get('input') or {}).get('case_type') == 'text')}",
        f"- image_text_cases: {sum(1 for item in cases if (item.get('input') or {}).get('case_type') == 'image_text')}",
        "",
    ]
    for index, case in enumerate(cases, start=1):
        lines.append(_format_case(index, case))
    output = "\n".join(lines)
    print(output)

    if output_path is not None:
        print(f"[debug_search_chain] wrote report: {output_path}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
