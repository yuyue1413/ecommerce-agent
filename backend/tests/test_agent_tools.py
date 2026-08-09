from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase

from app.agent.tools.base import ToolContext
from app.agent.tools.catalog import AddToCartTool, CompareProductsTool, SearchProductsTool
from app.modules.commerce.cart.schemas import CartResponse


class AgentToolsTest(IsolatedAsyncioTestCase):
    async def test_search_products_tool_maps_excluded_terms_and_returns_summary(self):
        captured = {}

        async def fake_search_products(**kwargs):
            captured.update(kwargs)
            return SimpleNamespace(items=[object(), object()])

        tool = SearchProductsTool(search_products_func=fake_search_products)

        result = await tool.invoke(
            ToolContext(base_url="http://testserver"),
            {
                "query": "cleanser",
                "max_price": 200,
                "brand": "Brand A",
                "attributes": {"size": "M"},
                "excluded_terms": ["alcohol"],
                "query_expansion_terms": ["shirt", "dress"],
                "image_refs": ["https://example.test/image.jpg"],
                "boost_terms": ["summer"],
                "limit": 5,
            },
        )

        self.assertEqual("Brand A", captured["brand"])
        self.assertEqual({"size": "M"}, captured["attributes"])
        self.assertEqual(["alcohol"], captured["excluded_terms"])
        self.assertEqual(["shirt", "dress"], captured["query_expansion_terms"])
        self.assertEqual(["https://example.test/image.jpg"], captured["image_refs"])
        self.assertEqual(["summer"], captured["boost_terms"])
        self.assertNotIn("memory_boost_terms", captured)
        self.assertNotIn("context_boost_terms", captured)
        self.assertEqual(5, captured["top_k"])
        self.assertTrue(result.summary.startswith("hits=2"))
        self.assertIn("stage=unknown", result.summary)
        self.assertFalse(result.retryable)

    async def test_add_to_cart_tool_uses_authenticated_user_id(self):
        captured = {}

        async def fake_add_cart_item(**kwargs):
            captured.update(kwargs)
            return CartResponse(items=[], total_quantity=1, total_amount=99)

        tool = AddToCartTool(add_cart_item_func=fake_add_cart_item)

        result = await tool.invoke(
            ToolContext(base_url="http://testserver", authenticated_user_id="user-1"),
            {"product_id": "p1", "quantity": 1},
        )

        self.assertEqual("user-1", captured["user_id"])
        self.assertEqual("p1", captured["request"].product_id)
        self.assertEqual("total_quantity=1", result.summary)

    async def test_compare_products_tool_resolves_recent_product_ranks(self):
        async def fake_fetch_products(product_refs):
            self.assertEqual(["p1", "p2"], product_refs)
            return [
                {
                    "id": "p1",
                    "name": "Product A",
                    "price": 100,
                    "brand": "A",
                    "category": "cat",
                    "description": "A desc",
                },
                {
                    "id": "p2",
                    "name": "Product B",
                    "price": 120,
                    "brand": "B",
                    "category": "cat",
                    "description": "B desc",
                },
            ]

        tool = CompareProductsTool(fetch_products_func=fake_fetch_products)
        context = ToolContext(
            base_url="http://testserver",
            current_state={
                "last_product_cards": [
                    {"product_id": "p1", "name": "Product A"},
                    {"product_id": "p2", "name": "Product B"},
                ]
            },
        )

        result = await tool.invoke(
            context,
            {"compare_refs": [{"type": "rank", "rank": 1}, {"type": "rank", "rank": 2}]},
        )

        self.assertEqual("products=2", result.summary)
        self.assertEqual(["维度", "Product A", "Product B"], result.data["table"].columns)
        self.assertFalse(result.retryable)
