from collections.abc import AsyncIterator

from typing import Any

from app.agent.graph.nodes.base import BaseNode, last_tool_result, run_tool_requests
from app.agent.graph.state import AgentGraphState, AgentOutputEvent, GraphContext, ToolRequest


class SearchToolNode(BaseNode):
    trace_step = "search_tool_node"
    status_stage = "tool"
    status_text = "正在检索商品库..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        await run_tool_requests(context, state, allowed_names={"search_products"}, trace_step=self.trace_step)
        if False:
            yield AgentOutputEvent("noop")


class CompareToolNode(BaseNode):
    trace_step = "compare_tool_node"
    status_stage = "tool"
    status_text = "正在整理商品对比..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        await run_tool_requests(context, state, allowed_names={"compare_products"}, trace_step=self.trace_step)
        if False:
            yield AgentOutputEvent("noop")


class CartToolNode(BaseNode):
    trace_step = "cart_tool_node"
    status_stage = "tool"
    status_text = "正在处理购物车..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        pending = state.current_state.get("pending_cart_action") if isinstance(state.current_state, dict) else None
        if isinstance(pending, dict):
            await run_tool_requests(context, state, allowed_names={"get_cart"}, trace_step=self.trace_step)
            cart_result = last_tool_result(state, "get_cart")
            action = str(pending.get("action") or "")
            if action == "clear":
                item_ids = _cart_item_ids(cart_result.data if cart_result else None)
                state.current_state["last_cart_action"] = {"action": "clear"}
                for item_id in item_ids:
                    state.tool_requests = [ToolRequest(name="delete_cart_item", args={"item_id": item_id})]
                    await run_tool_requests(
                        context, state, allowed_names={"delete_cart_item"}, trace_step=self.trace_step
                    )
                if not item_ids:
                    state.tool_requests = []
                state.current_state.pop("pending_cart_action", None)
                if False:
                    yield AgentOutputEvent("noop")
                return

            item_id = _resolve_cart_item_id(cart_result.data if cart_result else None, pending.get("refs") or [])
            if not item_id:
                state.guard_block_reason = "cart_target_unresolved"
                if False:
                    yield AgentOutputEvent("noop")
                return

            if action == "remove":
                state.tool_requests = [ToolRequest(name="delete_cart_item", args={"item_id": item_id})]
                state.current_state["last_cart_action"] = {"action": "remove"}
                await run_tool_requests(context, state, allowed_names={"delete_cart_item"}, trace_step=self.trace_step)
            elif action == "update_quantity":
                quantity = int(pending.get("quantity") or 1)
                state.tool_requests = [
                    ToolRequest(name="update_cart_item", args={"item_id": item_id, "quantity": quantity})
                ]
                state.current_state["last_cart_action"] = {"action": "update_quantity"}
                await run_tool_requests(context, state, allowed_names={"update_cart_item"}, trace_step=self.trace_step)
            else:
                state.guard_block_reason = "cart_action_unsupported"
            state.current_state.pop("pending_cart_action", None)
            if False:
                yield AgentOutputEvent("noop")
            return

        await run_tool_requests(
            context,
            state,
            allowed_names={"get_cart", "add_to_cart", "update_cart_item", "delete_cart_item"},
            trace_step=self.trace_step,
        )
        if False:
            yield AgentOutputEvent("noop")


def _cart_item_ids(cart: Any) -> list[str]:
    items = getattr(cart, "items", None)
    if items is None and isinstance(cart, dict):
        items = cart.get("items")
    if not isinstance(items, list) or not items:
        return []
    ids: list[str] = []
    for item in items:
        item_id = _item_id(item)
        if item_id:
            ids.append(item_id)
    return ids


def _resolve_cart_item_id(cart: Any, refs: list[dict[str, Any]]) -> str | None:
    items = getattr(cart, "items", None)
    if items is None and isinstance(cart, dict):
        items = cart.get("items")
    if not isinstance(items, list) or not items:
        return None

    for ref in refs or []:
        ref_type = str(ref.get("type") or "").strip()
        if ref_type == "item_id":
            value = str(ref.get("value") or ref.get("item_id") or "").strip()
            if value:
                return value
        if ref_type == "rank":
            rank = _rank_value(ref.get("rank"))
            if rank is not None and 1 <= rank <= len(items):
                return _item_id(items[rank - 1])
        if ref_type == "current":
            return _item_id(items[0])
    return None


def _item_id(item: Any) -> str | None:
    value = getattr(item, "id", None)
    if value is None and isinstance(item, dict):
        value = item.get("id")
    text = str(value or "").strip()
    return text or None


def _rank_value(value: Any) -> int | None:
    if isinstance(value, int):
        return value
    text = str(value or "").strip()
    if text.isdigit():
        return int(text)
    mapping = {"一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}
    return mapping.get(text)


class MemoryToolNode(BaseNode):
    trace_step = "memory_tool_node"
    status_stage = "tool"
    status_text = "正在保存偏好..."

    async def run(self, context: GraphContext, state: AgentGraphState) -> AsyncIterator[AgentOutputEvent]:
        await run_tool_requests(
            context,
            state,
            allowed_names={"save_user_memory", "delete_user_memory", "get_user_memory"},
            trace_step=self.trace_step,
        )
        if False:
            yield AgentOutputEvent("noop")
