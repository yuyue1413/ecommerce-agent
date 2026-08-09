from collections.abc import AsyncIterator
from time import perf_counter
from typing import Any

from app.agent.graph.nodes.base import BaseNode
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext, ToolRequest
from app.agent.schemas.intent import CartActionType, CompareType
from app.agent.services.context.resolution import refs_from_text
from app.agent.services.response.service import resolve_cart_add_product, resolve_compare_products
from app.agent.services.recommendation.domain import current_domain_from_analysis
from app.agent.graph.nodes.guard_helpers import (
    cart_action_event_value as _cart_action_event_value,
    direct_cart_item_id as _direct_cart_item_id,
    image_refs_from_state as _image_refs_from_state,
    search_constraints_from_requests as _search_constraints_from_requests,
    split_search_attributes as _split_search_attributes,
    valid_external_image_refs as _valid_external_image_refs,
)
from app.agent.tools.catalog import SearchProductsInput
from pydantic import ValidationError


class GuardNode(BaseNode):
    trace_step = "guard_node"
    status_stage = "guard"
    status_text = "正在整理检索条件..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        started_at = perf_counter()
        prebuilt_tool_requests = list(state.tool_requests or [])
        state.tool_requests = []
        state.guard_block_reason = None
        analysis = state.analysis
        current_domain = current_domain_from_analysis(
            analysis, state.search_rewrite or analysis.get("search_rewrite") or {}
        )
        feature_filter = analysis.get("feature_filter") or {}
        discarded_features = analysis.get("feature_filter_discarded") or []

        if state.action == "cart":
            await self._guard_cart(context, state, analysis)
        elif state.action == "compare":
            await self._guard_compare(context, state, analysis, prebuilt_tool_requests=prebuilt_tool_requests)
        elif state.action == "shopping":
            await self._guard_search(context, state, analysis, prebuilt_tool_requests=prebuilt_tool_requests)
        elif state.action == "memory":
            await self._guard_memory(context, state)

        allowed = set(state.allowed_tools)
        before_count = len(state.tool_requests)
        state.tool_requests = [request for request in state.tool_requests if request.name in allowed]
        dropped = before_count - len(state.tool_requests)

        search_constraints = _search_constraints_from_requests(state.tool_requests)
        rewrite = state.search_rewrite or state.analysis.get("search_rewrite") or {}
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            status="blocked" if state.guard_block_reason else "success",
            intent=state.router_decision.intent.value if state.router_decision else None,
            latency_ms=round((perf_counter() - started_at) * 1000),
            tool_args={
                "input_summary": "校验工具调用、用户权限和推荐约束",
                "decision": {
                    "requests": len(state.tool_requests),
                    "dropped": dropped,
                    "blocked_reason": state.guard_block_reason,
                    "rewrite_source": rewrite.get("source"),
                    "user_need_priority": rewrite.get("user_need_priority", True),
                    "current_domain": current_domain,
                },
                "next_route": state.action or "compose",
                "signals": analysis.get("recommendation_signals") or {},
                "search_constraints": search_constraints,
                "context_items_count": len(state.current_state.get("context_items") or []),
                "rewritten_query": rewrite.get("search_query"),
                "question_type": rewrite.get("question_type"),
                "retrieval_focus": rewrite.get("retrieval_focus") or [],
                "clarification_filter": analysis.get("clarification_filter") or {},
                "user_need_terms": rewrite.get("user_need_terms") or [],
                "feature_filter": feature_filter,
                "discarded_features": discarded_features,
            },
            observation_summary=(
                f"requests={len(state.tool_requests)} dropped={dropped} "
                f"query={search_constraints.get('query') or ''} "
                f"reason={state.guard_block_reason or 'ok'}"
            ),
        )
        if False:
            yield AgentOutputEvent("noop")

    async def _guard_cart(self, context: GraphContext, state: AgentGraphState, analysis: dict[str, Any]) -> None:
        if not state.cart_user_id:
            state.guard_block_reason = "login_required"
            return

        decision = state.router_decision
        cart_action = decision.cart_action if decision and decision.cart_action else CartActionType.UNKNOWN
        slots = decision.slots if decision else None
        state.current_state["last_cart_action"] = {"action": _cart_action_event_value(cart_action)}

        if cart_action == CartActionType.ADD:
            cart_refs = (slots.cart_refs if slots else []) or analysis.get("cart_refs") or []
            product_id = resolve_cart_add_product(cart_refs, state.current_state)
            if not product_id:
                state.guard_block_reason = "cart_product_unresolved"
                return
            state.tool_requests.append(
                ToolRequest(
                    name="add_to_cart",
                    args={"product_id": product_id, "quantity": int((slots.quantity if slots else None) or 1)},
                )
            )
            return

        if cart_action == CartActionType.VIEW:
            state.tool_requests.append(ToolRequest(name="get_cart", args={}))
            return

        if cart_action == CartActionType.CLEAR:
            state.current_state["pending_cart_action"] = {
                "action": cart_action.value,
                "refs": [],
                "quantity": None,
            }
            state.tool_requests.append(ToolRequest(name="get_cart", args={}))
            return

        if cart_action in {CartActionType.REMOVE, CartActionType.UPDATE_QUANTITY}:
            refs = (
                (slots.cart_item_refs if slots else [])
                or (slots.cart_refs if slots else [])
                or refs_from_text(state.request.message)
            )
            item_id = _direct_cart_item_id(refs)
            if item_id:
                if cart_action == CartActionType.REMOVE:
                    state.tool_requests.append(ToolRequest(name="delete_cart_item", args={"item_id": item_id}))
                else:
                    quantity = int((slots.quantity if slots else None) or 1)
                    state.tool_requests.append(
                        ToolRequest(name="update_cart_item", args={"item_id": item_id, "quantity": quantity})
                    )
                return
            state.current_state["pending_cart_action"] = {
                "action": cart_action.value,
                "refs": refs,
                "quantity": slots.quantity if slots else None,
            }
            state.tool_requests.append(ToolRequest(name="get_cart", args={}))
            return

        if cart_action in {CartActionType.CHECKOUT_RELATED, CartActionType.UNKNOWN}:
            state.guard_block_reason = "cart_action_unsupported"
            return

        if context.registry.has("get_cart"):
            state.tool_requests.append(ToolRequest(name="get_cart", args={}))

    async def _guard_compare(
        self,
        context: GraphContext,
        state: AgentGraphState,
        analysis: dict[str, Any],
        *,
        prebuilt_tool_requests: list[ToolRequest] | None = None,
    ) -> None:
        decision = state.router_decision
        compare_type = decision.compare_type if decision and decision.compare_type else CompareType.VAGUE
        slots = decision.slots if decision else None
        if compare_type == CompareType.VAGUE:
            state.guard_block_reason = "compare_refs_unresolved"
            return

        if compare_type == CompareType.CATEGORY_BRANDS:
            await self._guard_search(
                context,
                state,
                analysis,
                prebuilt_tool_requests=prebuilt_tool_requests,
            )
            return

        compare_refs = (slots.compare_refs if slots else []) or analysis.get("compare_refs") or []
        product_refs = (slots.product_refs if slots else []) or resolve_compare_products(
            compare_refs, state.current_state
        )
        if len(product_refs) < 2 and compare_type == CompareType.SELECTED_ITEMS:
            state.guard_block_reason = "compare_refs_unresolved"
            return
        if len(product_refs) < 2 and not compare_refs:
            state.guard_block_reason = "compare_refs_unresolved"
            return
        state.tool_requests.append(
            ToolRequest(
                name="compare_products",
                args={"compare_refs": compare_refs, "product_refs": product_refs},
            )
        )

    async def _guard_search(
        self,
        context: GraphContext,
        state: AgentGraphState,
        analysis: dict[str, Any],
        *,
        prebuilt_tool_requests: list[ToolRequest] | None = None,
    ) -> None:
        if prebuilt_tool_requests:
            if self._guard_prebuilt_search(context, state, analysis, prebuilt_tool_requests):
                return
        state.guard_block_reason = "missing_search_request_builder"

    def _guard_prebuilt_search(
        self,
        context: GraphContext,
        state: AgentGraphState,
        analysis: dict[str, Any],
        prebuilt_tool_requests: list[ToolRequest],
    ) -> bool:
        search_request = next(
            (request for request in prebuilt_tool_requests if request.name == "search_products"), None
        )
        if search_request is None:
            return False
        if "search_products" not in set(state.allowed_tools or []):
            state.guard_block_reason = "search_tool_not_allowed"
            return True
        if not context.registry.has("search_products"):
            state.guard_block_reason = "search_tool_unavailable"
            return True

        rewrite = state.search_rewrite or analysis.get("search_rewrite") or {}
        args = dict(search_request.args or {})
        raw_image_refs = _image_refs_from_state(state, analysis=analysis, rewrite=rewrite, search_args=args)
        if raw_image_refs:
            args["image_refs"] = _valid_external_image_refs(raw_image_refs)
        image_intent = args.get("image_intent") or rewrite.get("image_intent") or analysis.get("image_intent")
        if image_intent == "none":
            image_intent = None
        args["image_intent"] = image_intent
        args = _split_search_attributes(args, image_intent=image_intent)
        query = str(
            args.get("query") or args.get("search_query") or analysis.get("query") or state.request.message
        ).strip()
        if not query:
            state.guard_block_reason = "empty_search_query"
            return True
        args["query"] = query
        if image_intent not in (None, "", "none") and not args.get("image_refs"):
            state.guard_block_reason = "image_unavailable"
            state.analysis["image_unavailable_reason"] = "image_missing"
            return True
        try:
            validated = SearchProductsInput.model_validate(args)
        except ValidationError:
            state.guard_block_reason = "invalid_search_products_input"
            return True
        tool_args = _compact_tool_args(validated.model_dump(mode="python"))
        tool_args["min_price"] = _number_or_none(tool_args.get("min_price"))
        tool_args["max_price"] = _number_or_none(tool_args.get("max_price"))
        tool_args = _compact_tool_args(tool_args)
        standard_constraints = {
            **tool_args,
            "raw_category": args.get("raw_category") or analysis.get("raw_category"),
            "recommendation_limit": state.effective_constraints.get("recommendation_limit"),
            "search_limit": tool_args.get("limit"),
            "search_arg_source_map": state.current_state.get("search_arg_source_map") or {},
            "rule_expansion_applied": False,
        }
        state.tool_requests.append(ToolRequest(name="search_products", args=tool_args))
        state.effective_constraints = standard_constraints
        state.search_rewrite = {
            **(rewrite or {}),
            "search_query": tool_args["query"],
            "query": tool_args["query"],
            "category": tool_args.get("category"),
            "subcategory": tool_args.get("subcategory"),
            "raw_category": standard_constraints["raw_category"],
            "brand": tool_args.get("brand"),
            "min_price": tool_args.get("min_price"),
            "max_price": tool_args.get("max_price"),
            "excluded_terms": tool_args.get("excluded_terms") or [],
            "query_expansion_terms": tool_args.get("query_expansion_terms") or [],
            "recall_terms": tool_args.get("recall_terms") or [],
            "boost_terms": tool_args.get("boost_terms") or [],
            "image_refs": tool_args.get("image_refs") or [],
            "image_intent": tool_args.get("image_intent"),
            "visual_terms": tool_args.get("visual_terms") or [],
            "visual_attributes": tool_args.get("visual_attributes") or {},
            "visual_soft_attributes": tool_args.get("visual_soft_attributes") or {},
            "ranking_hints": tool_args.get("ranking_hints") or [],
            "question_type": tool_args.get("question_type") or "recommendation",
            "retrieval_focus": tool_args.get("retrieval_focus") or [],
            "hard_constraints": tool_args.get("hard_constraints") or [],
            "soft_constraints": tool_args.get("soft_constraints") or [],
            "negative_constraints": tool_args.get("negative_constraints") or [],
            "source": "search_request_builder",
            "rule_expansion_applied": False,
        }
        state.analysis["effective_constraints"] = state.effective_constraints
        state.analysis["search_rewrite"] = state.search_rewrite
        state.current_state["effective_constraints"] = state.effective_constraints
        state.current_state["last_search_rewrite"] = state.search_rewrite
        return True

    async def _guard_memory(self, context: GraphContext, state: AgentGraphState) -> None:
        if not state.cart_user_id:
            state.guard_block_reason = "login_required"
            return
        if not context.registry.has("save_user_memory"):
            state.guard_block_reason = "memory_tool_unavailable"
            return
        for candidate in state.memory_candidates[:5]:
            state.tool_requests.append(
                ToolRequest(
                    name="save_user_memory",
                    args={
                        "key": str(candidate.get("key") or ""),
                        "value": candidate.get("value") or {},
                        "confidence": float(candidate.get("confidence") or 1.0),
                        "source": str(candidate.get("source") or "explicit"),
                    },
                )
            )
        if not state.tool_requests:
            state.guard_block_reason = "no_memory_candidate"


def _number_or_none(value: Any) -> float | int | None:
    if value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


def _compact_tool_args(args: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in (args or {}).items() if value not in (None, "", [], {})}
