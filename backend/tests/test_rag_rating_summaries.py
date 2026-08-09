from decimal import Decimal
from unittest import IsolatedAsyncioTestCase

from app.modules.search import rag_service


class RagRatingSummaryTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_get_product_chunk_embedding_type = rag_service.get_product_chunk_embedding_type
        self.original_embed_query = rag_service.embed_query
        self.original_search_product_chunks = rag_service.search_product_chunks
        self.original_search_catalog_products = rag_service.search_catalog_products
        self.original_fetch_product_rating_summaries = rag_service.fetch_product_rating_summaries

    async def asyncTearDown(self):
        rag_service.get_product_chunk_embedding_type = self.original_get_product_chunk_embedding_type
        rag_service.embed_query = self.original_embed_query
        rag_service.search_product_chunks = self.original_search_product_chunks
        rag_service.search_catalog_products = self.original_search_catalog_products
        rag_service.fetch_product_rating_summaries = self.original_fetch_product_rating_summaries

    async def test_rag_search_applies_product_review_summaries(self):
        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            self.assertEqual("修护精华", query)
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            self.assertEqual(Decimal("700"), kwargs["min_price"])
            return [
                {
                    "id": "p1",
                    "name": "测试精华",
                    "category": "美妆护肤",
                    "price": Decimal("720"),
                    "image_url": None,
                    "chunk_id": "c1",
                    "chunk_type": "user_review",
                    "content": "用户反馈吸收快。",
                    "distance": 0.1,
                }
            ]

        async def fake_search_catalog_products(**kwargs):
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            self.assertEqual(["p1"], product_ids)
            self.assertIsNone(user_id)
            return {"p1": {"average_rating": 4.6, "review_count": 12, "my_rating": None}}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="修护精华",
            top_k=5,
            category=None,
            min_price=Decimal("700"),
            max_price=None,
            excluded_terms=[],
        )

        self.assertEqual(4.6, response.items[0].product.average_rating)
        self.assertEqual(12, response.items[0].product.review_count)
