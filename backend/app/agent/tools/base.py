from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, ClassVar, Generic, TypeVar

from pydantic import BaseModel, ValidationError

from app.agent.errors import ToolExecutionError, ToolValidationError


InputModelT = TypeVar("InputModelT", bound=BaseModel)


@dataclass(slots=True)
class ToolContext:
    base_url: str
    user_id: str | None = None
    authenticated_user_id: str | None = None
    session_id: str | None = None
    current_state: dict[str, Any] = field(default_factory=dict)
    client_context: dict[str, Any] = field(default_factory=dict)


class ToolResult(BaseModel):
    data: Any = None
    summary: str = ""
    retryable: bool = False


class BaseTool(ABC, Generic[InputModelT]):
    name: ClassVar[str]
    description: ClassVar[str] = ""
    input_model: ClassVar[type[InputModelT]]

    def validate_input(self, raw_input: dict[str, Any]) -> InputModelT:
        try:
            return self.input_model.model_validate(raw_input)
        except ValidationError as exc:
            raise ToolValidationError(str(exc)) from exc

    async def invoke(self, context: ToolContext, raw_input: dict[str, Any]) -> ToolResult:
        input_model = self.validate_input(raw_input)
        try:
            return await self.run(context, input_model)
        except ToolValidationError:
            raise
        except Exception as exc:
            raise ToolExecutionError(str(exc)) from exc

    @abstractmethod
    async def run(self, context: ToolContext, input_model: InputModelT) -> ToolResult:
        raise NotImplementedError
