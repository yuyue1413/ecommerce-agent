from collections.abc import AsyncIterator
import re
from typing import Any

from app.agent.graph.nodes.base import BaseNode, last_tool_result
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext
from app.agent.services.clarification_service import build_choice_clarification
from app.agent.services.response.compose_helpers import (
    attempted_relaxation_text as _attempted_relaxation_text,
    cards_from_ranked_products as _cards_from_ranked_products,
    cart_action_value as _cart_action_value,
    cart_success_text as _cart_success_text,
    compose_cache_payload as _compose_cache_payload,
    display_limit as _display_limit,
    execution_next_route as _execution_next_route,
    fallback_card_response as _fallback_card_response,
    filter_relevant_items as _filter_relevant_items,
    general_assistant_fallback as _general_assistant_fallback,
    is_same_product_search as _is_same_product_search,
    looks_like_instruction_echo as _looks_like_instruction_echo,
    looks_like_no_match_response as _looks_like_no_match_response,
    profile_safe_card_response as _profile_safe_card_response,
    ranked_llm_messages as _ranked_llm_messages,
    recommendation_block_format_prompt as _recommendation_block_format_prompt,
    relaxation_clarification as _relaxation_clarification,
    same_product_has_reliable_results as _same_product_has_reliable_results,
    same_product_no_result_text as _same_product_no_result_text,
    static_response_for_decision as _static_response_for_decision,
)
from app.agent.services.context.signals import summarize_recommendation_signals
from app.agent.services.hot_query_cache import get_cached_compose_text, store_compose_text
from app.agent.services.context.profile_conflict import active_profile_constraints, text_has_profile_contradiction
from app.agent.services.llm_service import get_llm_client
from app.agent.services.response.style import build_adjusted_inventory_context
from app.agent.services.response.service import build_llm_messages, build_product_cards
from app.agent.services.context.resolution import build_context_items
from app.agent.services.skill_loader import (
    CUSTOMER_SERVICE_STYLE_SKILL_PROMPT,
    PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT,
)


class ComposeNode(BaseNode):
    trace_step = "compose_node"
    status_stage = "compose"
    status_text = "正在整理推荐理由..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        if state.action == "static_response":
            if _execution_next_route(state) == "general":
                async for event in self._compose_general_assistant(state):
                    yield event
            else:
                state.assistant_text = _static_response_for_decision(state)
                yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        elif state.action == "memory":
            async for event in self._compose_memory(state):
                yield event
        elif state.action == "cart":
            async for event in self._compose_cart(state):
                yield event
        elif state.action == "compare":
            async for event in self._compose_compare(context, state):
                yield event
        else:
            async for event in self._compose_shopping(context, state):
                yield event

        rewrite = state.analysis.get("search_rewrite") or {}
        await context.record_trace(
            trace_id=state.trace_id,
            session_id=state.session_id,
            user_id=state.chat_user_id,
            step_name=self.trace_step,
            intent=state.router_decision.intent.value if state.router_decision else None,
            tool_args={
                "input_summary": "根据真实工具结果生成用户可见回复",
                "decision": {
                    "action": state.action,
                    "cards_emitted": len(state.product_cards),
                    "guard_block_reason": state.guard_block_reason,
                    "no_result": bool(state.analysis.get("no_result")),
                    "compose_status": state.analysis.get("compose_status"),
                },
                "rewritten_query": rewrite.get("search_query"),
                "hit_count": state.analysis.get("search_hit_count"),
                "filtered_hit_count": len(state.product_cards),
            },
            observation_summary=state.assistant_text[:200],
        )

    async def _compose_memory(self, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        if state.guard_block_reason == "login_required":
            state.assistant_text = "登录后我可以把这条偏好保存为长期记忆；当前游客会话里我会先临时参考。"
            state.current_state.setdefault("memory_notes", []).append(state.request.message)
        elif not state.memory_candidates:
            state.assistant_text = "我还没有识别到明确要保存的偏好。你可以说“记住我不喜欢酒精”这类更具体的话。"
        else:
            state.assistant_text = "已记住这条偏好，后续推荐会优先参考，但不会覆盖你本轮明确提出的需求。"
        state.assistant_structured_data = {
            "memory_action": {"candidates": state.memory_candidates, "status": state.guard_block_reason or "saved"}
        }
        yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})

    async def _compose_general_assistant(self, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        messages = [
            {
                "role": "system",
                "content": (
                    "你是电商导购应用中的轻量通用助手。请用中文简洁回答用户的普通问题；"
                    "不要编造商品事实、价格、库存、SKU 或优惠信息；不要调用工具；"
                    "如果用户其实需要商品推荐、对比或购物车操作，请提醒其补充商品需求。"
                ),
            },
            {"role": "user", "content": state.request.message},
        ]
        chunks: list[str] = []
        yielded = False
        try:
            async for delta in get_llm_client().stream_chat(messages):
                chunks.append(delta)
                yielded = True
                yield AgentOutputEvent("message", {"content": delta, "mode": "delta"})
            state.assistant_text = "".join(chunks).strip() or _general_assistant_fallback(state)
            if not yielded:
                yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        except Exception:  # noqa: BLE001 - general compose must not break the shopping stream
            state.assistant_text = "".join(chunks).strip() or _general_assistant_fallback(state)
            if not yielded:
                yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})

    async def _compose_cart(self, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        if state.guard_block_reason in {"cart_product_unresolved", "cart_target_unresolved"}:
            action = _cart_action_value(state)
            target = "商品" if action == "add" else "购物车项"
            action_text = "加入购物车的" if action == "add" else "要处理的"
            clarification = {
                "question": f"请选择{action_text}{target}，例如“第一款”或“购物车第二项”。",
                "options": ["第 1 项", "第 2 项", "重新说明"],
            }
            state.assistant_text = clarification["question"]
            state.assistant_structured_data = {"clarification": clarification}
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            yield AgentOutputEvent("clarification", clarification)
            return
        if state.guard_block_reason == "cart_action_unsupported":
            action = _cart_action_value(state)
            state.assistant_text = (
                "这个购物车操作当前还没有对应的业务接口，我不会假装已经完成。你可以先查看、加购、删除或修改数量。"
            )
            state.assistant_structured_data = {"cart_update": {"action": action, "status": "unsupported"}}
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return
        if state.guard_block_reason == "login_required":
            state.assistant_text = "加购需要先登录。你仍然可以继续以游客身份聊天，登录后再把商品加入购物车。"
            state.assistant_structured_data = {
                "cart_update": {"action": _cart_action_value(state), "status": "login_required"}
            }
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return

        action = _cart_action_value(state)
        cart_result = (
            last_tool_result(state, "add_to_cart")
            or last_tool_result(state, "delete_cart_item")
            or last_tool_result(state, "update_cart_item")
            or last_tool_result(state, "get_cart")
        )
        cart = cart_result.data if cart_result else None
        state.assistant_text = _cart_success_text(action)
        state.current_state["last_cart_action"] = {"action": action}
        cart_payload = cart.model_dump(mode="json") if hasattr(cart, "model_dump") else cart
        state.assistant_structured_data = {
            "cart_update": {"action": action, "message": state.assistant_text, "cart": cart_payload}
        }
        yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        yield AgentOutputEvent("cart_update", {"action": action, "message": state.assistant_text, "cart": cart_payload})

    async def _compose_compare(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        compare_result = last_tool_result(state, "compare_products")
        if compare_result is None and (last_tool_result(state, "search_products") is not None or state.ranked_products):
            async for event in self._compose_shopping(context, state):
                yield event
            return
        data = compare_result.data if compare_result else {}
        table = data.get("table") if isinstance(data, dict) else None
        if table is None:
            clarification = {
                "question": "你想对比哪两件商品？可以说“对比第 1 个和第 2 个”，也可以直接输入两个商品名。",
                "options": ["对比第 1 个和第 2 个", "重新推荐", "换一组商品"],
            }
            state.assistant_text = clarification["question"]
            state.assistant_structured_data = {"clarification": clarification}
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            yield AgentOutputEvent("clarification", clarification)
            return

        state.assistant_text = "我按数据库中已提供的信息整理了对比，缺失字段会标为“未提供”。"
        table_payload = table.model_dump(mode="json") if hasattr(table, "model_dump") else table
        state.current_state["last_compare_table"] = table_payload
        state.assistant_structured_data = {"compare_table": table_payload}
        columns = getattr(table, "columns", table_payload.get("columns", []))
        rows = getattr(table, "rows", table_payload.get("rows", []))
        conclusion = getattr(table, "conclusion", table_payload.get("conclusion", ""))
        yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        yield AgentOutputEvent("compare_table", {"columns": columns, "rows": rows, "conclusion": conclusion})
        state.assistant_text = f"{state.assistant_text}\n{conclusion}"

    async def _compose_shopping(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        if state.guard_block_reason == "image_unavailable":
            state.current_state["last_product_cards"] = []
            state.context_items = []
            state.current_state["context_items"] = []
            state.assistant_text = "抱歉，我暂时无法看清您发送的图片，请重新上传或换一张试试。"
            state.assistant_structured_data = {
                "image_unavailable": {
                    "reason": state.analysis.get("image_unavailable_reason") or "unknown",
                }
            }
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return
        if state.guard_block_reason == "visual_category_missing":
            state.current_state["last_product_cards"] = []
            state.context_items = []
            state.current_state["context_items"] = []
            state.assistant_text = _same_product_no_result_text(state)
            state.assistant_structured_data = {"no_result": state.analysis.get("no_result") or {}}
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return

        if state.no_result or state.analysis.get("no_result"):
            async for event in self._compose_no_result(state):
                yield event
            return

        if (
            state.analysis.get("intent") == "clarify"
            and not state.clarification_completed
            and state.clarification_rounds < 1
        ):
            clarification_model = build_choice_clarification(
                message=state.request.message,
                analysis=state.analysis,
                max_groups=1,
            )
            clarification = clarification_model.model_dump(mode="json")
            clarification["options"] = clarification_model.legacy_options
            state.assistant_text = clarification["question"]
            state.assistant_structured_data = {"clarification": clarification}
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            yield AgentOutputEvent("clarification", clarification)
            return

        display_limit = _display_limit(state)
        ranked_items = (state.ranked_products or [])[:display_limit]
        if _is_same_product_search(state) and not _same_product_has_reliable_results(ranked_items):
            state.current_state["last_product_cards"] = []
            state.context_items = []
            state.current_state["context_items"] = []
            state.product_cards = []
            state.assistant_text = _same_product_no_result_text(state)
            state.assistant_structured_data = {
                "product_cards": [],
                "search_rewrite": state.analysis.get("search_rewrite") or {},
                "no_result": {"status": "no_result", "reason": "no_visual_evidence"},
            }
            state.analysis["compose_status"] = "empty_result"
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return
        product_cards = _cards_from_ranked_products(ranked_items, limit=display_limit)
        state.product_cards = [card.model_dump(mode="json") for card in product_cards]
        state.analysis["recommendation_limit"] = display_limit

        if not product_cards:
            state.current_state["last_product_cards"] = []
            state.context_items = []
            state.current_state["context_items"] = []
            state.assistant_text = (
                "暂时没有找到和你需求明确匹配的商品。我不会编造商品信息，可以换个预算、品类或偏好再试。"
            )
            state.assistant_structured_data = {
                "product_cards": [],
                "recommendation_signals": state.analysis.get("recommendation_signals") or {},
                "search_rewrite": state.analysis.get("search_rewrite") or {},
            }
            state.analysis["compose_status"] = "empty_result"
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return

        state.current_state["last_product_cards"] = state.product_cards
        state.context_items = build_context_items(
            state.product_cards,
            source="cards",
            message_id=state.response_message_id,
        )
        state.current_state["context_items"] = state.context_items
        state.assistant_structured_data = {
            "product_cards": state.product_cards,
            "recommendation_signals": state.analysis.get("recommendation_signals") or {},
            "search_rewrite": state.analysis.get("search_rewrite") or {},
        }
        yield AgentOutputEvent("cards", {"items": state.product_cards})

        signal_summary = summarize_recommendation_signals(state.analysis.get("recommendation_signals"))
        search_degradation = state.analysis.get("search_degradation") or {}
        state.assistant_structured_data["search_degradation"] = search_degradation
        profile = active_profile_constraints(state.analysis.get("recommendation_signals") or {})
        if not _should_use_llm_compose(state, search_degradation=search_degradation, profile=profile):
            state.analysis["compose_llm_status"] = "template_first"
            state.analysis["compose_status"] = "success"
            state.assistant_text = _fallback_card_response(state.product_cards, search_degradation)
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return
        messages = _ranked_llm_messages(
            user_message=(state.search_rewrite or state.analysis.get("search_rewrite") or {}).get("search_query")
            or state.analysis.get("query")
            or state.request.message,
            intent=state.analysis.get("intent", "recommend"),
            product_cards=product_cards,
            ranked_items=ranked_items,
        )
        messages.append({"role": "system", "content": CUSTOMER_SERVICE_STYLE_SKILL_PROMPT})
        messages.append({"role": "system", "content": PRODUCT_RECOMMENDATION_FACT_GUARD_PROMPT})
        messages.append(
            {
                "role": "system",
                "content": _recommendation_block_format_prompt(product_cards, display_limit=display_limit),
            }
        )
        if profile.get("profile_terms"):
            messages.append(
                {
                    "role": "system",
                    "content": (
                        "当前用户画像词："
                        + "、".join(profile["profile_terms"])
                        + "。请检查候选商品证据；如果商品明确不适合这些画像词，不要推荐该商品，也不要写出自相矛盾的推荐理由。"
                    ),
                }
            )
        if signal_summary:
            messages.append(
                {
                    "role": "system",
                    "content": f"推荐解释中可自然提及这些已应用的偏好或场景信号：{signal_summary}。不要编造商品事实。",
                }
            )
        if search_degradation:
            messages.append(
                {
                    "role": "system",
                    "content": (
                        build_adjusted_inventory_context(search_degradation)
                        + "回复要自然、简短，像客服在解释取舍；不要出现系统、检索或项目术语。"
                    ),
                }
            )
        compose_cache_payload = None
        if not state.request.attachments:
            compose_cache_payload = _compose_cache_payload(
                query=state.request.message,
                intent=state.analysis.get("intent", "recommend"),
                product_cards=product_cards,
                display_limit=display_limit,
                signal_summary=signal_summary,
                search_degradation=search_degradation,
                profile=profile,
            )
            cached_text = get_cached_compose_text(payload=compose_cache_payload)
            if cached_text:
                state.analysis["compose_llm_status"] = "cache_hit"
                state.analysis["compose_status"] = "success"
                state.assistant_text = cached_text
                yield AgentOutputEvent("message", {"content": cached_text, "mode": "delta"})
                return
        stream_chat = context.llm_stream_chat or get_llm_client().stream_chat
        generated_text = ""
        try:
            async for delta in stream_chat(messages):
                if not delta:
                    continue
                generated_text += delta
        except Exception as exc:  # noqa: BLE001 - cards already carry verified product facts
            state.analysis["compose_llm_status"] = "failed"
            state.analysis["compose_llm_error"] = exc.__class__.__name__
            state.analysis["compose_status"] = "fallback_success"
            state.assistant_text = _fallback_card_response(state.product_cards, search_degradation)
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return
        else:
            state.analysis["compose_llm_status"] = "success"

        state.assistant_text = generated_text.strip()
        if (
            not state.assistant_text
            or _looks_like_no_match_response(state.assistant_text)
            or _looks_like_instruction_echo(state.assistant_text)
        ):
            if _looks_like_instruction_echo(state.assistant_text):
                state.analysis["compose_llm_status"] = "instruction_echo_fallback"
            state.analysis["compose_status"] = "fallback_success"
            state.assistant_text = _fallback_card_response(state.product_cards, search_degradation)
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        elif text_has_profile_contradiction(state.assistant_text, state.analysis.get("recommendation_signals") or {}):
            state.analysis["compose_status"] = "fallback_success"
            state.assistant_text = _profile_safe_card_response(state.product_cards)
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        else:
            validation_status = _compose_validation_status(state.assistant_text, product_cards)
            if validation_status != "success":
                state.analysis["compose_status"] = validation_status
                state.assistant_text = _fallback_card_response(state.product_cards, search_degradation)
                yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
                return
            state.analysis["compose_status"] = "success"
            if compose_cache_payload is not None:
                store_compose_text(payload=compose_cache_payload, text=state.assistant_text)
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})

    async def _compose_no_result(self, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        no_result = state.no_result or state.analysis.get("no_result") or {}
        if _is_same_product_search(state):
            state.assistant_text = _same_product_no_result_text(state)
            state.assistant_structured_data = {"no_result": no_result}
            state.analysis["compose_status"] = "empty_result"
            yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
            return
        constraints = _compose_search_constraints(state)
        category = no_result.get("category") or constraints.get("category") or state.analysis.get("category") or "商品"
        min_available = no_result.get("min_available_price")
        relaxations = no_result.get("suggested_relaxations") or []
        if no_result.get("relaxations_exhausted"):
            attempted_text = _attempted_relaxation_text(no_result.get("attempted_relaxations") or [])
            state.assistant_text = (
                f"我已经按{category}帮你扩大范围看过了"
                f"{attempted_text}，但当前商品库里还是暂时没有合适商品。"
                "可以换一个更具体的商品名、品牌或使用场景，我再帮你重新找。"
            )
            relaxations = []
        elif min_available is not None and constraints.get("max_price") is not None:
            state.assistant_text = (
                f"当前{category}类商品最低价是 {float(min_available):.0f} 元，"
                f"暂时没有 {float(constraints['max_price']):.0f} 元以内的。"
            )
        else:
            state.assistant_text = _specific_no_result_text(state, category=category)
        if relaxations:
            labels = "、".join(str(item.get("label") or "") for item in relaxations if item.get("label"))
            if labels:
                state.assistant_text += f" 可以试试：{labels}。"

        clarification = _relaxation_clarification(no_result)
        state.assistant_structured_data = {"no_result": no_result, "clarification": clarification}
        state.analysis["compose_status"] = "empty_result"
        yield AgentOutputEvent("message", {"content": state.assistant_text, "mode": "delta"})
        if clarification["groups"]:
            yield AgentOutputEvent("clarification", clarification)


def _specific_no_result_text(state: AgentGraphState, *, category: str) -> str:
    constraints = _compose_search_constraints(state)
    metadata = state.analysis.get("search_metadata") or state.current_state.get("search_metadata") or {}
    query = str(
        constraints.get("query")
        or constraints.get("search_query")
        or (state.search_rewrite or {}).get("search_query")
        or state.request.message
        or ""
    ).strip()
    terms = _visible_need_terms(constraints, metadata)
    budget = _budget_text(constraints)
    subject = "、".join([part for part in [budget, *terms[:4], category if category != "商品" else ""] if part])
    if not subject:
        subject = query or category
    text = f"我按“{subject}”检索了商品库，但当前没有找到同时满足这些条件的商品。"
    degradation = (
        metadata.get("search_degradation")
        if isinstance(metadata, dict) and isinstance(metadata.get("search_degradation"), dict)
        else {}
    )
    soft_terms = _clean_terms(degradation.get("dropped_soft_terms") or constraints.get("soft_constraints") or [])
    suggestions: list[str] = []
    if soft_terms:
        suggestions.append(f"先保留预算，放宽“{'/'.join(soft_terms[:3])}”要求")
    subcategory = str(constraints.get("subcategory") or "").strip()
    if subcategory:
        suggestions.append(f"扩大到相近的{subcategory}/同类商品")
    brand = str(constraints.get("brand") or "").strip()
    if brand:
        suggestions.append("暂不限定品牌")
    if not suggestions:
        suggestions.append("补充偏好的品牌、材质或使用场景")
    return text + "可以" + "，或".join(suggestions[:2]) + "。"


def _compose_validation_status(text: str, product_cards: list[Any]) -> str:
    content = str(text or "").strip()
    if len(content) < 20:
        return "incomplete"
    allowed_ids = {str(getattr(card, "product_id", "") or "") for card in product_cards}
    emitted_ids = set(re.findall(r"\[\[PRODUCT_CARD:([^\]]+)\]\]", content))
    if emitted_ids and not emitted_ids <= allowed_ids:
        return "invalid_products"
    if product_cards and not emitted_ids:
        return "incomplete"
    return "success"


def _should_use_llm_compose(
    state: AgentGraphState,
    *,
    search_degradation: dict[str, Any],
    profile: dict[str, Any],
) -> bool:
    message = str(state.request.message or "")
    if state.request.attachments or _is_same_product_search(state):
        return True
    if profile.get("profile_terms"):
        return True
    degradation = (
        search_degradation.get("search_degradation")
        if isinstance(search_degradation.get("search_degradation"), dict)
        else search_degradation
    )
    if isinstance(degradation, dict) and (
        degradation.get("fallback_used")
        or degradation.get("relaxed_constraints")
        or degradation.get("dropped_soft_terms")
    ):
        return True
    return any(marker in message for marker in ["为什么", "原因", "对比", "区别", "取舍", "详细"])


def _visible_need_terms(constraints: dict[str, Any], metadata: dict[str, Any]) -> list[str]:
    values: list[Any] = []
    values.extend(constraints.get("preferences") or [])
    values.extend(constraints.get("boost_terms") or [])
    values.extend(constraints.get("retrieval_focus") or [])
    if isinstance(metadata, dict):
        degradation = metadata.get("search_degradation") if isinstance(metadata.get("search_degradation"), dict) else {}
        values.extend(degradation.get("dropped_soft_terms") or [])
    return _clean_terms(values)


def _compose_search_constraints(state: AgentGraphState) -> dict[str, Any]:
    planning = state.current_state.get("unified_planning") if isinstance(state.current_state, dict) else {}
    search_plan = planning.get("search_plan") if isinstance(planning, dict) else {}
    builder = state.current_state.get("search_request_builder") if isinstance(state.current_state, dict) else {}
    tool_args = builder.get("tool_args") if isinstance(builder, dict) else {}
    constraints: dict[str, Any] = {}
    if isinstance(search_plan, dict):
        constraints.update(search_plan)
    if isinstance(tool_args, dict):
        constraints.update(tool_args)
    if not constraints:
        constraints.update(state.effective_constraints or state.analysis.get("effective_constraints") or {})
    return {key: value for key, value in constraints.items() if value not in (None, "", [], {})}


def _budget_text(constraints: dict[str, Any]) -> str:
    min_price = constraints.get("min_price")
    max_price = constraints.get("max_price")
    if min_price not in (None, "") and max_price not in (None, ""):
        return f"{float(min_price):.0f}-{float(max_price):.0f}元"
    if max_price not in (None, ""):
        return f"{float(max_price):.0f}元以内"
    if min_price not in (None, ""):
        return f"{float(min_price):.0f}元以上"
    return ""


def _clean_terms(values: list[Any]) -> list[str]:
    result: list[str] = []
    blocked = {"soft_preferences", "query_expansion_terms", "catalog_same_category", "subcategory"}
    for value in values or []:
        text = str(value or "").strip()
        if not text or text in blocked:
            continue
        for prefix in ("boost:", "soft:", "hard:", "category:", "subcategory:"):
            if text.startswith(prefix):
                text = text.removeprefix(prefix)
        if text and text not in result:
            result.append(text)
    return result
