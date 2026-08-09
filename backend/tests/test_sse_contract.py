import json
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase
from uuid import UUID, uuid4

from app.modules.chat.schemas import ChatStreamRequest
from app.agent.services import chat_stream_service as chat_service
from app.modules.chat.sse_event_builder import sse_event


BENCHMARK_PATH = Path(__file__).parent / "benchmarks" / "sse_cases.jsonl"


def _decode_sse(chunk: str) -> tuple[str, dict]:
    event_name = ""
    data = ""
    for line in chunk.strip().splitlines():
        if line.startswith("event:"):
            event_name = line.removeprefix("event:").strip()
        elif line.startswith("data:"):
            data = line.removeprefix("data:").strip()
    return event_name, json.loads(data)


class SseEventBuilderContractTest(TestCase):
    def test_all_benchmark_events_are_v2_envelopes(self):
        cases = [json.loads(line) for line in BENCHMARK_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]

        for case in cases:
            event_name, body = _decode_sse(sse_event(case["event"], case["payload"]))

            self.assertEqual(case["event"], event_name)
            self.assertEqual(case["event"], body["type"])
            self.assertEqual(case["payload"], body["data"])

    def test_chat_stream_request_accepts_image_attachments(self):
        request = ChatStreamRequest(
            message="find similar coat",
            attachments=[
                {
                    "id": "img-1",
                    "type": "image",
                    "url": "https://example.test/coat.jpg",
                    "mime_type": "image/jpeg",
                    "source": "upload",
                }
            ],
        )

        self.assertEqual("img-1", request.attachments[0].id)
        self.assertEqual("image", request.attachments[0].type)


class ChatServiceSseContractTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.originals = {
            "fetch_chat_session_state": chat_service.fetch_chat_session_state,
            "ensure_chat_session": chat_service.ensure_chat_session,
            "insert_chat_message": chat_service.insert_chat_message,
            "update_chat_session_state": chat_service.update_chat_session_state,
            "search_products": chat_service.search_products,
            "record_agent_trace_step": chat_service.record_agent_trace_step,
            "get_llm_client": chat_service.get_llm_client,
            "get_settings": chat_service.get_settings,
        }
        self.trace_steps: list[str] = []
        self.search_called = False
        self.fetch_session_calls = 0
        self.ensure_session_calls = 0

        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            self.fetch_session_calls += 1
            return {}

        async def fake_ensure_chat_session(*, session_id: UUID, user_id: UUID, current_state: dict) -> None:
            self.ensure_session_calls += 1
            return None

        async def fake_insert_chat_message(**kwargs) -> UUID:
            return uuid4()

        async def fake_update_chat_session_state(*, session_id: UUID, current_state: dict) -> None:
            return None

        async def fail_search_products(**kwargs):
            self.search_called = True
            raise AssertionError("identity path must not call RAG search")

        async def fake_trace(**kwargs):
            self.trace_steps.append(kwargs["step_name"])

        class FakeLlmClient:
            async def complete_json(self, messages):
                return {
                    "intent": "static_response",
                    "shopping_intent": "none",
                    "static_type": "identity",
                    "confidence": 0.98,
                    "normalized_user_need": "你是谁",
                    "search_plan": {
                        "query": "",
                        "preferences": [],
                        "excluded_terms": [],
                        "boost_terms": [],
                        "query_expansion_terms": [],
                        "recall_terms": [],
                        "attributes": {},
                        "hard_constraints": [],
                        "soft_constraints": [],
                        "recommendation_limit": 3,
                    },
                    "execution_plan": {
                        "need_search": False,
                        "search_tool": "none",
                        "need_memory_load": False,
                        "memory_mode": "skip",
                        "need_image_understand": False,
                        "image_intent": "none",
                        "need_clarification": False,
                        "clarification_question": None,
                        "next_route": "static",
                    },
                }

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state
        chat_service.ensure_chat_session = fake_ensure_chat_session
        chat_service.insert_chat_message = fake_insert_chat_message
        chat_service.update_chat_session_state = fake_update_chat_session_state
        chat_service.search_products = fail_search_products
        chat_service.record_agent_trace_step = fake_trace
        chat_service.get_llm_client = lambda: FakeLlmClient()
        chat_service.get_settings = lambda: type("Settings", (), {"enable_debug_trace_api": True})()

    async def asyncTearDown(self):
        for name, original in self.originals.items():
            setattr(chat_service, name, original)

    async def test_identity_stream_uses_sse_v2_and_does_not_call_rag(self):
        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="你是谁", user_id=str(uuid4())),
                base_url="http://testserver",
            )
        ]
        events = [_decode_sse(chunk) for chunk in chunks]
        event_names = [name for name, _ in events]

        self.assertEqual("start", event_names[0])
        self.assertEqual("trace_ref", event_names[1])
        self.assertIn("start", event_names)
        self.assertIn("status", event_names)
        self.assertIn("trace_ref", event_names)
        self.assertIn("message", event_names)
        self.assertEqual("done", event_names[-1])
        for event_name, body in events:
            self.assertEqual(event_name, body["type"])
            self.assertIn("data", body)
        self.assertFalse(self.search_called)
        self.assertIn("request_received", self.trace_steps)
        self.assertIn("unified_planning_node", self.trace_steps)
        self.assertIn("final_response", self.trace_steps)

    async def test_guest_stream_starts_before_cloud_session_and_skips_cloud_history(self):
        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="你是谁", user_id="android-local-user"),
                base_url="http://testserver",
            )
        ]
        events = [_decode_sse(chunk) for chunk in chunks]
        event_names = [name for name, _ in events]

        self.assertEqual("start", event_names[0])
        self.assertEqual("trace_ref", event_names[1])
        self.assertEqual(0, self.fetch_session_calls)
        self.assertEqual(0, self.ensure_session_calls)
        self.assertFalse(self.search_called)
