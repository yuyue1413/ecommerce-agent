import json
import logging
from typing import Any
from uuid import UUID

from fastapi import HTTPException

from app.core.config import get_settings
from app.agent.repositories.trace_repository import fetch_agent_trace_steps, insert_agent_trace_step
from app.agent.schemas.trace import AgentTraceStep, TraceTimelineError, TraceTimelineResponse, TraceTimelineStep

logger = logging.getLogger(__name__)


async def record_agent_trace_step(
    *,
    trace_id: str,
    step_name: str,
    session_id: UUID | None = None,
    message_id: UUID | None = None,
    user_id: UUID | None = None,
    intent: str | None = None,
    status: str = "success",
    tool_name: str | None = None,
    tool_args: dict[str, Any] | None = None,
    observation_summary: str | None = None,
    prompt_tokens: int | None = None,
    completion_tokens: int | None = None,
    latency_ms: int | None = None,
    error_code: str | None = None,
    error_message: str | None = None,
) -> None:
    if not get_settings().enable_debug_trace_api:
        return
    try:
        await insert_agent_trace_step(
            AgentTraceStep(
                trace_id=trace_id,
                session_id=session_id,
                message_id=message_id,
                user_id=user_id,
                step_name=step_name,
                intent=intent,
                status=status,
                tool_name=tool_name,
                tool_args=tool_args or {},
                observation_summary=observation_summary,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                latency_ms=latency_ms,
                error_code=error_code,
                error_message=error_message,
            )
        )
    except Exception as exc:
        logger.warning("Failed to write agent trace step: trace_id=%s step=%s error=%s", trace_id, step_name, exc)


async def get_trace_timeline(trace_id: str) -> TraceTimelineResponse:
    rows = await fetch_agent_trace_steps(trace_id)
    if not rows:
        raise HTTPException(status_code=404, detail={"code": "TRACE_NOT_FOUND", "message": "Trace not found"})
    return build_trace_timeline(trace_id=trace_id, rows=rows)


def build_trace_timeline(*, trace_id: str, rows: list[dict[str, Any]]) -> TraceTimelineResponse:
    steps = [_format_step(row) for row in rows]
    intent = next((step.intent for step in steps if step.intent), None)
    has_error = any(step.status == "error" or step.error is not None for step in steps)
    status = "error" if has_error else "success"
    total_latency_ms = sum(step.latency_ms or 0 for step in steps) or None

    summary_parts = []
    if intent:
        summary_parts.append(f"识别为 {intent}")
    if steps:
        summary_parts.append(f"共 {len(steps)} 个步骤")
    if total_latency_ms is not None:
        summary_parts.append(f"累计记录耗时 {total_latency_ms}ms")
    if has_error:
        summary_parts.append("存在错误步骤")
    summary = "；".join(summary_parts) or "暂无可解释步骤"

    return TraceTimelineResponse(
        trace_id=trace_id,
        status=status,
        intent=intent,
        summary=summary,
        total_latency_ms=total_latency_ms,
        steps=steps,
    )


def _format_step(row: dict[str, Any]) -> TraceTimelineStep:
    row = {**row, "tool_args": _parse_tool_args(row.get("tool_args"))}
    step_name = str(row.get("step_name") or "")
    title, description = _describe_step(step_name, row)
    error = None
    if row.get("error_code") or row.get("error_message"):
        error = TraceTimelineError(code=row.get("error_code"), message=row.get("error_message"))
    return TraceTimelineStep(
        step_name=step_name,
        title=title,
        description=description,
        intent=row.get("intent"),
        status=str(row.get("status") or "success"),
        tool_name=row.get("tool_name"),
        tool_args_summary=_redact_value(row.get("tool_args") or {}),
        observation_summary=row.get("observation_summary"),
        latency_ms=row.get("latency_ms"),
        error=error,
        created_at=row.get("created_at"),
    )


def _describe_step(step_name: str, row: dict[str, Any]) -> tuple[str, str]:
    tool_args = row.get("tool_args") or {}
    observation = row.get("observation_summary")
    structured = _structured_description(tool_args)
    mapping = {
        "request_received": ("收到用户请求", structured or "后端收到用户消息，并创建本轮 Trace。"),
        "sse_emit": ("发送流式事件", structured or observation or "已向客户端发送 SSE 状态事件。"),
        "unified_planning_node": ("统一规划", structured or _router_description(row)),
        "rule_fallback": (
            "规则降级",
            structured or observation or "LLM 统一规划不可用、超时或校验失败，回退到确定性规则。",
        ),
        "memory_load": ("MemoryLoadNode", structured or observation or "读取用户偏好，并转换为推荐信号。"),
        "context_load": (
            "ContextNode",
            structured or observation or "读取时间、位置、天气等场景信息，并转换为推荐信号。",
        ),
        "human_clarify": ("ClarifyNode", structured or observation or "向用户发起一轮选择题澄清。"),
        "resume_received": ("收到澄清答案", structured or observation or "收到用户选择，继续同一个会话线程。"),
        "clarification_locked": ("锁定澄清结果", structured or observation or "本轮澄清已完成，后续直接进入检索。"),
        "guard_node": ("GuardNode", structured or observation or "校验登录、参数、引用和工具白名单。"),
        "search_request_builder": (
            "SearchRequestBuilder",
            structured or observation or "整理规划结果并生成商品检索参数。",
        ),
        "tool_node": ("ToolNode", _tool_description(row, structured or observation, "调用注册工具。")),
        "rag_search": ("检索商品库", _tool_description(row, structured or observation, "基于用户需求检索商品库。")),
        "search_tool_node": (
            "SearchToolNode",
            _tool_description(row, structured or observation, "基于用户需求检索商品库。"),
        ),
        "compare_tool_node": (
            "CompareToolNode",
            _tool_description(row, structured or observation, "读取商品详情并构造结构化对比。"),
        ),
        "cart_tool_node": (
            "CartToolNode",
            _tool_description(row, structured or observation, "执行购物车相关业务操作。"),
        ),
        "memory_tool_node": (
            "MemoryToolNode",
            _tool_description(row, structured or observation, "保存或删除用户长期偏好。"),
        ),
        "memory_write": ("MemoryWriteNode", structured or observation or "整理本轮可沉淀的会话记忆。"),
        "compose_node": ("ComposeNode", structured or observation or "根据工具结果组织用户可见回复。"),
        "exit_node": ("ExitNode", structured or observation or "保存会话状态、消息和最终 Trace。"),
        "final_response": ("完成回复", structured or observation or "本轮回复已完成。"),
        "error": ("发生错误", row.get("error_message") or structured or observation or "本轮处理出现错误。"),
    }
    return mapping.get(step_name, (step_name or "未知步骤", structured or observation or "已记录该 Agent 步骤。"))


def _structured_description(tool_args: dict[str, Any]) -> str:
    parts = []
    if tool_args.get("input_summary"):
        parts.append(str(tool_args["input_summary"]))
    if tool_args.get("decision"):
        parts.append(f"决策：{_compact(tool_args['decision'])}")
    if tool_args.get("next_route"):
        parts.append(f"下一步：{tool_args['next_route']}")
    if tool_args.get("rewritten_query"):
        parts.append(f"检索意图：{tool_args['rewritten_query']}")
    if tool_args.get("hit_count") is not None:
        parts.append(f"命中 {tool_args['hit_count']} 个结果")
    if tool_args.get("filtered_hit_count") is not None:
        parts.append(f"过滤后 {tool_args['filtered_hit_count']} 个结果")
    if tool_args.get("signals"):
        parts.append(f"信号：{_compact(tool_args['signals'])}")
    if tool_args.get("search_constraints"):
        parts.append(f"检索条件：{_compact(tool_args['search_constraints'])}")
    return "；".join(parts)


def _router_description(row: dict[str, Any]) -> str:
    args = row.get("tool_args") or {}
    source = args.get("source")
    confidence = args.get("confidence")
    intent = row.get("intent")
    parts = []
    if intent:
        parts.append(f"将用户消息识别为 {intent}")
    if source:
        parts.append(f"来源 {source}")
    if confidence is not None:
        parts.append(f"置信度 {confidence}")
    return "；".join(parts) or row.get("observation_summary") or "完成意图识别。"


def _tool_description(row: dict[str, Any], observation: str | None, fallback: str) -> str:
    parts = []
    if row.get("tool_name"):
        parts.append(f"调用 {row['tool_name']}")
    parts.append(observation or fallback)
    return "；".join(parts)


def _compact(value: Any) -> str:
    redacted = _redact_value(value)
    text = json.dumps(redacted, ensure_ascii=False, default=str)
    return text[:260] + ("..." if len(text) > 260 else "")


def _redact_value(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: ("***" if _is_sensitive_key(key) else _redact_value(item)) for key, item in value.items()}
    if isinstance(value, list):
        return [_redact_value(item) for item in value]
    return value


def _parse_tool_args(value: Any) -> dict[str, Any]:
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
        except json.JSONDecodeError:
            return {"raw": value}
        return parsed if isinstance(parsed, dict) else {"raw": parsed}
    if value is None:
        return {}
    return {"raw": value}


def _is_sensitive_key(key: str) -> bool:
    lowered = key.lower()
    return any(word in lowered for word in ["token", "password", "api_key", "apikey", "secret", "authorization"])
