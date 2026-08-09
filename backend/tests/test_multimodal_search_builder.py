from unittest import TestCase
from uuid import uuid4

from app.agent.graph.nodes.search_request_builder import build_search_request
from app.agent.graph.state import AgentGraphState
from app.agent.schemas.intent import IntentType, RouterDecision, RouterSlots
from app.agent.services.multimodal.visual_taxonomy import infer_visual_category
from app.modules.chat.schemas import ChatStreamRequest


class MultimodalSearchBuilderTest(TestCase):
    def _state(self) -> AgentGraphState:
        state = AgentGraphState(
            request=ChatStreamRequest(message="找图片里的同款", user_id=str(uuid4())),
            session_id=uuid4(),
            trace_id="tr_test",
            response_message_id="m_test",
            chat_user_id=uuid4(),
            cart_user_id=None,
            previous_state={},
        )
        state.action = "shopping"
        state.allowed_tools = ["search_products"]
        state.router_decision = RouterDecision(
            intent=IntentType.SHOPPING_INTENT,
            need_rag=True,
            need_tools=True,
            confidence=1,
            normalized_query="找图片里的同款",
            slots=RouterSlots(),
            source="test",
        )
        state.current_state["unified_planning"] = {
            "search_plan": {
                "query": "图片同款",
                "attributes": {},
                "excluded_terms": [],
                "query_expansion_terms": [],
                "recall_terms": ["图片同款"],
                "boost_terms": [],
                "retrieval_focus": ["image"],
                "question_type": "recommendation",
                "recommendation_limit": 3,
            },
            "execution_plan": {
                "need_search": True,
                "next_route": "shopping_image",
                "image_intent": "same_product",
            },
        }
        state.analysis = {
            "execution_plan": {
                "need_search": True,
                "next_route": "shopping_image",
                "image_intent": "same_product",
            },
            "image_refs": ["https://example.test/p.jpg"],
            "image_intent": "same_product",
            "visual_terms": ["银色泵头", "圆柱形瓶身", "精华液"],
            "visual_attributes": {"pump_color": "silver", "bottom": "transparent"},
        }
        inferred = infer_visual_category(state.analysis["visual_terms"], state.analysis["visual_attributes"])
        state.analysis["visual_category_infer"] = inferred
        state.search_rewrite = {
            "image_refs": ["https://example.test/p.jpg"],
            "image_intent": "same_product",
            "visual_category_infer": inferred,
            **inferred,
        }
        return state

    def test_image_request_builds_search_products_with_standard_taxonomy_and_soft_visual_attributes(self):
        result = build_search_request(self._state())

        self.assertNotIn("error", result)
        args = result["tool_args"]
        self.assertEqual("美妆护肤", args["category"])
        self.assertEqual("精华", args["subcategory"])
        self.assertEqual(["https://example.test/p.jpg"], args["image_refs"])
        self.assertEqual("same_product", args["image_intent"])
        self.assertEqual({}, args.get("attributes") or {})
        self.assertEqual("silver", args["visual_soft_attributes"]["pump_color"])
        self.assertNotIn("bottom", args.get("attributes") or {})
        self.assertIn("transparent", args["boost_terms"])
        self.assertIn("银色泵头", args["visual_terms"])
        self.assertIn("银色", args["boost_terms"])

    def test_visual_taxonomy_uses_catalog_standard_category(self):
        inferred = infer_visual_category(["护肤品包装", "精华液", "银色泵头"], {"pump_color": "silver"})

        self.assertEqual("美妆护肤", inferred["category"])
        self.assertEqual("精华", inferred["subcategory"])
        self.assertEqual("serum", inferred["core_product_type"])
        self.assertEqual(["美妆护肤", "精华"], inferred["taxonomy_path"])
        self.assertEqual("silver", inferred["visual_soft_attributes"]["pump_color"])
        self.assertNotIn("attributes", inferred)
