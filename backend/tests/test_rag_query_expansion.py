from decimal import Decimal
from unittest import IsolatedAsyncioTestCase

from app.modules.search import rag_service


class RagQueryExpansionTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_get_product_chunk_embedding_type = rag_service.get_product_chunk_embedding_type
        self.original_embed_query = rag_service.embed_query
        self.original_embed_multimodal_query = rag_service.embed_multimodal_query
        self.original_search_product_chunks = rag_service.search_product_chunks
        self.original_search_product_images_by_embedding = rag_service.search_product_images_by_embedding
        self.original_product_image_embedding_diagnostics = rag_service.product_image_embedding_diagnostics
        self.original_prefilter_catalog_product_ids = rag_service.prefilter_catalog_product_ids
        self.original_search_catalog_products = rag_service.search_catalog_products
        self.original_fetch_product_rating_summaries = rag_service.fetch_product_rating_summaries
        rag_service.prefilter_catalog_product_ids = _no_prefilter
        rag_service.clear_embedding_column_validation_cache()

    async def asyncTearDown(self):
        rag_service.get_product_chunk_embedding_type = self.original_get_product_chunk_embedding_type
        rag_service.embed_query = self.original_embed_query
        rag_service.embed_multimodal_query = self.original_embed_multimodal_query
        rag_service.search_product_chunks = self.original_search_product_chunks
        rag_service.search_product_images_by_embedding = self.original_search_product_images_by_embedding
        rag_service.product_image_embedding_diagnostics = self.original_product_image_embedding_diagnostics
        rag_service.prefilter_catalog_product_ids = self.original_prefilter_catalog_product_ids
        rag_service.search_catalog_products = self.original_search_catalog_products
        rag_service.fetch_product_rating_summaries = self.original_fetch_product_rating_summaries
        rag_service.clear_embedding_column_validation_cache()

    async def test_query_expansion_terms_drive_embedding_and_catalog_fallback(self):
        captured: dict[str, object] = {"catalog_calls": []}

        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            captured["embedding_query"] = query
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            captured["rag_called"] = True
            return []

        async def fake_search_catalog_products(**kwargs):
            captured["catalog_calls"].append(kwargs)
            if not {"shirt", "dress"} & set(kwargs["query_expansion_terms"]):
                return []
            return [
                {
                    "id": "p1",
                    "name": "Shirt A",
                    "category": "apparel",
                    "price": Decimal("99"),
                    "image_url": None,
                    "chunk_id": None,
                    "chunk_type": "catalog_fallback",
                    "content": "Shirt A",
                    "distance": 0.35,
                    "catalog_fallback": True,
                    "recall_source": kwargs.get("recall_source"),
                }
            ]

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="apparel",
            top_k=5,
            category=None,
            min_price=None,
            max_price=None,
            excluded_terms=[],
            query_expansion_terms=["shirt", "dress"],
        )

        self.assertTrue(captured["rag_called"])
        self.assertEqual("apparel shirt dress", captured["embedding_query"])
        self.assertTrue(
            any({"shirt", "dress"} <= set(call["query_expansion_terms"]) for call in captured["catalog_calls"])
        )
        self.assertEqual("expansion", response.metadata["final_stage"])
        self.assertIn("shirt", response.metadata["search_degradation"]["terms"])
        self.assertIn("dress", response.metadata["search_degradation"]["terms"])
        self.assertGreater(response.metadata["recall_channels"]["expansion_recall"]["hits"], 0)
        self.assertEqual(1, len(response.items))

    async def test_embedding_query_uses_category_and_boost_terms(self):
        captured: dict[str, object] = {}

        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            captured["embedding_query"] = query
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            captured["rag_kwargs"] = kwargs
            return [
                {
                    "id": "p1",
                    "name": "Summer Shirt",
                    "category": "clothing",
                    "price": Decimal("99"),
                    "image_url": None,
                    "chunk_id": "c1",
                    "chunk_type": "summary",
                    "content": "summer shirt",
                    "distance": 0.1,
                }
            ]

        async def fake_search_catalog_products(**kwargs):
            captured.setdefault("catalog_calls", []).append(kwargs)
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="apparel",
            top_k=5,
            category="clothing",
            min_price=None,
            max_price=Decimal("300"),
            excluded_terms=["wool"],
            query_expansion_terms=["shirt"],
            boost_terms=["summer"],
            question_type="sku_value",
            retrieval_focus=["规格", "性价比"],
        )

        self.assertEqual("apparel clothing summer", captured["embedding_query"])
        self.assertEqual("clothing", captured["rag_kwargs"]["category"])
        self.assertEqual(Decimal("300"), captured["rag_kwargs"]["max_price"])
        self.assertEqual(["wool"], captured["rag_kwargs"]["excluded_terms"])
        self.assertEqual("sku_value", captured["rag_kwargs"]["question_type"])
        self.assertEqual(["规格", "性价比"], captured["rag_kwargs"]["retrieval_focus"])
        self.assertEqual("strict", response.metadata["final_stage"])
        self.assertEqual("apparel clothing summer", response.metadata["executed"]["embedding_query"])
        self.assertNotIn("shirt", response.metadata["search_degradation"]["terms"])
        self.assertIn("hybrid", response.metadata["score_breakdown"])
        self.assertEqual(
            {"category": "clothing", "max_price": "300", "excluded_terms": ["wool"]},
            response.metadata["filters"],
        )
        self.assertEqual(1, response.metadata["candidate_count"])
        self.assertEqual(1, response.metadata["final_product_count"])

    async def test_zero_candidates_do_not_expand_to_family_fallback(self):
        embedding_queries: list[str] = []
        catalog_calls: list[dict[str, object]] = []

        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            embedding_queries.append(query)
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            return []

        async def fake_search_catalog_products(**kwargs):
            catalog_calls.append(kwargs)
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="apparel",
            top_k=5,
            category="clothing",
            min_price=Decimal("50"),
            max_price=Decimal("200"),
            excluded_terms=["wool"],
            query_expansion_terms=["shirt"],
            boost_terms=["summer"],
        )

        stages = [attempt["stage"] for attempt in response.metadata["stage_attempts"]]
        self.assertEqual(
            [
                "strict",
                "drop_soft",
                "expansion",
                "same_category_catalog",
                "drop_subcategory",
            ],
            stages,
        )
        self.assertNotIn("family_fallback", stages)
        self.assertEqual("drop_subcategory", response.metadata["final_stage"])
        self.assertEqual("apparel clothing shirt", embedding_queries[-1])
        self.assertIn("shirt", response.metadata["search_degradation"]["terms"])
        self.assertTrue(all(call.get("category") == "clothing" for call in catalog_calls))
        self.assertEqual(0, response.metadata["candidate_count"])
        self.assertEqual(0, len(response.items))

    async def test_image_refs_drive_multimodal_embedding_metadata(self):
        captured: dict[str, object] = {}

        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_multimodal_query(*, text, image_urls):
            captured["multimodal_text"] = text
            captured["image_urls"] = image_urls
            return [0.3, 0.4]

        async def fake_embed_query(query):
            captured["text_embedding_query"] = query
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            captured["query_embedding"] = kwargs["query_embedding"]
            return [
                {
                    "id": "p1",
                    "name": "Coat A",
                    "category": "outerwear",
                    "price": Decimal("399"),
                    "image_url": None,
                    "chunk_id": "c1",
                    "chunk_type": "multimodal_summary",
                    "content": "Coat A",
                    "distance": 0.1,
                }
            ]

        async def fake_search_product_images_by_embedding(**kwargs):
            captured["image_recall_embedding"] = kwargs["query_embedding"]
            return []

        async def fake_search_catalog_products(**kwargs):
            captured.setdefault("catalog_calls", []).append(kwargs)
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.embed_multimodal_query = fake_embed_multimodal_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_product_images_by_embedding = fake_search_product_images_by_embedding
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="coat",
            top_k=5,
            category=None,
            min_price=None,
            max_price=Decimal("500"),
            excluded_terms=[],
            query_expansion_terms=["outerwear"],
            image_refs=["https://example.test/street.jpg"],
        )

        self.assertEqual("coat", captured["text_embedding_query"])
        self.assertEqual("", captured["multimodal_text"])
        self.assertEqual(["https://example.test/street.jpg"], captured["image_urls"])
        self.assertEqual([0.1, 0.2], captured["query_embedding"])
        self.assertEqual([0.3, 0.4], captured["image_recall_embedding"])
        self.assertEqual(0, response.metadata["channel_counts"]["image_recall"])
        self.assertEqual(1, response.metadata["channel_counts"]["dense_primary_recall"])
        self.assertFalse(response.metadata["fallback_used"])

    async def test_product_image_recall_merges_with_chunk_recall(self):
        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_multimodal_query(*, text, image_urls):
            return [0.3, 0.4]

        async def fake_embed_query(query):
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            return [
                {
                    "id": "p1",
                    "name": "Chunk Coat",
                    "category": "outerwear",
                    "price": Decimal("399"),
                    "image_url": None,
                    "chunk_id": "c1",
                    "chunk_type": "summary",
                    "content": "warm coat",
                    "distance": 0.2,
                }
            ]

        async def fake_search_product_images_by_embedding(**kwargs):
            return [
                {
                    "id": "p1",
                    "name": "Chunk Coat",
                    "category": "outerwear",
                    "price": Decimal("399"),
                    "image_url": None,
                    "image_id": "img1",
                    "matched_image_url": "https://example.test/p1.jpg",
                    "image_embedding_model": "test-multimodal",
                    "image_is_primary": True,
                    "distance": 0.1,
                },
                {
                    "id": "p2",
                    "name": "Visual Coat",
                    "category": "outerwear",
                    "price": Decimal("299"),
                    "image_url": None,
                    "image_id": "img2",
                    "matched_image_url": "https://example.test/p2.jpg",
                    "image_embedding_model": "test-multimodal",
                    "image_is_primary": False,
                    "distance": 0.12,
                },
            ]

        async def fake_search_catalog_products(**kwargs):
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.embed_multimodal_query = fake_embed_multimodal_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_product_images_by_embedding = fake_search_product_images_by_embedding
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="coat",
            top_k=5,
            category=None,
            min_price=None,
            max_price=None,
            excluded_terms=[],
            image_refs=["https://example.test/street.jpg"],
        )

        self.assertEqual(["p1", "p2"], [item.product.id for item in response.items])
        self.assertEqual(2, response.metadata["rag_hits"])
        self.assertEqual(1, response.metadata["channel_counts"]["dense_primary_recall"])
        self.assertEqual(2, response.metadata["channel_counts"]["image_recall"])
        self.assertIn("product_image", [evidence.chunk_type for evidence in response.items[0].evidence])
        self.assertIn("fusion", response.metadata["score_breakdown"])
        self.assertIn("image", response.items[0].metadata.get("match_sources") or [])

    async def test_visual_terms_drive_visual_text_recall(self):
        captured: dict[str, object] = {"embedding_queries": [], "chunk_calls": []}

        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            captured["embedding_queries"].append(query)
            if query == "bag red minimal":
                return [0.5, 0.6]
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            captured["chunk_calls"].append(kwargs)
            if kwargs["query_embedding"] == [0.5, 0.6]:
                return [
                    {
                        "id": "p2",
                        "name": "Visual Bag",
                        "category": "bags",
                        "price": Decimal("199"),
                        "image_url": None,
                        "chunk_id": "c2",
                        "chunk_type": "product_profile",
                        "content": "red minimal bag",
                        "distance": 0.08,
                    }
                ]
            return []

        async def fake_search_catalog_products(**kwargs):
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="bag",
            top_k=5,
            category=None,
            min_price=None,
            max_price=None,
            excluded_terms=[],
            visual_terms=["red", "minimal"],
            visual_attributes={"style": ["minimal"]},
        )

        self.assertIn("bag red minimal", captured["embedding_queries"])
        self.assertEqual(1, response.metadata["channel_counts"]["visual_text_recall"])
        self.assertEqual(1, response.metadata["rag_hits"])
        self.assertIn("visual_text", response.items[0].metadata.get("match_sources") or [])

    async def test_multimodal_recall_metadata_exposes_diagnostics_and_valid_hits(self):
        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_product_image_embedding_diagnostics():
            return {
                "table_exists": True,
                "total": 10,
                "embedding_count": 8,
                "coverage": 0.8,
                "embedding_column_type": "halfvec(2048)",
                "embedding_dimensions": 2048,
                "embedding_index_count": 1,
            }

        async def fake_embed_multimodal_query(*, text, image_urls):
            return [0.3, 0.4]

        async def fake_embed_query(query):
            return [0.1, 0.2]

        async def fake_search_product_chunks(**kwargs):
            if kwargs["query_embedding"] == [0.1, 0.2] and kwargs.get("retrieval_focus"):
                return [
                    {
                        "id": "p2",
                        "name": "Visual Serum",
                        "category": "美妆护肤",
                        "sub_category": "精华",
                        "price": Decimal("199"),
                        "image_url": None,
                        "chunk_id": "c2",
                        "chunk_type": "product_profile",
                        "content": "银色泵头 精华",
                        "distance": 0.08,
                    }
                ]
            return []

        async def fake_search_product_images_by_embedding(**kwargs):
            return [
                {
                    "id": "p1",
                    "name": "Image Serum",
                    "category": "美妆护肤",
                    "sub_category": "精华",
                    "price": Decimal("229"),
                    "image_url": None,
                    "image_id": "img1",
                    "matched_image_url": "https://example.test/p1.jpg",
                    "image_embedding_model": "test",
                    "image_is_primary": True,
                    "distance": 0.05,
                }
            ]

        async def fake_search_catalog_products(**kwargs):
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.product_image_embedding_diagnostics = fake_product_image_embedding_diagnostics
        rag_service.embed_query = fake_embed_query
        rag_service.embed_multimodal_query = fake_embed_multimodal_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_product_images_by_embedding = fake_search_product_images_by_embedding
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="图片同款",
            top_k=5,
            category="美妆护肤",
            subcategory="精华",
            excluded_terms=[],
            image_refs=["https://example.test/query.jpg"],
            image_intent="same_product",
            visual_terms=["银色泵头", "精华"],
        )

        self.assertTrue(response.metadata["image_vector_recall_enabled"])
        self.assertTrue(response.metadata["image_vector_recall_used"])
        self.assertIsNone(response.metadata["image_vector_recall_error"])
        self.assertEqual(2, response.metadata["image_embedding_dimension"])
        self.assertEqual(0.8, response.metadata["product_image_embedding_coverage"])
        self.assertEqual(1, response.metadata["image_recall_raw_hits"])
        self.assertEqual(1, response.metadata["image_recall_valid_hits"])
        self.assertEqual(1, response.metadata["visual_text_recall_raw_hits"])
        self.assertEqual(1, response.metadata["visual_text_recall_valid_hits"])

    async def test_same_product_without_visual_taxonomy_still_runs_image_recall(self):
        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            return [0.1, 0.2]

        async def fake_embed_multimodal_query(*, text, image_urls):
            return [0.3, 0.4]

        async def fake_search_product_chunks(**kwargs):
            return []

        async def fake_search_product_images_by_embedding(**kwargs):
            return [
                {
                    "id": "p1",
                    "name": "Image Match",
                    "category": "美妆护肤",
                    "sub_category": "精华",
                    "price": Decimal("199"),
                    "image_url": None,
                    "image_id": "img1",
                    "matched_image_url": "https://example.test/p1.jpg",
                    "image_embedding_model": "test",
                    "image_is_primary": True,
                    "distance": 0.05,
                }
            ]

        async def fake_search_catalog_products(**kwargs):
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.embed_multimodal_query = fake_embed_multimodal_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_product_images_by_embedding = fake_search_product_images_by_embedding
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="图片同款",
            top_k=5,
            category=None,
            subcategory=None,
            excluded_terms=[],
            image_refs=["https://example.test/query.jpg"],
            image_intent="same_product",
            visual_terms=[],
        )

        self.assertEqual(["p1"], [item.product.id for item in response.items])
        self.assertTrue(response.metadata["image_vector_recall_enabled"])
        self.assertTrue(response.metadata["image_vector_recall_used"])
        self.assertEqual(1, response.metadata["image_recall_raw_hits"])
        self.assertEqual(1, response.metadata["image_recall_valid_hits"])
        self.assertIn("enhanced", response.metadata["execution_policy"]["executed_tiers"])

    async def test_image_request_runs_enhanced_even_when_fast_catalog_has_enough_hits(self):
        async def fake_get_product_chunk_embedding_type():
            settings = rag_service.get_settings()
            return f"{settings.embedding_vector_type}({settings.embedding_dimensions})"

        async def fake_embed_query(query):
            return [0.1, 0.2]

        async def fake_embed_multimodal_query(*, text, image_urls):
            return [0.3, 0.4]

        async def fake_search_product_chunks(**kwargs):
            return []

        async def fake_search_product_images_by_embedding(**kwargs):
            return [
                {
                    "id": "p_img",
                    "name": "Image Match",
                    "category": "美妆护肤",
                    "sub_category": "精华",
                    "price": Decimal("199"),
                    "image_url": None,
                    "image_id": "img1",
                    "matched_image_url": "https://example.test/p-img.jpg",
                    "image_embedding_model": "test",
                    "image_is_primary": True,
                    "distance": 0.04,
                }
            ]

        async def fake_search_catalog_products(**kwargs):
            if kwargs.get("recall_source") == "bm25_keyword_recall":
                return [
                    {
                        "id": f"p_fast_{index}",
                        "name": f"Fast {index}",
                        "category": "美妆护肤",
                        "sub_category": "精华",
                        "price": Decimal("199"),
                        "image_url": None,
                        "chunk_type": "catalog_fallback",
                        "content": "fast",
                        "distance": 0.2,
                        "catalog_fallback": True,
                    }
                    for index in range(1, 4)
                ]
            return []

        async def fake_fetch_product_rating_summaries(*, product_ids, user_id):
            return {}

        rag_service.get_product_chunk_embedding_type = fake_get_product_chunk_embedding_type
        rag_service.embed_query = fake_embed_query
        rag_service.embed_multimodal_query = fake_embed_multimodal_query
        rag_service.search_product_chunks = fake_search_product_chunks
        rag_service.search_product_images_by_embedding = fake_search_product_images_by_embedding
        rag_service.search_catalog_products = fake_search_catalog_products
        rag_service.fetch_product_rating_summaries = fake_fetch_product_rating_summaries

        response = await rag_service.search_products(
            base_url="http://testserver",
            query="美妆护肤 图片同款",
            top_k=5,
            category="美妆护肤",
            excluded_terms=[],
            image_refs=["https://example.test/query.jpg"],
            image_intent="same_product",
        )

        self.assertIn("enhanced", response.metadata["execution_policy"]["executed_tiers"])
        self.assertEqual(1, response.metadata["image_recall_raw_hits"])
        self.assertIn("p_img", [item.product.id for item in response.items])


async def _no_prefilter(**kwargs):
    return None
