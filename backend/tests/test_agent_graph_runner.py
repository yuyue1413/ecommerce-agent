from collections.abc import AsyncIterator
import json
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from uuid import UUID, uuid4

from langgraph.checkpoint.memory import MemorySaver
from app.agent.graph.runner import AgentGraphRunner
from app.agent.graph.state import AgentGraphState, GraphContext
from app.agent.tools.base import BaseTool, ToolContext, ToolResult
from app.agent.tools.registry import ToolRegistry
from app.modules.commerce.cart.schemas import CartResponse
from app.modules.chat.schemas import ChatAttachment, ChatStreamRequest
from app.agent.schemas.intent import IntentType, RouterDecision, RouterSlots
from app.modules.catalog.product_schemas import ProductSummary
from app.modules.search.schemas import RAGEvidence, RAGSearchItem, RAGSearchResponse


def _router(intent: IntentType) -> RouterDecision:
    return RouterDecision(
        intent=intent,
        need_rag=intent == IntentType.SHOPPING_INTENT,
        need_tools=intent in {IntentType.SHOPPING_INTENT, IntentType.COMPARE, IntentType.CART_ACTION},
        confidence=1,
        normalized_query="query",
        slots=RouterSlots(),
        source="rule",
    )


async def _empty_llm_stream(messages: list[dict[str, str]]) -> AsyncIterator[str]:
    yield "recommended"


def _unified_payload(
    *,
    intent: IntentType,
    message: str,
    previous_state: dict | None = None,
    force_clarify: bool = False,
) -> dict:
    previous_state = previous_state or {}
    base = {
        "static_type": "none",
        "confidence": 1,
        "normalized_user_need": message,
        "search_plan": {
            "query": message,
            "raw_category": None,
            "category": None,
            "subcategory": None,
            "brand": None,
            "min_price": None,
            "max_price": None,
            "preferences": [],
            "excluded_terms": [],
            "boost_terms": [],
            "query_expansion_terms": [],
            "recall_terms": [message],
            "retrieval_focus": [],
            "question_type": "recommendation",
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
            "next_route": "compose",
        },
    }
    if force_clarify:
        base.update({"intent": "shopping", "shopping_intent": "recommend"})
        base["search_plan"].update({"category": "phone", "raw_category": "phone"})
        base["execution_plan"].update(
            {
                "need_search": False,
                "search_tool": "none",
                "need_clarification": True,
                "clarification_question": "Please choose budget and priority.",
                "next_route": "clarify",
            }
        )
        return base
    if intent == IntentType.SHOPPING_INTENT:
        base.update({"intent": "shopping", "shopping_intent": "recommend"})
        base["execution_plan"].update(
            {"need_search": True, "search_tool": "search_products", "next_route": "shopping_text"}
        )
        return base
    if intent == IntentType.CART_ACTION:
        base.update({"intent": "cart", "shopping_intent": "cart_action"})
        base["execution_plan"].update({"next_route": "cart"})
        return base
    if intent == IntentType.COMPARE:
        base.update({"intent": "compare", "shopping_intent": "compare"})
        base["execution_plan"].update({"next_route": "compare"})
        return base
    if intent in {IntentType.IDENTITY, IntentType.HELP, IntentType.CHITCHAT}:
        base.update({"intent": "static_response", "shopping_intent": "none"})
        base["static_type"] = "help" if intent == IntentType.HELP else "identity"
        base["execution_plan"].update({"next_route": "static"})
        return base
    if intent == IntentType.OUT_OF_SCOPE:
        base.update({"intent": "out_of_scope", "shopping_intent": "none"})
        base["execution_plan"].update({"next_route": "out_of_scope"})
        return base
    base.update({"intent": "general_assistant", "shopping_intent": "none"})
    base["execution_plan"].update({"next_route": "general"})
    return base


def _unified_payload_from_legacy(raw: dict, messages: list[dict[str, str]]) -> dict:
    if isinstance(raw.get("execution_plan"), dict):
        return raw
    try:
        request_payload = json.loads(messages[-1]["content"])
    except (json.JSONDecodeError, KeyError, TypeError):
        request_payload = {}
    message = str(request_payload.get("message") or "")
    previous_state = request_payload.get("previous_state") or {}
    legacy = raw.get("analysis") if isinstance(raw.get("analysis"), dict) else raw
    rewrite = raw.get("search_rewrite") if isinstance(raw.get("search_rewrite"), dict) else raw
    router = raw.get("router") if isinstance(raw.get("router"), dict) else {}
    legacy_intent = str(legacy.get("intent") or router.get("intent") or raw.get("intent") or "")
    if legacy_intent in {"identity", "help"}:
        return _unified_payload(intent=IntentType.IDENTITY, message=message, previous_state=previous_state)
    payload = _unified_payload(intent=IntentType.SHOPPING_INTENT, message=message, previous_state=previous_state)
    query = str(rewrite.get("search_query") or legacy.get("query") or message)
    payload["normalized_user_need"] = query
    payload["search_plan"].update(
        {
            "query": query,
            "raw_category": legacy.get("raw_category") or rewrite.get("raw_category") or legacy.get("category"),
            "category": legacy.get("category") or rewrite.get("category"),
            "min_price": legacy.get("min_price") if legacy.get("min_price") is not None else rewrite.get("min_price"),
            "max_price": legacy.get("max_price") if legacy.get("max_price") is not None else rewrite.get("max_price"),
            "preferences": legacy.get("preferences") or rewrite.get("preferences") or [],
            "excluded_terms": legacy.get("excluded_terms") or rewrite.get("excluded_terms") or [],
            "boost_terms": rewrite.get("boost_terms") or [],
            "query_expansion_terms": legacy.get("query_expansion_terms") or rewrite.get("query_expansion_terms") or [],
            "recall_terms": legacy.get("query_expansion_terms") or rewrite.get("query_expansion_terms") or [query],
            "retrieval_focus": rewrite.get("retrieval_focus") or legacy.get("retrieval_focus") or [],
            "question_type": rewrite.get("question_type") or legacy.get("question_type") or "recommendation",
        }
    )
    return payload


class FakeSearchTool(BaseTool):
    name = "search_products"
    description = "fake search"
    input_model = SimpleNamespace

    def __init__(self, *, items: list[RAGSearchItem] | None = None):
        self.calls = 0
        self.items = items or []
        self.last_input = None

    def validate_input(self, raw_input):
        return raw_input

    async def run(self, context: ToolContext, input_model) -> ToolResult:
        self.calls += 1
        self.last_input = input_model
        response = RAGSearchResponse(query=input_model["query"], top_k=input_model["limit"], items=self.items)
        return ToolResult(data=response, summary=f"hits={len(self.items)}", retryable=not self.items)


class FakeCartTool(BaseTool):
    name = "add_to_cart"
    description = "fake cart"
    input_model = SimpleNamespace

    def __init__(self):
        self.calls = 0
        self.last_input = None

    def validate_input(self, raw_input):
        return raw_input

    async def run(self, context: ToolContext, input_model) -> ToolResult:
        self.calls += 1
        self.last_input = input_model
        return ToolResult(data=CartResponse(items=[], total_quantity=1, total_amount=99), summary="total_quantity=1")


class FakeCompareTool(BaseTool):
    name = "compare_products"
    description = "fake compare"
    input_model = SimpleNamespace

    def __init__(self):
        self.calls = 0

    def validate_input(self, raw_input):
        return raw_input

    async def run(self, context: ToolContext, input_model) -> ToolResult:
        from app.modules.chat.schemas import ChatCompareTableEvent

        self.calls += 1
        table = ChatCompareTableEvent(
            columns=["维度", "A", "B"], rows=[["价格", "99", "120"]], conclusion="A is cheaper."
        )
        return ToolResult(data={"table": table, "products": [{"id": "p1"}, {"id": "p2"}]}, summary="products=2")


class AgentGraphRunnerTest(IsolatedAsyncioTestCase):
    def _context(
        self,
        registry: ToolRegistry,
        traces: list[str],
        persisted: list[dict],
        llm_complete_json=None,
        llm_stream_chat=_empty_llm_stream,
    ) -> GraphContext:
        async def fake_trace(**kwargs):
            traces.append(kwargs["step_name"])

        async def fake_ensure_chat_session(**kwargs):
            persisted.append({"kind": "session", **kwargs})

        async def fake_insert_chat_message(**kwargs):
            persisted.append({"kind": "message", **kwargs})
            return uuid4()

        async def fake_update_chat_session_state(**kwargs):
            persisted.append({"kind": "state", **kwargs})

        async def fake_insert_message_product_refs(**kwargs):
            persisted.append({"kind": "refs", **kwargs})

        async def default_llm_complete_json(messages: list[dict[str, str]]) -> dict:
            payload = json.loads(messages[-1]["content"])
            message = payload.get("message") or ""
            return _unified_payload(
                intent=getattr(self, "_intent", IntentType.SHOPPING_INTENT),
                message=message,
                previous_state=payload.get("previous_state") or {},
                force_clarify=bool(getattr(self, "_force_clarify", False)) and ";" not in message,
            )

        async def planning_llm_complete_json(messages: list[dict[str, str]]) -> dict:
            raw = await (llm_complete_json or default_llm_complete_json)(messages)
            return _unified_payload_from_legacy(raw, messages)

        planning_llm_complete_json.__qualname__ = f"planning_llm_complete_json_{id(self)}"

        def analyze_func(message, previous_state=None):
            intent = getattr(self, "_intent", IntentType.SHOPPING_INTENT)
            if getattr(self, "_force_clarify", False):
                return {
                    "intent": "clarify",
                    "query": message,
                    "category": "phone",
                    "min_price": None,
                    "max_price": 300,
                    "excluded_terms": ["wool"],
                    "preferences": [],
                    "compare_refs": [],
                    "cart_refs": [],
                    "llm_enough_to_recommend": False,
                    "missing_slots": ["budget", "priority"],
                    "clarification": {"question": "Please choose budget and priority."},
                    "clarification_groups": [
                        {
                            "id": "budget",
                            "title": "Budget",
                            "options": [{"id": "under_2000", "label": "Under 2000", "value": "budget under 2000"}],
                        },
                        {
                            "id": "priority",
                            "title": "Priority",
                            "options": [{"id": "performance", "label": "Performance", "value": "performance first"}],
                        },
                    ],
                    "current_state": {**(previous_state or {}), "intent": "clarify", "query": message},
                }
            return {
                "intent": {
                    IntentType.SHOPPING_INTENT: "recommend",
                    IntentType.CART_ACTION: "cart_add",
                    IntentType.COMPARE: "compare",
                }.get(intent, "recommend"),
                "query": message,
                "min_price": None,
                "max_price": None,
                "excluded_terms": [],
                "preferences": [],
                "compare_refs": [{"type": "rank", "rank": 1}, {"type": "rank", "rank": 2}],
                "cart_refs": [{"type": "rank", "rank": 1}],
                "clarification": None,
                "current_state": {**(previous_state or {}), "intent": "recommend", "query": message},
            }

        return GraphContext(
            base_url="http://testserver",
            registry=registry,
            record_trace=fake_trace,
            ensure_chat_session=fake_ensure_chat_session,
            insert_chat_message=fake_insert_chat_message,
            update_chat_session_state=fake_update_chat_session_state,
            insert_message_product_refs=fake_insert_message_product_refs,
            llm_stream_chat=llm_stream_chat,
            llm_complete_json=planning_llm_complete_json,
        )

    def _state(
        self,
        *,
        intent: IntentType,
        previous_state: dict | None = None,
        user_id: UUID | None = None,
        cart_user_id: UUID | None = None,
        session_id: UUID | None = None,
        message: str = "query",
        clarification_answer: dict | None = None,
    ) -> AgentGraphState:
        self._intent = intent
        return AgentGraphState(
            request=ChatStreamRequest(
                message=message, user_id=str(user_id or uuid4()), clarification_answer=clarification_answer
            ),
            session_id=session_id or uuid4(),
            trace_id="tr_test",
            response_message_id="m_test",
            chat_user_id=user_id or uuid4(),
            cart_user_id=cart_user_id,
            previous_state=previous_state or {},
        )

    async def test_recommendation_path_calls_search_products_and_emits_cards(self):
        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="Product A", category="cat", price=99, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="good product", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)
        traces: list[str] = []
        persisted: list[dict] = []

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, traces, persisted),
                self._state(intent=IntentType.SHOPPING_INTENT),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        event_kinds = [event.kind for event in events]
        self.assertIn("cards", event_kinds)
        self.assertLess(event_kinds.index("cards"), event_kinds.index("message"))
        self.assertIn("unified_planning_node", traces)
        self.assertIn("search_request_builder", traces)
        self.assertIn("search_tool_node", traces)
        self.assertIn("exit_node", traces)
        saved_state = next(item["current_state"] for item in persisted if item["kind"] == "state")
        self.assertEqual("p1", saved_state["context_items"][0]["product_id"])
        self.assertEqual(1, saved_state["context_items"][0]["index"])

    async def test_recommendation_path_falls_back_when_llm_stream_fails(self):
        async def failing_llm_stream(messages: list[dict[str, str]]) -> AsyncIterator[str]:
            raise RuntimeError("stream failed")
            yield ""

        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="Product A", category="cat", price=99, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="good product", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], [], llm_stream_chat=failing_llm_stream),
                self._state(intent=IntentType.SHOPPING_INTENT),
            )
        ]

        event_kinds = [event.kind for event in events]
        messages = [event.data["content"] for event in events if event.kind == "message"]
        self.assertIn("cards", event_kinds)
        self.assertTrue(messages[-1])
        self.assertLess(event_kinds.index("cards"), event_kinds.index("message"))

    async def test_unified_planning_terms_reach_search_tool_without_rule_expansion(self):
        async def fake_llm_complete_json(messages: list[dict[str, str]]) -> dict:
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 1,
                "normalized_user_need": "通勤 抗皱 衬衫",
                "search_plan": {
                    "query": "通勤 抗皱 衬衫",
                    "raw_category": "服饰运动",
                    "category": "服饰运动",
                    "subcategory": "衬衫",
                    "min_price": None,
                    "max_price": 300,
                    "preferences": ["通勤", "抗皱"],
                    "excluded_terms": ["wool"],
                    "boost_terms": ["通勤", "抗皱"],
                    "query_expansion_terms": ["免烫衬衫"],
                    "recall_terms": ["通勤", "抗皱", "衬衫"],
                    "retrieval_focus": ["通勤", "抗皱", "衬衫"],
                    "question_type": "recommendation",
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "shopping_text",
                },
            }

        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="免烫通勤衬衫 A", category="服饰运动", price=99, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="通勤抗皱衬衫", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], [], llm_complete_json=fake_llm_complete_json),
                self._state(intent=IntentType.SHOPPING_INTENT, message="推荐服饰"),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertEqual("通勤 抗皱 衬衫", search_tool.last_input["query"])
        self.assertEqual("服饰运动", search_tool.last_input["category"])
        self.assertEqual("衬衫", search_tool.last_input["subcategory"])
        self.assertEqual(["免烫衬衫"], search_tool.last_input["query_expansion_terms"])
        self.assertEqual(["通勤", "抗皱"], search_tool.last_input["boost_terms"])
        self.assertEqual(["通勤", "抗皱", "衬衫"], search_tool.last_input["retrieval_focus"])
        self.assertNotIn("T恤", search_tool.last_input["query_expansion_terms"])
        self.assertIn("cards", [event.kind for event in events])

    async def test_photo_quality_phone_request_searches_without_image_guard(self):
        async def fake_llm_complete_json(messages: list[dict[str, str]]) -> dict:
            return {
                "intent": "shopping",
                "shopping_intent": "recommend",
                "static_type": "none",
                "confidence": 1,
                "normalized_user_need": "4000以内 拍照好 手机",
                "search_plan": {
                    "query": "4000以内 拍照好 手机",
                    "raw_category": "数码电子",
                    "category": "数码电子",
                    "subcategory": "手机",
                    "min_price": None,
                    "max_price": 4000,
                    "preferences": ["拍照好", "日常用"],
                    "excluded_terms": [],
                    "boost_terms": ["拍照好", "日常用"],
                    "query_expansion_terms": [],
                    "recall_terms": ["拍照好", "手机"],
                    "retrieval_focus": ["拍照好", "手机"],
                    "question_type": "recommendation",
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": False,
                    "image_intent": "none",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "shopping_text",
                },
            }

        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="拍照手机 A", category="数码电子", price=199, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="拍照好 日常用 手机", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], [], llm_complete_json=fake_llm_complete_json),
                self._state(intent=IntentType.SHOPPING_INTENT, message="预算4000以内，拍照好一点的手机，日常用"),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertEqual("预算4000以内，拍照好一点的手机，日常用", search_tool.last_input["query"])
        self.assertEqual("数码电子", search_tool.last_input["category"])
        self.assertEqual("手机", search_tool.last_input["subcategory"])
        self.assertNotIn("min_price", search_tool.last_input)
        self.assertEqual(4000, search_tool.last_input["max_price"])
        self.assertNotIn("image_refs", search_tool.last_input)
        self.assertNotIn("image_intent", search_tool.last_input)
        self.assertEqual({"拍照好", "日常用"}, set(search_tool.last_input["boost_terms"]))
        self.assertNotIn("exclude_terms", search_tool.last_input)
        self.assertIn("cards", [event.kind for event in events])

    async def test_image_shopping_path_uses_search_request_builder_and_soft_visual_attributes(self):
        async def fake_llm_complete_json(messages: list[dict[str, str]]) -> dict:
            return {
                "intent": "shopping",
                "shopping_intent": "same_product",
                "static_type": "none",
                "confidence": 1,
                "normalized_user_need": "图片同款",
                "search_plan": {
                    "query": "图片同款",
                    "raw_category": None,
                    "category": None,
                    "subcategory": None,
                    "preferences": [],
                    "excluded_terms": [],
                    "boost_terms": [],
                    "query_expansion_terms": [],
                    "recall_terms": ["图片同款"],
                    "retrieval_focus": ["image"],
                    "question_type": "recommendation",
                    "attributes": {},
                    "recommendation_limit": 3,
                },
                "execution_plan": {
                    "need_search": True,
                    "search_tool": "search_products",
                    "need_memory_load": False,
                    "memory_mode": "skip",
                    "need_image_understand": True,
                    "image_intent": "same_product",
                    "need_clarification": False,
                    "clarification_question": None,
                    "next_route": "shopping_image",
                },
            }

        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="精华 A", category="美妆护肤", price=199, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="精华", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)
        traces: list[str] = []
        persisted: list[dict] = []

        state = self._state(intent=IntentType.SHOPPING_INTENT, message="帮我找图片里的同款")
        state.request.attachments = [
            ChatAttachment(id="img1", type="image", url="https://example.test/serum.jpg"),
        ]

        _events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, traces, persisted, llm_complete_json=fake_llm_complete_json),
                state,
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertIn("image_understand", traces)
        self.assertIn("visual_category_infer", traces)
        self.assertIn("search_request_builder", traces)
        self.assertIn("guard_node", traces)
        self.assertEqual(["https://example.test/serum.jpg"], search_tool.last_input["image_refs"])
        self.assertEqual("same_product", search_tool.last_input["image_intent"])
        self.assertNotIn("pump_color", search_tool.last_input.get("attributes") or {})
        self.assertNotIn("bottom", search_tool.last_input.get("attributes") or {})

    async def test_rule_direct_search_args_and_trace_include_hybrid_metadata(self):
        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="通勤免烫衬衫 A", category="服饰运动", price=199, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="通勤 抗皱 衬衫", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)
        trace_payloads: list[dict] = []

        context = self._context(registry, [], [])

        async def record_trace(**kwargs):
            trace_payloads.append(kwargs)

        context.record_trace = record_trace

        events = [
            event
            async for event in AgentGraphRunner().stream(
                context,
                self._state(
                    intent=IntentType.SHOPPING_INTENT,
                    message="推荐300元以内适合通勤的衬衫，最好不容易皱",
                ),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertEqual("衬衫", search_tool.last_input["core_product_type"])
        self.assertEqual(300, search_tool.last_input["max_price"])
        self.assertIn("免烫衬衫", search_tool.last_input["query_expansion_terms"])
        self.assertIn("core_product_type:衬衫", search_tool.last_input["hard_constraints"])
        self.assertIn("core_product_type:衬衫", search_tool.last_input["non_relaxable_constraints"])
        planning_trace = next(item for item in trace_payloads if item["step_name"] == "unified_planning_node")
        tool_args = planning_trace["tool_args"]
        self.assertEqual("rule_direct", tool_args["route_decision"]["route"])
        self.assertIn("rule_score_breakdown", tool_args)
        self.assertIn("hybrid_router_timing", tool_args["unified_planning_timing"])
        self.assertIn("cards", [event.kind for event in events])

    async def test_cart_path_calls_add_to_cart_when_authenticated(self):
        cart_tool = FakeCartTool()
        registry = ToolRegistry()
        registry.register(cart_tool)
        previous_state = {"last_product_cards": [{"product_id": "p1", "name": "Product A"}]}

        _events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], []),
                self._state(
                    intent=IntentType.CART_ACTION,
                    previous_state=previous_state,
                    cart_user_id=uuid4(),
                    message="把第1个加入购物车",
                ),
            )
        ]

        self.assertEqual(1, cart_tool.calls)
        self.assertEqual("p1", cart_tool.last_input["product_id"])

    async def test_cart_path_resolves_second_product_from_context_items(self):
        cart_tool = FakeCartTool()
        registry = ToolRegistry()
        registry.register(cart_tool)
        previous_state = {
            "context_items": [
                {"index": 1, "rank": 1, "product_id": "p1", "name": "Product A", "price": 199},
                {"index": 2, "rank": 2, "product_id": "p2", "name": "Product B", "price": 249},
            ],
            "last_product_cards": [
                {"product_id": "p1", "name": "Product A"},
                {"product_id": "p2", "name": "Product B"},
            ],
        }

        context = self._context(registry, [], [])

        events = [
            event
            async for event in AgentGraphRunner().stream(
                context,
                self._state(
                    intent=IntentType.CART_ACTION,
                    previous_state=previous_state,
                    cart_user_id=uuid4(),
                    message="把第二个加入购物车",
                ),
            )
        ]

        self.assertEqual(1, cart_tool.calls)
        self.assertEqual("p2", cart_tool.last_input["product_id"])
        self.assertIn("cart_update", [event.kind for event in events])
        self.assertIn("cart_update", [event.kind for event in events])

    async def test_cart_path_is_blocked_by_guard_when_not_authenticated(self):
        cart_tool = FakeCartTool()
        registry = ToolRegistry()
        registry.register(cart_tool)
        previous_state = {"last_product_cards": [{"product_id": "p1", "name": "Product A"}]}

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], []),
                self._state(
                    intent=IntentType.CART_ACTION,
                    previous_state=previous_state,
                    cart_user_id=None,
                    message="把第1个加入购物车",
                ),
            )
        ]

        self.assertEqual(0, cart_tool.calls)
        self.assertNotIn("cart_update", [event.kind for event in events])
        self.assertIn("message", [event.kind for event in events])

    async def test_compare_path_calls_compare_products(self):
        compare_tool = FakeCompareTool()
        registry = ToolRegistry()
        registry.register(compare_tool)
        previous_state = {
            "last_product_cards": [
                {"product_id": "p1", "name": "Product A"},
                {"product_id": "p2", "name": "Product B"},
            ]
        }

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], []),
                self._state(intent=IntentType.COMPARE, previous_state=previous_state, message="对比第1个和第2个"),
            )
        ]

        self.assertEqual(1, compare_tool.calls)
        self.assertIn("compare_table", [event.kind for event in events])

    async def test_empty_search_calls_tool_once_then_guides_user(self):
        search_tool = FakeSearchTool(items=[])
        registry = ToolRegistry()
        registry.register(search_tool)

        events = [
            event
            async for event in AgentGraphRunner().stream(
                self._context(registry, [], []),
                self._state(intent=IntentType.SHOPPING_INTENT),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertIn("message", [event.kind for event in events])

    async def test_runner_has_no_custom_fallback_flag(self):
        checkpointer = MemorySaver()
        runner = AgentGraphRunner(checkpointer=checkpointer)

        self.assertTrue(runner.uses_langgraph)
        self.assertFalse(hasattr(runner, "_stream_with_langgraph"))

    async def test_choice_clarification_interrupts_and_resume_uses_same_thread(self):
        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="性能手机 A", category="数码电子", price=1999, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="性能 手机 日常用", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)
        traces: list[str] = []
        persisted: list[dict] = []
        runner = AgentGraphRunner()
        session_id = uuid4()
        user_id = uuid4()
        self._force_clarify = True

        first_events = [
            event
            async for event in runner.stream(
                self._context(registry, traces, persisted),
                self._state(
                    intent=IntentType.SHOPPING_INTENT,
                    session_id=session_id,
                    user_id=user_id,
                    message="我想要一个好用的手机",
                ),
            )
        ]

        self.assertIn("clarification", [event.kind for event in first_events])
        self.assertEqual(0, search_tool.calls)
        self.assertIn("human_clarify", traces)

        self._force_clarify = False
        answer = {
            "answers": [
                {"group_id": "budget", "value": "预算2000以内"},
                {"group_id": "priority", "value": "更看重性能"},
            ]
        }
        second_events = [
            event
            async for event in runner.stream(
                self._context(registry, traces, persisted),
                self._state(
                    intent=IntentType.SHOPPING_INTENT,
                    session_id=session_id,
                    user_id=user_id,
                    message="我想要一个好用的手机",
                    clarification_answer=answer,
                ),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertIn("cards", [event.kind for event in second_events])
        self.assertIn("resume_received", traces)

    async def test_resume_forces_search_even_when_analysis_still_wants_clarification(self):
        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="Phone A", category="数码电子", price=1999, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="good phone", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)
        traces: list[str] = []
        runner = AgentGraphRunner()
        session_id = uuid4()
        user_id = uuid4()
        self._force_clarify = True

        first_events = [
            event
            async for event in runner.stream(
                self._context(registry, traces, []),
                self._state(
                    intent=IntentType.SHOPPING_INTENT,
                    session_id=session_id,
                    user_id=user_id,
                    message="recommend a phone",
                ),
            )
        ]

        self.assertIn("clarification", [event.kind for event in first_events])
        self.assertEqual(0, search_tool.calls)

        answer = {
            "answers": [
                {"group_id": "budget", "value": "budget under 2000"},
                {"group_id": "priority", "custom_value": "battery and camera"},
            ]
        }
        second_events = [
            event
            async for event in runner.stream(
                self._context(registry, traces, []),
                self._state(
                    intent=IntentType.SHOPPING_INTENT,
                    session_id=session_id,
                    user_id=user_id,
                    message="recommend a phone",
                    clarification_answer=answer,
                ),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertIn("cards", [event.kind for event in second_events])
        self.assertNotIn("clarification", [event.kind for event in second_events])
        self.assertIn("clarification_locked", traces)

    async def test_clarification_answer_without_checkpoint_starts_from_full_state(self):
        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="Phone A", category="鎵嬫満", price=1999, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="good phone", score=0.9)],
        )
        search_tool = FakeSearchTool(items=[item])
        registry = ToolRegistry()
        registry.register(search_tool)

        events = [
            event
            async for event in AgentGraphRunner(checkpointer=MemorySaver()).stream(
                self._context(registry, [], []),
                self._state(
                    intent=IntentType.SHOPPING_INTENT,
                    message="鎴戞兂瑕佷竴涓ソ鐢ㄧ殑鎵嬫満",
                    clarification_answer={"answers": [{"group_id": "budget", "value": "棰勭畻2000浠ュ唴"}]},
                ),
            )
        ]

        self.assertEqual(1, search_tool.calls)
        self.assertIn("cards", [event.kind for event in events])

    async def test_checkpoint_state_is_json_dict_without_custom_type_warnings(self):
        item = RAGSearchItem(
            product=ProductSummary(id="p1", name="Phone A", category="手机", price=1999, image_url=None),
            score=0.9,
            evidence=[RAGEvidence(chunk_type="summary", content="good phone", score=0.9)],
        )
        registry = ToolRegistry()
        registry.register(FakeSearchTool(items=[item]))
        checkpointer = MemorySaver()
        runner = AgentGraphRunner(checkpointer=checkpointer)
        session_id = uuid4()
        user_id = uuid4()

        async for _ in runner.stream(
            self._context(registry, [], []),
            self._state(
                intent=IntentType.SHOPPING_INTENT,
                session_id=session_id,
                user_id=user_id,
                message="我想要一个好用的手机",
            ),
        ):
            pass

        async for _ in runner.stream(
            self._context(registry, [], []),
            self._state(
                intent=IntentType.SHOPPING_INTENT,
                session_id=session_id,
                user_id=user_id,
                message="我想要一个好用的手机",
                clarification_answer={"answers": [{"group_id": "budget", "value": "预算2000以内"}]},
            ),
        ):
            pass

        checkpoint_dump = repr(checkpointer.storage) + repr(checkpointer.blobs) + repr(checkpointer.writes)
        legacy_schema_package = ".".join(["app", "schemas"])
        self.assertNotIn(legacy_schema_package, checkpoint_dump)
        self.assertNotIn("app.agent.graph.state", checkpoint_dump)
