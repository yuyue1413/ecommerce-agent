from __future__ import annotations

from collections.abc import AsyncIterator
from time import perf_counter

from app.agent.graph.nodes.base import BaseNode
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.services.multimodal.visual_taxonomy import (
    apply_visual_category_to_payload,
    build_same_product_visual_query,
    infer_visual_category,
)


class VisualCategoryInferNode(BaseNode):
    trace_step = "visual_category_infer"
    status_stage = "visual_category_infer"
    status_text = "正在识别图片商品类目..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        rewrite = state.search_rewrite or state.analysis.get("search_rewrite") or {}
        visual_terms = _unique([*(state.analysis.get("visual_terms") or []), *(rewrite.get("visual_terms") or [])])[:16]
        visual_attributes = _merge_dicts(state.analysis.get("visual_attributes"), rewrite.get("visual_attributes"))
        image_intent = rewrite.get("image_intent") or state.analysis.get("image_intent")
        inferred = infer_visual_category(visual_terms, visual_attributes)

        status = "skipped"
        if image_intent == "same_product" and visual_terms and inferred:
            status = "success"
            state.analysis = apply_visual_category_to_payload(state.analysis, inferred)
            state.search_rewrite = apply_visual_category_to_payload(dict(rewrite), inferred)
            subcategory = state.search_rewrite.get("subcategory") or state.analysis.get("subcategory")
            query = build_same_product_visual_query(
                query="图片同款",
                category=state.search_rewrite.get("category") or state.analysis.get("category"),
                subcategory=subcategory,
                visual_terms=visual_terms,
                boost_terms=state.search_rewrite.get("boost_terms") or state.analysis.get("boost_terms") or [],
            )
            state.analysis["query"] = query
            state.search_rewrite["search_query"] = query
            state.analysis["visual_category_infer"] = inferred
            state.search_rewrite["visual_category_infer"] = inferred
            state.current_state["visual_category_infer"] = inferred
            state.current_state["image_intent"] = "same_product"
            state.analysis["search_rewrite"] = state.search_rewrite
        elif image_intent == "same_product" and visual_terms:
            status = "no_match"
            state.analysis["visual_category_infer"] = {}
            state.current_state["visual_category_infer"] = {}

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status=status,
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "image_intent": image_intent,
                "visual_terms": visual_terms,
                "inferred": inferred,
                "query": (state.search_rewrite or {}).get("search_query"),
            },
            observation_summary=f"status={status} category={inferred.get('category') or 'none'}",
        )
        if False:
            yield AgentOutputEvent("noop")


def _unique(values: list[object]) -> list[str]:
    result: list[str] = []
    for value in values:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _merge_dicts(*values: object) -> dict:
    merged: dict = {}
    for value in values:
        if isinstance(value, dict):
            merged.update({key: item for key, item in value.items() if item not in (None, "", [])})
    return merged
