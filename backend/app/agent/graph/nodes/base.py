from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any

from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext, ToolInvocation
from app.agent.tools.base import ToolContext


class BaseNode:
    trace_step = "node"
    status_stage = "node"
    status_text = "正在处理..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        if False:
            yield AgentOutputEvent("noop")


def lock_clarification_analysis(state: AgentGraphState, resolved_query: str, answer_summary: str) -> None:
    state.clarification_rounds = max(state.clarification_rounds, 1)
    state.clarification_completed = True
    state.clarification_answer_summary = answer_summary
    state.pending_clarification = None
    state.action = ""

    next_intent = state.analysis.get("intent", "recommend")
    if next_intent == "clarify":
        next_intent = "recommend"
    state.analysis = {
        **state.analysis,
        "intent": next_intent,
        "query": resolved_query,
        "llm_enough_to_recommend": True,
        "missing_slots": [],
        "clarification": None,
        "clarification_groups": [],
    }
    state.analysis["current_state"] = {
        **(state.analysis.get("current_state") or {}),
        "intent": next_intent,
        "query": resolved_query,
        "clarification_rounds": state.clarification_rounds,
        "clarification_completed": True,
        "clarification_answer_summary": answer_summary,
    }


def tool_context(context: GraphContext, state: AgentGraphState) -> ToolContext:
    return ToolContext(
        base_url=context.base_url,
        user_id=str(state.chat_user_id) if state.chat_user_id else None,
        authenticated_user_id=str(state.cart_user_id) if state.cart_user_id else None,
        session_id=str(state.session_id),
        current_state=state.current_state,
        client_context=context.client_context,
    )


def last_tool_result(state: AgentGraphState, name: str) -> Any:
    for invocation in reversed(state.tool_results):
        if invocation.name == name:
            return invocation.result
    return None


async def run_tool_requests(
    context: GraphContext,
    state: AgentGraphState,
    *,
    allowed_names: set[str] | None,
    trace_step: str,
) -> None:
    requests = [request for request in state.tool_requests if allowed_names is None or request.name in allowed_names]
    state.tool_results = [
        result for result in state.tool_results if allowed_names is not None and result.name not in allowed_names
    ]
    calls = 0
    for request in requests:
        attempts = 1
        for _ in range(attempts):
            if calls >= state.max_tool_calls:
                await context.record_trace(
                    trace_id=state.trace_id,
                    session_id=state.session_id,
                    user_id=state.chat_user_id,
                    step_name=trace_step,
                    status="blocked",
                    observation_summary="max tool calls reached",
                )
                return
            calls += 1
            started_at = perf_counter()
            result = await context.registry.invoke(request.name, tool_context(context, state), request.args)
            latency_ms = round((perf_counter() - started_at) * 1000)
            state.tool_results.append(
                ToolInvocation(name=request.name, args=request.args, result=result, latency_ms=latency_ms)
            )
            tool_trace_args = {
                "input_summary": f"调用工具 {request.name}",
                "search_constraints": request.args if request.name == "search_products" else {},
                "hit_count": _tool_hit_count(result.data),
            }
            metadata = getattr(result.data, "metadata", None)
            if request.name == "search_products":
                tool_trace_args["search_metadata"] = _search_metadata_for_trace(
                    metadata if isinstance(metadata, dict) else {},
                    request_args=request.args,
                    state=state,
                )
            elif isinstance(metadata, dict) and metadata:
                tool_trace_args["search_metadata"] = _safe_search_metadata(metadata)
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=trace_step,
                intent=state.router_decision.intent.value if state.router_decision else None,
                tool_name=request.name,
                tool_args=tool_trace_args,
                observation_summary=result.summary,
                latency_ms=latency_ms,
            )
            if not result.retryable:
                break


def _tool_hit_count(data: Any) -> int | None:
    items = getattr(data, "items", None)
    if isinstance(items, list):
        return len(items)
    if isinstance(data, dict):
        dict_items = data.get("items")
        if isinstance(dict_items, list):
            return len(dict_items)
    return None


def _safe_search_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
    allowed_keys = {
        "trace_id",
        "user_query",
        "rewrite_query",
        "final_stage",
        "fallback_used",
        "rag_hits",
        "catalog_hits",
        "final_hits",
        "valid_hits",
        "invalid_hits",
        "candidate_count",
        "final_product_count",
        "valid_product_count",
        "recall_channels",
        "channel_counts",
        "execution_policy",
        "channel_timings",
        "stage_attempts",
        "search_degradation",
        "score_breakdown",
        "input",
        "executed",
        "filters",
        "constraints",
        "valid_products",
        "filtered_products",
        "invalid_reasons",
        "product_validation",
        "core_product_type",
        "core_product_aliases",
        "must_match_product_type",
        "taxonomy_path",
        "blocked_product_types",
        "allowed_product_type_aliases",
        "question_type",
        "retrieval_focus",
        "hard_constraints",
        "soft_constraints",
        "negative_constraints",
        "price_relaxation_allowed",
        "rating_summary_status",
        "rating_summary_product_count",
        "rating_summary_applied_count",
        "elapsed_ms",
        "rag_result_cache",
    }
    return {key: metadata.get(key) for key in allowed_keys if key in metadata}


def _search_metadata_for_trace(
    metadata: dict[str, Any],
    *,
    request_args: dict[str, Any],
    state: AgentGraphState,
) -> dict[str, Any]:
    safe = _safe_search_metadata(metadata)
    safe["trace_id"] = state.trace_id
    safe["user_query"] = str(getattr(state.request, "message", "") or "")
    safe["rewrite_query"] = str(request_args.get("query") or "")
    safe.setdefault("query_expansion_terms", request_args.get("query_expansion_terms") or [])
    safe.setdefault("boost_terms", request_args.get("boost_terms") or [])
    return safe
