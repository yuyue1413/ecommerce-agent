from app.agent.graph.state import AgentGraphState


def route_after_guard_state(state: AgentGraphState) -> str:
    if state.guard_block_reason or not state.tool_requests:
        return "compose"
    first_tool = state.tool_requests[0].name
    if first_tool == "search_products":
        return "search_tool"
    if first_tool == "compare_products":
        return "compare_tool"
    if first_tool in {"get_cart", "add_to_cart", "update_cart_item", "delete_cart_item"}:
        return "cart_tool"
    if first_tool in {"save_user_memory", "delete_user_memory", "get_user_memory"}:
        return "memory_tool"
    return "compose"
