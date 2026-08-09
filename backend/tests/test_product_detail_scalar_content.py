from datetime import datetime, timezone
from unittest import IsolatedAsyncioTestCase
from uuid import uuid4

from app.modules.catalog import product_service


class ProductDetailScalarContentTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_fetch_product_by_id = product_service.fetch_product_by_id
        self.original_fetch_product_rating_summaries = product_service.fetch_product_rating_summaries
        self.original_list_product_faqs = product_service.list_product_faqs
        self.original_list_product_reviews = product_service.list_product_reviews

    async def asyncTearDown(self):
        product_service.fetch_product_by_id = self.original_fetch_product_by_id
        product_service.fetch_product_rating_summaries = self.original_fetch_product_rating_summaries
        product_service.list_product_faqs = self.original_list_product_faqs
        product_service.list_product_reviews = self.original_list_product_reviews

    async def test_product_detail_returns_scalar_faqs_reviews_and_rating(self):
        product_id = "p1"
        user_id = uuid4()
        now = datetime(2026, 6, 3, 10, 0, tzinfo=timezone.utc)

        async def fake_fetch_product_by_id(value):
            self.assertEqual(product_id, value)
            return {
                "id": product_id,
                "name": "测试精华",
                "category": "美妆护肤",
                "price": 720,
                "image_url": None,
                "description": "修护保湿",
                "attributes": {"brand": "品牌A", "sub_category": "精华", "rag_knowledge": {"official_faq": []}},
            }

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            self.assertEqual([product_id], product_ids)
            return {
                product_id: {
                    "product_id": product_id,
                    "average_rating": 3.5,
                    "review_count": 2,
                    "my_rating": 5 if user_id else None,
                }
            }

        async def fake_list_product_faqs(*, product_id):
            return [
                {
                    "id": uuid4(),
                    "product_id": product_id,
                    "question": "怎么使用？",
                    "answer": "晚间使用。",
                    "created_at": now,
                    "updated_at": now,
                }
            ]

        async def fake_list_product_reviews(*, product_id):
            return [
                {
                    "id": uuid4(),
                    "user_id": None,
                    "product_id": product_id,
                    "nickname": "李小米",
                    "rating": 2,
                    "content": "保湿一般。",
                    "created_at": now,
                    "updated_at": now,
                },
                {
                    "id": uuid4(),
                    "user_id": user_id,
                    "product_id": product_id,
                    "nickname": "真实用户",
                    "rating": 5,
                    "content": "吸收快。",
                    "created_at": now,
                    "updated_at": now,
                },
            ]

        product_service.fetch_product_by_id = fake_fetch_product_by_id
        product_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries
        product_service.list_product_faqs = fake_list_product_faqs
        product_service.list_product_reviews = fake_list_product_reviews

        detail = await product_service.get_product(
            base_url="http://testserver", product_id=product_id, user_id=str(user_id)
        )

        self.assertEqual(3.5, detail.average_rating)
        self.assertEqual(2, detail.review_count)
        self.assertEqual(5, detail.my_rating)
        self.assertEqual("怎么使用？", detail.faqs[0].question)
        self.assertEqual("李小米", detail.reviews[0].nickname)
        self.assertIsNone(detail.reviews[0].user_id)
