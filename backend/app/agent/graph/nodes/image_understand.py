from __future__ import annotations

from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any

from app.agent.graph.nodes.base import BaseNode
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.schemas.intent import RouteIntent, ShoppingIntent
from app.agent.services.multimodal.image_understanding import understand_product_images


class ImageUnderstandNode(BaseNode):
    trace_step = "image_understand"
    status_stage = "image_understand"
    status_text = "Analyzing image style signals"

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        image_refs = _image_refs_from_state(state)
        should_run = (
            state.router_decision is not None
            and state.router_decision.intent == RouteIntent.SHOPPING
            and bool(image_refs)
        )
        if not should_run:
            await context.record_trace(
                trace_id=state.trace_id,
                session_id=state.session_id,
                user_id=state.chat_user_id,
                step_name=self.trace_step,
                status="skipped",
                latency_ms=round((perf_counter() - started_at) * 1000),
                tool_args={"image_ref_count": len(image_refs), "shopping_intent": bool(state.router_decision)},
                observation_summary="skipped",
            )
            if False:
                yield AgentOutputEvent("noop")
            return

        result = await understand_product_images(user_message=state.request.message, image_refs=image_refs)
        visual_terms = _unique_terms(result.get("visual_terms") or [])[:16]
        visual_attributes = result.get("visual_attributes") if isinstance(result.get("visual_attributes"), dict) else {}

        state.analysis["image_understanding"] = result
        state.analysis["visual_terms"] = visual_terms
        state.analysis["visual_attributes"] = visual_attributes
        if result.get("style_summary"):
            state.analysis["style_summary"] = result["style_summary"]
        if result.get("same_product_likelihood") is not None:
            state.analysis["same_product_likelihood"] = result["same_product_likelihood"]
        if result.get("image_intent") and not state.analysis.get("image_intent"):
            state.analysis["image_intent"] = result["image_intent"]

        if _should_continue_after_image_failure(state, result, visual_terms, visual_attributes):
            reason = str(result.get("reason") or "image_understanding_unavailable").strip()
            state.analysis["image_understanding_warning"] = reason
            state.current_state["image_understanding_warning"] = reason

        state.current_state["image_understanding"] = result
        state.current_state["visual_terms"] = visual_terms
        state.current_state["visual_attributes"] = visual_attributes
        if result.get("style_summary"):
            state.current_state["style_summary"] = result["style_summary"]
        if state.analysis.get("image_intent"):
            state.current_state["image_intent"] = state.analysis["image_intent"]

        trace_status = "success" if result.get("used") else "skipped"
        if result.get("reason") == "vision_llm_failed":
            trace_status = "error"

        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status=trace_status,
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "image_ref_count": len(image_refs),
                "enabled": bool(result.get("enabled")),
                "used": bool(result.get("used")),
                "reason": result.get("reason"),
                "error_code": result.get("error_code"),
            },
            error_code=result.get("error_code") if trace_status == "error" else None,
            error_message=result.get("error") if trace_status == "error" else None,
            observation_summary=f"visual_terms={len(visual_terms)} intent={state.analysis.get('image_intent') or 'none'}",
        )
        if False:
            yield AgentOutputEvent("noop")


def _image_refs_from_state(state: AgentGraphState) -> list[str]:
    refs: list[Any] = []
    refs.extend(state.analysis.get("image_refs") or [])
    for attachment in getattr(state.request, "attachments", []) or []:
        if getattr(attachment, "type", "") == "image":
            refs.append(getattr(attachment, "url", ""))
    return _unique_terms(refs)[:3]


def _unique_terms(values: list[Any]) -> list[str]:
    result: list[str] = []
    for value in values or []:
        text = str(value or "").strip()
        if text and text not in result:
            result.append(text)
    return result


def _should_continue_after_image_failure(
    state: AgentGraphState,
    result: dict[str, Any],
    visual_terms: list[str],
    visual_attributes: dict[str, Any],
) -> bool:
    image_intent = str(
        state.analysis.get("image_intent")
        or result.get("image_intent")
        or (
            state.router_decision.shopping_intent.value
            if state.router_decision and state.router_decision.shopping_intent
            else ""
        )
    ).strip()
    if image_intent != ShoppingIntent.SAME_PRODUCT.value:
        return False
    if result.get("used") and (visual_terms or _has_visual_attributes(visual_attributes)):
        return False
    reason = str(result.get("reason") or "").strip()
    return reason in {
        "vision_llm_failed",
        "image_download_failed",
        "image_understanding_unavailable",
    } or not (visual_terms or _has_visual_attributes(visual_attributes))


def _has_visual_attributes(value: dict[str, Any]) -> bool:
    for item in value.values():
        if isinstance(item, list) and any(str(term).strip() for term in item):
            return True
        if not isinstance(item, list) and str(item or "").strip():
            return True
    return False
