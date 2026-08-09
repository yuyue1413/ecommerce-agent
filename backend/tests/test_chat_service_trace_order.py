from collections.abc import AsyncIterator
from unittest import IsolatedAsyncioTestCase
from uuid import UUID, uuid4

from app.agent.graph.state import AgentOutputEvent
from app.modules.chat.schemas import ChatStreamRequest
from app.agent.services import chat_stream_service as chat_service


class _DoneRunner:
    async def stream(self, context, state) -> AsyncIterator[AgentOutputEvent]:
        yield AgentOutputEvent("done", {})


class ChatServiceTraceOrderTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.originals = {
            "fetch_chat_session_state": chat_service.fetch_chat_session_state,
            "ensure_chat_session": chat_service.ensure_chat_session,
            "record_agent_trace_step": chat_service.record_agent_trace_step,
            "_get_agent_graph_runner": chat_service._get_agent_graph_runner,
            "get_settings": chat_service.get_settings,
        }

    async def asyncTearDown(self):
        for name, original in self.originals.items():
            setattr(chat_service, name, original)

    async def test_trace_with_session_id_is_written_after_session_exists(self):
        order: list[str] = []

        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            return {}

        async def fake_ensure_chat_session(*, session_id: UUID, user_id: UUID, current_state: dict) -> None:
            order.append("ensure")

        async def fake_record_agent_trace_step(**kwargs) -> None:
            if kwargs.get("session_id") is not None and "ensure" not in order:
                raise AssertionError("trace with session_id was written before chat session existed")
            order.append(f"trace:{kwargs['step_name']}")

        async def fake_get_agent_graph_runner():
            return _DoneRunner()

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state
        chat_service.ensure_chat_session = fake_ensure_chat_session
        chat_service.record_agent_trace_step = fake_record_agent_trace_step
        chat_service._get_agent_graph_runner = fake_get_agent_graph_runner
        chat_service.get_settings = lambda: type("Settings", (), {"enable_debug_trace_api": True})()

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="你是谁", user_id=str(uuid4())),
                base_url="http://testserver",
            )
        ]

        self.assertTrue(chunks)
        self.assertIn("ensure", order)
        self.assertIn("trace:request_received", order)

    async def test_trace_disabled_does_not_emit_or_write_trace(self):
        trace_steps: list[str] = []

        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            return {}

        async def fake_ensure_chat_session(*, session_id: UUID, user_id: UUID, current_state: dict) -> None:
            return None

        async def fake_record_agent_trace_step(**kwargs) -> None:
            trace_steps.append(kwargs["step_name"])

        async def fake_get_agent_graph_runner():
            return _DoneRunner()

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state
        chat_service.ensure_chat_session = fake_ensure_chat_session
        chat_service.record_agent_trace_step = fake_record_agent_trace_step
        chat_service._get_agent_graph_runner = fake_get_agent_graph_runner
        chat_service.get_settings = lambda: type("Settings", (), {"enable_debug_trace_api": False})()

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="你好", user_id=str(uuid4())),
                base_url="http://testserver",
            )
        ]

        self.assertTrue(chunks)
        self.assertFalse(any("event: trace_ref" in chunk for chunk in chunks))
        self.assertEqual([], trace_steps)

