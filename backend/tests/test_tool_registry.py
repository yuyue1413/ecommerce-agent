from unittest import IsolatedAsyncioTestCase, TestCase

from pydantic import BaseModel

from app.agent.errors import ToolValidationError
from app.agent.tools.base import BaseTool, ToolContext, ToolResult
from app.agent.tools.registry import ToolRegistry


class EchoInput(BaseModel):
    text: str


class EchoTool(BaseTool[EchoInput]):
    name = "echo"
    description = "Echo input text."
    input_model = EchoInput

    async def run(self, context: ToolContext, input_model: EchoInput) -> ToolResult:
        return ToolResult(data={"text": input_model.text}, summary=input_model.text)


class ToolRegistryTest(IsolatedAsyncioTestCase):
    async def test_registered_tool_validates_input_and_returns_tool_result(self):
        registry = ToolRegistry()
        registry.register(EchoTool())

        result = await registry.invoke("echo", ToolContext(base_url="http://testserver"), {"text": "hello"})

        self.assertEqual({"text": "hello"}, result.data)
        self.assertEqual("hello", result.summary)


class ToolRegistryValidationTest(TestCase):
    def test_duplicate_tool_names_are_rejected(self):
        registry = ToolRegistry()
        registry.register(EchoTool())

        with self.assertRaises(ValueError):
            registry.register(EchoTool())

    def test_unknown_tool_names_are_rejected(self):
        registry = ToolRegistry()

        with self.assertRaises(KeyError):
            registry.get("missing")

    def test_invalid_tool_input_raises_controlled_error(self):
        tool = EchoTool()

        with self.assertRaises(ToolValidationError):
            tool.validate_input({"wrong": "shape"})
