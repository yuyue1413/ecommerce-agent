from datetime import datetime, timezone
from unittest import TestCase

from fastapi import HTTPException

from app.modules.ops.debug_api import assert_debug_trace_access
from app.agent.services.trace_service import build_trace_timeline


class TraceTimelineFormatterTest(TestCase):
    def test_trace_timeline_is_readable_and_redacts_sensitive_tool_args(self):
        rows = [
            {
                "trace_id": "tr_demo",
                "step_name": "request_received",
                "intent": None,
                "status": "success",
                "tool_name": None,
                "tool_args": {"message": "推荐洗面奶", "api_key": "secret-key"},
                "observation_summary": None,
                "latency_ms": None,
                "error_code": None,
                "error_message": None,
                "created_at": datetime(2026, 5, 28, 10, 0, 0, tzinfo=timezone.utc),
            },
            {
                "trace_id": "tr_demo",
                "step_name": "unified_planning_node",
                "intent": "shopping",
                "status": "success",
                "tool_name": None,
                "tool_args": {"source": "llm", "confidence": 0.93, "password": "hidden"},
                "observation_summary": "source=llm confidence=0.93",
                "latency_ms": 42,
                "error_code": None,
                "error_message": None,
                "created_at": datetime(2026, 5, 28, 10, 0, 1, tzinfo=timezone.utc),
            },
            {
                "trace_id": "tr_demo",
                "step_name": "rag_search",
                "intent": "shopping_intent",
                "status": "success",
                "tool_name": "search_products",
                "tool_args": {"query": "洗面奶", "max_price": 200, "token": "abc"},
                "observation_summary": "hits=3",
                "latency_ms": 120,
                "error_code": None,
                "error_message": None,
                "created_at": datetime(2026, 5, 28, 10, 0, 2, tzinfo=timezone.utc),
            },
        ]

        timeline = build_trace_timeline(trace_id="tr_demo", rows=rows)

        self.assertEqual("tr_demo", timeline.trace_id)
        self.assertEqual("shopping", timeline.intent)
        self.assertEqual("success", timeline.status)
        self.assertEqual(162, timeline.total_latency_ms)
        self.assertIn("shopping", timeline.summary)
        self.assertEqual(
            ["request_received", "unified_planning_node", "rag_search"], [step.step_name for step in timeline.steps]
        )
        self.assertEqual("***", timeline.steps[0].tool_args_summary["api_key"])
        self.assertEqual("***", timeline.steps[1].tool_args_summary["password"])
        self.assertEqual("***", timeline.steps[2].tool_args_summary["token"])
        self.assertIn("统一规划", timeline.steps[1].title)
        self.assertIn("检索商品库", timeline.steps[2].title)

    def test_trace_timeline_parses_jsonb_tool_args_returned_as_string(self):
        rows = [
            {
                "trace_id": "tr_demo",
                "step_name": "unified_planning_node",
                "intent": "shopping",
                "status": "success",
                "tool_name": None,
                "tool_args": '{"source":"llm","confidence":0.93,"token":"secret-token"}',
                "observation_summary": "source=llm confidence=0.93",
                "latency_ms": 42,
                "error_code": None,
                "error_message": None,
                "created_at": datetime(2026, 5, 28, 10, 0, 1, tzinfo=timezone.utc),
            }
        ]

        timeline = build_trace_timeline(trace_id="tr_demo", rows=rows)

        self.assertEqual("llm", timeline.steps[0].tool_args_summary["source"])
        self.assertEqual("***", timeline.steps[0].tool_args_summary["token"])
        self.assertIn("llm", timeline.steps[0].description)


class DebugTraceAccessTest(TestCase):
    def test_debug_trace_disabled_returns_404(self):
        with self.assertRaises(HTTPException) as ctx:
            assert_debug_trace_access(enabled=False)

        self.assertEqual(404, ctx.exception.status_code)

    def test_debug_trace_enabled_is_allowed_without_token(self):
        assert_debug_trace_access(enabled=True)
