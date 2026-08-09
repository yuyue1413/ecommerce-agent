import json
from unittest import IsolatedAsyncioTestCase
from uuid import UUID, uuid4

from app.modules.chat.schemas import ChatStreamRequest
from app.agent.services import chat_service


def _decode_sse_events(chunks: list[str]) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for chunk in chunks:
        event_name = ""
        data = ""
        for line in chunk.strip().splitlines():
            if line.startswith("event:"):
                event_name = line.removeprefix("event:").strip()
            elif line.startswith("data:"):
                data = line.removeprefix("data:").strip()
        if event_name and data:
            body = json.loads(data)
            events.append((event_name, body["data"]))
    return events


def _non_status_names(events: list[tuple[str, dict]]) -> list[str]:
    return [name for name, _ in events if name != "status"]


def _first_event_data(events: list[tuple[str, dict]], event_name: str) -> dict:
    for name, data in events:
        if name == event_name:
            return data
    raise AssertionError(f"Missing event: {event_name}")


class ChatServiceStreamTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.originals = {
            "fetch_chat_session_state": chat_service.fetch_chat_session_state,
            "ensure_chat_session": chat_service.ensure_chat_session,
            "insert_chat_message": chat_service.insert_chat_message,
            "update_chat_session_state": chat_service.update_chat_session_state,
            "insert_message_product_refs": chat_service.insert_message_product_refs,
            "search_products": chat_service.search_products,
            "fetch_products_by_ids_or_names": chat_service.fetch_products_by_ids_or_names,
            "add_cart_item": getattr(chat_service, "add_cart_item", None),
            "list_cart_items": getattr(chat_service, "list_cart_items", None),
            "update_cart_item": getattr(chat_service, "update_cart_item", None),
            "delete_cart_item": getattr(chat_service, "delete_cart_item", None),
            "record_agent_trace_step": chat_service.record_agent_trace_step,
            "ensure_dev_user": getattr(chat_service, "ensure_dev_user", None),
            "get_llm_client": chat_service.get_llm_client,
            "get_settings": chat_service.get_settings,
        }
        self.ensure_states: list[dict] = []
        self.updated_states: list[dict] = []
        self.added_cart_product_ids: list[str] = []
        self.updated_cart_items: list[tuple[str, int]] = []
        self.deleted_cart_item_ids: list[str] = []

        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            return {}

        async def fake_ensure_chat_session(*, session_id: UUID, user_id: UUID, current_state: dict) -> None:
            self.ensure_states.append(current_state)

        async def fake_insert_chat_message(**kwargs) -> UUID:
            return uuid4()

        async def fake_update_chat_session_state(*, session_id: UUID, current_state: dict) -> None:
            self.updated_states.append(current_state)

        async def fake_insert_message_product_refs(**kwargs) -> None:
            return None

        async def fail_search_products(**kwargs):
            raise AssertionError("clarification and compare paths must not call RAG search")

        async def fake_fetch_products_by_ids_or_names(values: list[str]) -> list[dict]:
            return [
                {
                    "id": "p1",
                    "name": "商品A",
                    "price": 199,
                    "brand": "品牌A",
                    "category": "手机",
                    "description": "拍照强",
                },
                {"id": "p2", "name": "商品B", "price": 249, "brand": None, "category": "手机", "description": "续航强"},
            ]

        async def fake_add_cart_item(*, base_url: str, user_id: str, request):
            from app.modules.commerce.cart.schemas import CartResponse

            self.added_cart_product_ids.append(request.product_id)
            return CartResponse(items=[], total_quantity=1, total_amount=199)

        async def fake_list_cart_items(*, base_url: str, user_id: str):
            from app.modules.commerce.cart.schemas import CartItem, CartResponse

            return CartResponse(
                items=[
                    CartItem(
                        id="cart-item-1",
                        product_id="p1",
                        name="商品A",
                        price=199,
                        quantity=1,
                    ),
                    CartItem(
                        id="cart-item-2",
                        product_id="p2",
                        name="商品B",
                        price=249,
                        quantity=1,
                    ),
                ],
                total_quantity=2,
                total_amount=448,
            )

        async def fake_update_cart_item(*, base_url: str, user_id: str, item_id: str, quantity: int):
            from app.modules.commerce.cart.schemas import CartItem, CartResponse

            self.updated_cart_items.append((item_id, quantity))
            return CartResponse(
                items=[
                    CartItem(
                        id=item_id,
                        product_id="p1",
                        name="商品A",
                        price=199,
                        quantity=quantity,
                    )
                ],
                total_quantity=quantity,
                total_amount=199 * quantity,
            )

        async def fake_delete_cart_item(*, base_url: str, user_id: str, item_id: str):
            from app.modules.commerce.cart.schemas import CartResponse

            self.deleted_cart_item_ids.append(item_id)
            return CartResponse(items=[], total_quantity=0, total_amount=0)

        async def fake_record_agent_trace_step(**kwargs) -> None:
            return None

        async def fake_ensure_dev_user():
            from app.modules.users.schemas import UserPublic

            return UserPublic(id=str(uuid4()), account="android-dev", nickname="Android Dev")

        class FakeLlmClient:
            async def complete_json(self, messages):
                payload = json.loads(messages[-1]["content"])
                user_message = payload.get("message", "")
                base = {
                    "static_type": "none",
                    "confidence": 0.9,
                    "normalized_user_need": user_message,
                    "search_plan": {
                        "query": user_message,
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
                        "recall_terms": [user_message],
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
                if any(word in user_message for word in ["对比", "瀵规瘮"]):
                    return {
                        **base,
                        "intent": "compare",
                        "shopping_intent": "compare",
                        "execution_plan": {**base["execution_plan"], "next_route": "compare"},
                    }
                if any(word in user_message for word in ["加入", "购物车", "加购", "璐墿", "鍔犲叆"]):
                    return {
                        **base,
                        "intent": "cart",
                        "shopping_intent": "cart_action",
                        "execution_plan": {**base["execution_plan"], "next_route": "cart"},
                    }
                return {
                    **base,
                    "intent": "shopping",
                    "shopping_intent": "recommend",
                    "normalized_user_need": "推荐手机",
                    "search_plan": {
                        **base["search_plan"],
                        "query": "手机",
                        "raw_category": "手机",
                        "category": "手机",
                        "recall_terms": ["手机"],
                    },
                    "execution_plan": {
                        **base["execution_plan"],
                        "need_clarification": True,
                        "clarification_question": "预算 and priority.",
                        "next_route": "clarify",
                    },
                }

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state
        chat_service.ensure_chat_session = fake_ensure_chat_session
        chat_service.insert_chat_message = fake_insert_chat_message
        chat_service.update_chat_session_state = fake_update_chat_session_state
        chat_service.insert_message_product_refs = fake_insert_message_product_refs
        chat_service.search_products = fail_search_products
        chat_service.fetch_products_by_ids_or_names = fake_fetch_products_by_ids_or_names
        chat_service.add_cart_item = fake_add_cart_item
        chat_service.list_cart_items = fake_list_cart_items
        chat_service.update_cart_item = fake_update_cart_item
        chat_service.delete_cart_item = fake_delete_cart_item
        chat_service.record_agent_trace_step = fake_record_agent_trace_step
        chat_service.ensure_dev_user = fake_ensure_dev_user
        chat_service.get_llm_client = lambda: FakeLlmClient()
        chat_service.get_settings = lambda: type("Settings", (), {"enable_debug_trace_api": True})()

    async def asyncTearDown(self):
        for name, original in self.originals.items():
            if original is None:
                delattr(chat_service, name)
            else:
                setattr(chat_service, name, original)

    async def test_ambiguous_recommendation_streams_clarification_without_product_cards(self):
        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="推荐手机", user_id=str(uuid4())),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)

        self.assertEqual(["start", "trace_ref", "message", "clarification", "done"], _non_status_names(events))
        self.assertIn("预算", _first_event_data(events, "clarification")["question"])
        self.assertEqual({}, self.ensure_states[0])
        self.assertTrue(self.ensure_states[-1])
        self.assertEqual([], self.updated_states)

    async def test_compare_streams_structured_compare_table(self):
        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            return {
                "last_product_cards": [
                    {"product_id": "p1", "name": "商品A"},
                    {"product_id": "p2", "name": "商品B"},
                ]
            }

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="对比第1个和第2个", user_id=str(uuid4())),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)
        compare_table = _first_event_data(events, "compare_table")

        self.assertEqual(["start", "trace_ref", "message", "compare_table", "done"], _non_status_names(events))
        self.assertEqual(["维度", "商品A", "商品B"], compare_table["columns"])
        self.assertIn(["品牌", "品牌A", "未提供"], compare_table["rows"])
        self.assertIn("商品A", compare_table["conclusion"])

    async def test_cart_add_streams_cart_update_for_logged_in_user(self):
        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            return {
                "last_product_cards": [
                    {"product_id": "p1", "name": "商品A"},
                    {"product_id": "p2", "name": "商品B"},
                ]
            }

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state
        user_id = str(uuid4())

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="把第一款加入购物车", user_id=user_id),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)
        cart_update = _first_event_data(events, "cart_update")

        self.assertEqual(["start", "trace_ref", "message", "cart_update", "done"], _non_status_names(events))
        self.assertEqual(["p1"], self.added_cart_product_ids)
        self.assertEqual("add", cart_update["action"])
        self.assertEqual(1, cart_update["cart"]["total_quantity"])
        self.assertEqual(199, cart_update["cart"]["total_amount"])

    async def test_cart_add_without_login_returns_friendly_message(self):
        async def fake_fetch_chat_session_state(*, session_id: UUID) -> dict:
            return {"last_product_cards": [{"product_id": "p1", "name": "商品A"}]}

        chat_service.fetch_chat_session_state = fake_fetch_chat_session_state

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="把第一款加入购物车", user_id="android-local-user"),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)

        self.assertEqual(["start", "trace_ref", "message", "done"], _non_status_names(events))
        self.assertIn("登录", _first_event_data(events, "message")["content"])
        self.assertEqual([], self.added_cart_product_ids)

    async def test_cart_add_without_resolved_product_streams_clarification(self):
        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="把这个加入购物车", user_id=str(uuid4())),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)

        self.assertEqual(["start", "trace_ref", "message", "clarification", "done"], _non_status_names(events))
        self.assertIn("加入购物车", _first_event_data(events, "clarification")["question"])

    async def test_cart_view_streams_cart_update_for_logged_in_user(self):
        user_id = str(uuid4())

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="查看购物车", user_id=user_id),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)
        cart_update = _first_event_data(events, "cart_update")

        self.assertEqual(["start", "trace_ref", "message", "cart_update", "done"], _non_status_names(events))
        self.assertEqual("view", cart_update["action"])
        self.assertEqual(2, cart_update["cart"]["total_quantity"])

    async def test_cart_update_quantity_resolves_rank_and_streams_cart_update(self):
        user_id = str(uuid4())

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="把购物车第一项数量改为2", user_id=user_id),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)
        cart_update = _first_event_data(events, "cart_update")

        self.assertEqual(["start", "trace_ref", "message", "cart_update", "done"], _non_status_names(events))
        self.assertEqual([("cart-item-1", 2)], self.updated_cart_items)
        self.assertEqual("update_quantity", cart_update["action"])
        self.assertEqual(2, cart_update["cart"]["total_quantity"])

    async def test_cart_clear_deletes_all_items_and_streams_cart_update(self):
        user_id = str(uuid4())

        chunks = [
            chunk
            async for chunk in chat_service.stream_chat_events(
                request=ChatStreamRequest(message="清空购物车", user_id=user_id),
                base_url="http://testserver",
            )
        ]

        events = _decode_sse_events(chunks)
        cart_update = _first_event_data(events, "cart_update")

        self.assertEqual(["start", "trace_ref", "message", "cart_update", "done"], _non_status_names(events))
        self.assertEqual(["cart-item-1", "cart-item-2"], self.deleted_cart_item_ids)
        self.assertEqual("clear", cart_update["action"])
        self.assertEqual(0, cart_update["cart"]["total_quantity"])
