from collections.abc import AsyncIterator
from time import perf_counter

from app.agent.graph.nodes.base import BaseNode, last_tool_result
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.services.context.profile_conflict import find_profile_conflicts
from app.agent.services.recommendation.limits import resolve_recommendation_limit
from app.agent.services.recommendation.ranking import build_no_result_from_search, rerank_search_items


class RerankNode(BaseNode):
    trace_step = "rerank_node"
    status_stage = "rerank"
    status_text = "正在筛选最合适的商品"

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        search_result = last_tool_result(state, "search_products")
        rag_response = search_result.data if search_result else None
        rag_items = getattr(rag_response, "items", []) if rag_response is not None else []
        search_metadata = getattr(rag_response, "metadata", {}) if rag_response is not None else {}
        recall_terms = _recall_terms(search_metadata, state)
        profile_conflicts = _profile_conflicts_for_items(rag_items, state)
        effective_constraints = _effective_search_constraints(state)
        rewrite = _search_rewrite_from_constraints(effective_constraints)
        display_limit = resolve_recommendation_limit(
            effective_constraints.get("recommendation_limit"),
            rewrite.get("recommendation_limit"),
            state.analysis.get("recommendation_limit"),
            state.current_state.get("recommendation_limit"),
        )
        ranked = rerank_search_items(
            items=rag_items,
            search_rewrite=rewrite,
            effective_constraints=effective_constraints,
            recommendation_signals=state.analysis.get("recommendation_signals") or {},
            limit=display_limit,
        )
        state.ranked_products = ranked
        state.analysis["search_hit_count"] = len(rag_items)
        state.analysis["filtered_hit_count"] = len(ranked)
        state.analysis["recommendation_limit"] = display_limit
        state.current_state["ranked_products"] = ranked
        state.current_state["recommendation_limit"] = display_limit
        state.analysis["search_metadata"] = search_metadata
        state.analysis["profile_conflicts"] = profile_conflicts
        state.current_state["search_metadata"] = search_metadata
        state.current_state["profile_conflicts"] = profile_conflicts
        if _is_degraded_search(search_metadata):
            state.analysis["search_degradation"] = search_metadata
            state.current_state["search_degradation"] = search_metadata
        else:
            state.analysis.pop("search_degradation", None)
            state.current_state.pop("search_degradation", None)

        if not ranked:
            state.no_result = build_no_result_from_search(
                effective_constraints=effective_constraints,
                search_rewrite=rewrite,
                hit_count=len(rag_items),
                filtered_hit_count=len(ranked),
                search_metadata=search_metadata if isinstance(search_metadata, dict) else {},
            )
            state.analysis["no_result"] = state.no_result
            state.current_state["no_result"] = state.no_result
        else:
            state.no_result = None
            state.analysis.pop("no_result", None)
            state.current_state.pop("no_result", None)

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status="success",
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "input_summary": "按相关性、硬约束、软偏好、评分和价格适配重排候选商品",
                "decision": {
                    "hit_count": len(rag_items),
                    "ranked_count": len(ranked),
                    "no_result": not ranked,
                    "final_stage": search_metadata.get("final_stage") if isinstance(search_metadata, dict) else None,
                    "fallback_used": bool(search_metadata.get("fallback_used"))
                    if isinstance(search_metadata, dict)
                    else False,
                    "recall_terms": recall_terms,
                    "recommendation_limit": display_limit,
                },
                "search_degradation": search_metadata if _is_degraded_search(search_metadata) else {},
                "recall_terms": recall_terms,
                "ranked_products": [
                    {
                        "product_id": (item.get("product") or {}).get("id"),
                        "rank_score": item.get("rank_score"),
                        "score_breakdown": item.get("score_breakdown"),
                    }
                    for item in ranked[:display_limit]
                ],
                "profile_conflicts": profile_conflicts,
            },
            observation_summary=f"hits={len(rag_items)} ranked={len(ranked)}",
        )
        if False:
            yield AgentOutputEvent("noop")


def _is_degraded_search(metadata: object) -> bool:
    if not isinstance(metadata, dict):
        return False
    final_stage = str(metadata.get("final_stage") or "").strip()
    degradation = metadata.get("search_degradation") if isinstance(metadata.get("search_degradation"), dict) else {}
    return bool(
        metadata.get("fallback_used")
        or final_stage not in {"", "strict", "none"}
        or degradation.get("dropped_soft_terms")
        or degradation.get("relaxed_constraints")
        or metadata.get("index_gap")
    )


def _recall_terms(metadata: object, state: AgentGraphState) -> list[str]:
    terms: list[object] = []
    if isinstance(metadata, dict):
        executed = metadata.get("executed") if isinstance(metadata.get("executed"), dict) else {}
        search_degradation = (
            metadata.get("search_degradation") if isinstance(metadata.get("search_degradation"), dict) else {}
        )
        terms.extend([executed.get("query")])
        terms.extend(search_degradation.get("terms") or [])
    constraints = _effective_search_constraints(state)
    terms.extend([constraints.get("query") or state.analysis.get("query")])
    terms.extend(constraints.get("query_expansion_terms") or [])
    terms.extend(constraints.get("recall_terms") or [])
    return _unique_terms(terms)[:32]


def _profile_conflicts_for_items(rag_items: list[object], state: AgentGraphState) -> list[dict]:
    conflicts: list[dict] = []
    signals = state.analysis.get("recommendation_signals") or {}
    effective_constraints = _effective_search_constraints(state)
    search_rewrite = _search_rewrite_from_constraints(effective_constraints)
    analysis = {
        **(state.analysis or {}),
        "search_rewrite": search_rewrite,
        "effective_constraints": effective_constraints,
    }
    for item in rag_items:
        product = getattr(item, "product", None)
        evidence = getattr(item, "evidence", []) or []
        item_conflicts = find_profile_conflicts(
            product=product,
            evidence=evidence,
            recommendation_signals=signals,
            analysis=analysis,
        )
        for conflict in item_conflicts:
            conflicts.append(
                {
                    "product_id": getattr(product, "id", None),
                    "product_name": getattr(product, "name", None),
                    **conflict,
                }
            )
    return conflicts[:10]


def _effective_search_constraints(state: AgentGraphState) -> dict:
    planning = state.current_state.get("unified_planning") if isinstance(state.current_state, dict) else {}
    search_plan = planning.get("search_plan") if isinstance(planning, dict) else {}
    builder = state.current_state.get("search_request_builder") if isinstance(state.current_state, dict) else {}
    tool_args = builder.get("tool_args") if isinstance(builder, dict) else {}
    if not isinstance(tool_args, dict) or not tool_args:
        for request in state.tool_requests:
            if request.name == "search_products":
                tool_args = request.args
                break
    constraints: dict = {}
    if isinstance(search_plan, dict):
        constraints.update(search_plan)
    if isinstance(tool_args, dict):
        constraints.update(tool_args)
    if isinstance(builder, dict) and builder.get("recommendation_limit") is not None:
        constraints["recommendation_limit"] = builder.get("recommendation_limit")
    elif isinstance(search_plan, dict) and search_plan.get("recommendation_limit") is not None:
        constraints["recommendation_limit"] = search_plan.get("recommendation_limit")
    return {key: value for key, value in constraints.items() if value not in (None, "", [], {})}


def _search_rewrite_from_constraints(constraints: dict) -> dict:
    query = constraints.get("query") or constraints.get("search_query") or ""
    return {
        "source": "unified_planning",
        "search_query": query,
        "query": query,
        "category": constraints.get("category"),
        "subcategory": constraints.get("subcategory"),
        "brand": constraints.get("brand"),
        "min_price": constraints.get("min_price"),
        "max_price": constraints.get("max_price"),
        "excluded_terms": constraints.get("excluded_terms") or [],
        "query_expansion_terms": constraints.get("query_expansion_terms") or [],
        "recall_terms": constraints.get("recall_terms") or [],
        "boost_terms": constraints.get("boost_terms") or [],
        "question_type": constraints.get("question_type"),
        "retrieval_focus": constraints.get("retrieval_focus") or [],
        "image_intent": constraints.get("image_intent"),
        "image_refs": constraints.get("image_refs") or [],
        "visual_terms": constraints.get("visual_terms") or [],
        "visual_attributes": constraints.get("visual_attributes") or {},
        "hard_constraints": constraints.get("hard_constraints") or [],
        "soft_constraints": constraints.get("soft_constraints") or [],
        "negative_constraints": constraints.get("negative_constraints") or [],
        "recommendation_limit": constraints.get("recommendation_limit"),
    }


def _unique_terms(values: list[object]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result
