from typing import Any

from pydantic import BaseModel, Field

from app.agent.tools.base import BaseTool, ToolContext, ToolResult


class EmptyMemoryInput(BaseModel):
    pass


class SaveUserMemoryInput(BaseModel):
    key: str = Field(min_length=1)
    value: dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    source: str | None = "user"


class DeleteUserMemoryInput(BaseModel):
    key: str = Field(min_length=1)


class SearchSessionStateInput(BaseModel):
    keys: list[str] = Field(default_factory=list)


class GetUserMemoryTool(BaseTool[EmptyMemoryInput]):
    name = "get_user_memory"
    description = "Load long-term user preferences and memories."
    input_model = EmptyMemoryInput

    def __init__(self, *, list_preferences_func=None, list_memories_func=None) -> None:
        custom_preferences_func = list_preferences_func is not None
        if list_preferences_func is None:
            from app.modules.memory.service import list_user_preferences as list_preferences_func
        if list_memories_func is None:
            if custom_preferences_func:

                async def list_memories_func(*, user_id, limit=5):
                    return []
            else:
                from app.modules.memory.service import list_recent_agent_memories as list_memories_func
        self._list_preferences = list_preferences_func
        self._list_memories = list_memories_func

    async def run(self, context: ToolContext, input_model: EmptyMemoryInput) -> ToolResult:
        user_id = context.authenticated_user_id
        if not user_id:
            return ToolResult(data={"preferences": [], "memories": [], "scope": "guest"}, summary="guest_memory")
        preferences = await self._list_preferences(user_id=user_id)
        memories = await self._list_memories(user_id=user_id, limit=5)
        return ToolResult(
            data={"preferences": preferences, "memories": memories, "scope": "user"},
            summary=f"preferences={len(preferences)} memories={len(memories)}",
        )


class SaveUserMemoryTool(BaseTool[SaveUserMemoryInput]):
    name = "save_user_memory"
    description = "Save a long-term user preference."
    input_model = SaveUserMemoryInput

    def __init__(self, *, upsert_preference_func=None) -> None:
        if upsert_preference_func is None:
            from app.modules.memory.service import upsert_user_preference as upsert_preference_func
        self._upsert_preference = upsert_preference_func

    async def run(self, context: ToolContext, input_model: SaveUserMemoryInput) -> ToolResult:
        user_id = context.authenticated_user_id
        if not user_id:
            return ToolResult(data={"saved": False, "reason": "guest"}, summary="guest_skip")
        row = await self._upsert_preference(
            user_id=user_id,
            key=input_model.key,
            value=input_model.value,
            confidence=input_model.confidence,
            source=input_model.source,
        )
        return ToolResult(data=row, summary=f"saved={input_model.key}")


class DeleteUserMemoryTool(BaseTool[DeleteUserMemoryInput]):
    name = "delete_user_memory"
    description = "Delete a long-term user preference."
    input_model = DeleteUserMemoryInput

    def __init__(self, *, delete_preference_func=None) -> None:
        if delete_preference_func is None:
            from app.modules.memory.service import delete_user_preference as delete_preference_func
        self._delete_preference = delete_preference_func

    async def run(self, context: ToolContext, input_model: DeleteUserMemoryInput) -> ToolResult:
        user_id = context.authenticated_user_id
        if not user_id:
            return ToolResult(data={"deleted": False, "reason": "guest"}, summary="guest_skip")
        deleted = await self._delete_preference(user_id=user_id, key=input_model.key)
        return ToolResult(data={"deleted": deleted, "key": input_model.key}, summary=f"deleted={deleted}")


class SearchSessionStateTool(BaseTool[SearchSessionStateInput]):
    name = "search_session_state"
    description = "Read current session-scoped state."
    input_model = SearchSessionStateInput

    async def run(self, context: ToolContext, input_model: SearchSessionStateInput) -> ToolResult:
        if not input_model.keys:
            return ToolResult(data=dict(context.current_state), summary=f"keys={len(context.current_state)}")
        data = {key: context.current_state.get(key) for key in input_model.keys if key in context.current_state}
        return ToolResult(data=data, summary=f"keys={len(data)}")
