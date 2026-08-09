from app.agent.tools.base import BaseTool, ToolContext, ToolResult


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, BaseTool] = {}

    def register(self, tool: BaseTool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"Tool already registered: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> BaseTool:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        return self._tools[name]

    def names(self) -> list[str]:
        return sorted(self._tools)

    def has(self, name: str) -> bool:
        return name in self._tools

    async def invoke(self, name: str, context: ToolContext, raw_input: dict) -> ToolResult:
        return await self.get(name).invoke(context, raw_input)


def build_default_tool_registry() -> ToolRegistry:
    from app.agent.tools.catalog import (
        AddToCartTool,
        CompareProductsTool,
        DeleteCartItemTool,
        GetCartTool,
        GetProductDetailTool,
        SearchProductsTool,
        UpdateCartItemTool,
    )

    registry = ToolRegistry()
    registry.register(SearchProductsTool())
    registry.register(GetProductDetailTool())
    registry.register(CompareProductsTool())
    registry.register(GetCartTool())
    registry.register(AddToCartTool())
    registry.register(UpdateCartItemTool())
    registry.register(DeleteCartItemTool())
    return registry
