from unittest import IsolatedAsyncioTestCase

from app.agent.tools.base import ToolContext
from app.agent.tools.context import GetTimeTool, GetLocationTool, GetWeatherTool
from app.agent.tools.memory import GetUserMemoryTool, SaveUserMemoryTool, SearchSessionStateTool


class V11AgentToolsTest(IsolatedAsyncioTestCase):
    async def test_get_location_uses_client_context(self):
        tool = GetLocationTool()

        result = await tool.invoke(
            ToolContext(base_url="http://testserver", client_context={"location_city": "北京"}),
            {},
        )

        self.assertEqual("北京", result.data["city"])
        self.assertEqual("client", result.data["source"])

    async def test_get_weather_degrades_without_blocking(self):
        async def failing_provider(**kwargs):
            raise RuntimeError("weather down")

        tool = GetWeatherTool(fetch_weather_func=failing_provider)

        result = await tool.invoke(
            ToolContext(base_url="http://testserver", client_context={"location_city": "北京"}),
            {"city": "北京"},
        )

        self.assertTrue(result.data["unavailable"])
        self.assertFalse(result.retryable)

    async def test_memory_tools_use_authenticated_user_id(self):
        captured = {}

        async def fake_list_preferences(*, user_id):
            captured["list_user_id"] = user_id
            return [{"key": "exclude_term:酒精", "value": {"type": "exclude_term", "term": "酒精"}}]

        async def fake_upsert_preference(**kwargs):
            captured.update(kwargs)
            return {"key": kwargs["key"], "value": kwargs["value"]}

        get_tool = GetUserMemoryTool(list_preferences_func=fake_list_preferences)
        save_tool = SaveUserMemoryTool(upsert_preference_func=fake_upsert_preference)

        get_result = await get_tool.invoke(ToolContext(base_url="", authenticated_user_id="u1"), {})
        save_result = await save_tool.invoke(
            ToolContext(base_url="", authenticated_user_id="u1"),
            {"key": "exclude_term:酒精", "value": {"type": "exclude_term", "term": "酒精"}},
        )

        self.assertEqual("u1", captured["list_user_id"])
        self.assertEqual("u1", captured["user_id"])
        self.assertEqual(1, len(get_result.data["preferences"]))
        self.assertEqual("exclude_term:酒精", save_result.data["key"])

    async def test_search_session_state_reads_thread_state_only(self):
        tool = SearchSessionStateTool()

        result = await tool.invoke(
            ToolContext(base_url="", session_id="s1", current_state={"last_product_cards": [{"product_id": "p1"}]}),
            {"keys": ["last_product_cards"]},
        )

        self.assertEqual({"last_product_cards": [{"product_id": "p1"}]}, result.data)

