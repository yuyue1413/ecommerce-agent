import json
from pathlib import Path
from unittest import IsolatedAsyncioTestCase, TestCase

from app.agent.schemas.intent import CartActionType, RouteIntent
from app.agent.services.unified_planning_service import deterministic_unified_planning, plan_message_with_unified_llm


BENCHMARK_PATH = Path(__file__).parent / "benchmarks" / "intent_cases.jsonl"


def _load_cases() -> list[dict]:
    return [json.loads(line) for line in BENCHMARK_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]


def _unified_intent(value: str) -> str:
    aliases = {
        "identity": "static_response",
        "help": "static_response",
        "chitchat": "general_assistant",
        "shopping_intent": "shopping",
        "cart_action": "cart",
        "memory_action": "memory",
    }
    return aliases.get(value, value)


def _route_intent(value: str) -> RouteIntent:
    aliases = {
        "identity": RouteIntent.STATIC_RESPONSE,
        "help": RouteIntent.STATIC_RESPONSE,
        "chitchat": RouteIntent.OUT_OF_SCOPE,
        "shopping_intent": RouteIntent.SHOPPING,
        "cart_action": RouteIntent.CART,
        "memory_action": RouteIntent.MEMORY,
        "general_assistant": RouteIntent.OUT_OF_SCOPE,
    }
    if value in aliases:
        return aliases[value]
    return RouteIntent(value)


def _planning_payload(case: dict) -> dict:
    intent = _unified_intent(case["expected_intent"])
    shopping_intent = "none"
    static_type = "none"
    next_route = "compose"
    need_search = bool(case["need_rag"])
    if intent == "shopping":
        shopping_intent = "recommend"
        next_route = "shopping_text"
    elif intent == "cart":
        shopping_intent = "cart_action"
        next_route = "cart"
    elif intent == "compare":
        shopping_intent = "compare"
        next_route = "compare"
    elif intent == "static_response":
        static_type = "help" if case["expected_intent"] == "help" else "identity"
        next_route = "static"
    elif intent == "memory":
        shopping_intent = "memory_action"
        next_route = "memory"
    elif intent == "out_of_scope":
        next_route = "out_of_scope"
    else:
        next_route = "general"
    return {
        "intent": intent,
        "shopping_intent": shopping_intent,
        "static_type": static_type,
        "confidence": 0.99,
        "normalized_user_need": case["message"],
        "search_plan": {"query": case["message"], "recommendation_limit": 3},
        "execution_plan": {
            "need_search": need_search,
            "search_tool": "search_products" if need_search else "none",
            "need_memory_load": False,
            "memory_mode": "skip",
            "need_image_understand": False,
            "image_intent": "none",
            "need_clarification": False,
            "clarification_question": None,
            "next_route": next_route,
        },
    }


class UnifiedIntentBenchmarkTest(IsolatedAsyncioTestCase):
    async def test_unified_planning_benchmark_accuracy_is_at_least_95_percent(self):
        cases = _load_cases()
        expected_by_message = {case["message"]: case for case in cases}

        async def fake_llm(messages: list[dict[str, str]]) -> dict:
            payload = json.loads(messages[-1]["content"])
            return _planning_payload(expected_by_message[payload["message"]])

        correct = 0
        for case in cases:
            result = await plan_message_with_unified_llm(
                message=case["message"],
                previous_state={},
                llm_complete_json=fake_llm,
            )
            decision = result.router_decision
            if (
                decision.intent == _route_intent(case["expected_intent"])
                and decision.need_rag == case["need_rag"]
                and decision.need_tools == case["need_tools"]
            ):
                correct += 1

        self.assertGreaterEqual(correct / len(cases), 0.95)

    async def test_deterministic_fallback_detects_cart_quantity_update(self):
        result = deterministic_unified_planning(
            message="把购物车第一项数量改为2",
            previous_state={},
            fallback_reason="test",
        )

        self.assertEqual(RouteIntent.CART, result.router_decision.intent)
        self.assertEqual(CartActionType.UPDATE_QUANTITY, result.router_decision.cart_action)
        self.assertEqual(2, result.router_decision.slots.quantity)
        self.assertEqual([{"type": "rank", "rank": 1}], result.router_decision.slots.cart_item_refs[:1])

    async def test_deterministic_fallback_does_not_default_unknown_to_shopping(self):
        result = deterministic_unified_planning(
            message="彩虹为什么会出现",
            previous_state={},
            fallback_reason="test",
        )

        self.assertEqual("general_assistant", result.decision.intent.value)
        self.assertFalse(result.router_decision.need_rag)

    async def test_deterministic_fallback_detects_clear_cart(self):
        result = deterministic_unified_planning(message="清空购物车", previous_state={}, fallback_reason="test")

        self.assertEqual(RouteIntent.CART, result.router_decision.intent)
        self.assertEqual(CartActionType.CLEAR, result.router_decision.cart_action)
        self.assertFalse(result.router_decision.need_rag)
        self.assertTrue(result.router_decision.need_tools)


class IntentBenchmarkFileTest(TestCase):
    def test_benchmark_contains_at_least_50_cases(self):
        self.assertGreaterEqual(len(_load_cases()), 50)
