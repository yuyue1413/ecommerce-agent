from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase

from app.modules.search import rag_service


class RagParallelRecallTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.originals = {
            "get_settings": rag_service.get_settings,
            "embed_query": rag_service.embed_query,
            "embed_multimodal_query": rag_service.embed_multimodal_query,
            "search_product_chunks": rag_service.search_product_chunks,
            "search_product_images_by_embedding": rag_service.search_product_images_by_embedding,
        }

    async def asyncTearDown(self):
        for name, value in self.originals.items():
            setattr(rag_service, name, value)

    async def test_parallel_recall_merges_text_visual_and_image_branches(self):
        rag_service.get_settings = lambda: SimpleNamespace(
            rag_parallel_recall_enabled=True,
            rag_stage_timeout_seconds=1.2,
        )

        async def fake_embed_query(text: str):
            return [0.1, 0.2]

        async def fake_embed_multimodal_query(
            text: str, image_refs: list[str] | None = None, image_urls: list[str] | None = None
        ):
            assert image_refs or image_urls
            return [0.3, 0.4]

        async def fake_search_product_chunks(**kwargs):
            return [
                {
                    "id": "p1",
                    "name": "Product A",
                    "category": "服饰",
                    "price": 99,
                    "chunk_id": "c1",
                    "chunk_type": "product_profile",
                    "content": "适合通勤",
                    "distance": 0.1,
                }
            ]

        async def fake_search_product_images_by_embedding(**kwargs):
            return [
                {
                    "id": "p1",
                    "name": "Product A",
                    "category": "服饰",
                    "price": 99,
                    "image_id": "img1",
                    "matched_image_url": "https://example.test/a.jpg",
                    "distance": 0.2,
                }
            ]

        rag_service.embed_query = fake_embed_query
        rag_service.embed_multimodal_query = fake_embed_multimodal_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_product_images_by_embedding = fake_search_product_images_by_embedding

        result = await rag_service._recall_stage_rows(
            embedding_query="通勤衬衫",
            visual_embedding_query="通勤衬衫 蓝色",
            embedding_cache={},
            embedding_status={},
            image_refs=["https://example.test/a.jpg"],
            top_k=5,
            category="服饰",
            subcategory=None,
            min_price=None,
            max_price=None,
            brand=None,
            attributes={},
            excluded_terms=[],
            question_type="recommendation",
            retrieval_focus=[],
            effective_retrieval_focus=["适合"],
            effective_search_terms=["通勤衬衫"],
            visual_recall_terms=["蓝色"],
        )

        self.assertEqual(1, len(result["chunk_rows"]))
        self.assertEqual(1, len(result["visual_text_rows"]))
        self.assertEqual(1, len(result["image_rows"]))
        self.assertFalse(result["parallel_recall_timeout"])
        self.assertEqual({}, result["parallel_recall_errors"])
