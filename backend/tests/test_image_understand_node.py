from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

import app.agent.graph.nodes.image_understand as image_understand_node
from app.agent.graph.nodes.image_understand import ImageUnderstandNode
from app.agent.graph.state import AgentGraphState, GraphContext
from app.agent.schemas.intent import IntentType, RouterDecision
from app.agent.services.multimodal.image_understanding import (
    ImageUnderstandingResult,
    _coerce_visual_payload,
    _extract_json_object,
)
from app.agent.tools.registry import ToolRegistry
from app.modules.chat.schemas import ChatAttachment, ChatStreamRequest


class ImageUnderstandNodeTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_understand_product_images = image_understand_node.understand_product_images

    async def asyncTearDown(self):
        image_understand_node.understand_product_images = self.original_understand_product_images

    async def test_image_understand_merges_visual_signals_into_state(self):
        traces: list[dict] = []

        async def fake_understand_product_images(*, user_message, image_refs):
            return {
                "enabled": True,
                "used": True,
                "image_refs": image_refs,
                "visual_terms": ["红色", "极简"],
                "visual_attributes": {"colors": ["红色"], "style": ["极简"]},
                "image_intent": "similar_style",
                "same_product_likelihood": 0.2,
                "style_summary": "红色极简风格",
                "source": "vision_llm",
            }

        async def record_trace(**kwargs):
            traces.append(kwargs)

        image_understand_node.understand_product_images = fake_understand_product_images
        request = ChatStreamRequest(
            message="找类似风格的包",
            attachments=[
                ChatAttachment(id="a1", type="image", url="https://example.test/bag.jpg"),
            ],
        )
        state = AgentGraphState(
            request=request,
            session_id=uuid4(),
            trace_id="trace-1",
            response_message_id="response-1",
            chat_user_id=None,
            cart_user_id=None,
            previous_state={},
            router_decision=RouterDecision(
                intent=IntentType.SHOPPING_INTENT,
                need_rag=True,
                need_tools=True,
                normalized_query="找类似风格的包",
            ),
            analysis={"image_refs": ["https://example.test/bag.jpg"]},
        )
        context = GraphContext(
            base_url="http://testserver",
            registry=ToolRegistry(),
            record_trace=record_trace,
            ensure_chat_session=_noop,
            insert_chat_message=_return_uuid,
            update_chat_session_state=_noop,
            insert_message_product_refs=_noop,
        )

        async for _ in ImageUnderstandNode().run(context, state):
            pass

        self.assertEqual(["红色", "极简"], state.analysis["visual_terms"])
        self.assertEqual({"colors": ["红色"], "style": ["极简"]}, state.analysis["visual_attributes"])
        self.assertEqual("similar_style", state.analysis["image_intent"])
        self.assertEqual("红色极简风格", state.current_state["style_summary"])
        self.assertEqual("image_understand", traces[-1]["step_name"])
        self.assertEqual("success", traces[-1]["status"])

    def test_visual_payload_list_is_wrapped_before_validation(self):
        payload = _coerce_visual_payload(["红色", "极简", "红色"])
        result = ImageUnderstandingResult.model_validate(payload)

        self.assertEqual(["红色", "极简"], result.visual_terms)
        self.assertEqual("same_product", result.image_intent)

    def test_visual_payload_intent_alias_none_is_supported(self):
        payload = _coerce_visual_payload({"visual_terms": [], "intent": "none"})
        result = ImageUnderstandingResult.model_validate(payload)

        self.assertEqual([], result.visual_terms)
        self.assertIsNone(result.image_intent)

    def test_extract_json_array_fragment_for_defensive_parsing(self):
        self.assertEqual('["红色", "极简"]', _extract_json_object('输出如下：["红色", "极简"]'))


async def _noop(**kwargs):
    return None


async def _return_uuid(**kwargs):
    return uuid4()
