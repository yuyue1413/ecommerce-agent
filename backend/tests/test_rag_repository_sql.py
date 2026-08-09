from decimal import Decimal
from unittest import IsolatedAsyncioTestCase

from app.modules.search import rag_repository


class RagRepositorySqlTest(IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.original_get_database_pool = rag_repository.get_database_pool

    async def asyncTearDown(self):
        rag_repository.get_database_pool = self.original_get_database_pool

    async def test_catalog_keyword_and_excluded_terms_include_chunks_and_sku_properties(self):
        captured: dict[str, object] = {}

        class FakeConnection:
            async def fetchval(self, sql, *params):
                return True

            async def fetch(self, sql, *params):
                captured["sql"] = sql
                captured["params"] = params
                return []

        class FakeAcquire:
            async def __aenter__(self):
                return FakeConnection()

            async def __aexit__(self, exc_type, exc, tb):
                return False

        class FakePool:
            def acquire(self):
                return FakeAcquire()

        async def fake_get_database_pool():
            return FakePool()

        rag_repository.get_database_pool = fake_get_database_pool

        await rag_repository.search_catalog_products(
            query="apparel",
            top_k=5,
            category="clothing",
            min_price=Decimal("50"),
            max_price=Decimal("300"),
            brand="Brand A",
            attributes={"size": "M"},
            excluded_terms=["wool"],
            query_expansion_terms=["shirt"],
            boost_terms=["summer"],
        )

        sql = str(captured["sql"])
        self.assertIn("product_knowledge_chunks pcm", sql)
        self.assertIn("product_skus psm", sql)
        self.assertIn("product_knowledge_chunks pcx", sql)
        self.assertIn("product_skus psx", sql)
        self.assertIn("pcm.is_active = TRUE", sql)
        self.assertIn("pcx.is_active = TRUE", sql)
        self.assertIn("pcm.topic", sql)
        self.assertIn("pcm.source_metadata::text", sql)
        self.assertIn("FROM product_skus ps_max", sql)
        self.assertIn("psx.properties::text ILIKE", sql)
        self.assertIn("p.category NOT ILIKE", sql)
        self.assertIn("COALESCE(p.sub_category, '') NOT ILIKE", sql)
        self.assertIn("ps_attr.properties ->>", sql)

    async def test_vector_excluded_terms_include_category_chunks_and_sku_properties(self):
        captured: dict[str, object] = {}

        class FakeConnection:
            async def fetchval(self, sql, *params):
                return True

            async def fetch(self, sql, *params):
                captured["sql"] = sql
                captured["params"] = params
                return []

        class FakeAcquire:
            async def __aenter__(self):
                return FakeConnection()

            async def __aexit__(self, exc_type, exc, tb):
                return False

        class FakePool:
            def acquire(self):
                return FakeAcquire()

        async def fake_get_database_pool():
            return FakePool()

        rag_repository.get_database_pool = fake_get_database_pool

        await rag_repository.search_product_chunks(
            query_embedding=[0.1, 0.2],
            top_k=5,
            category="clothing",
            min_price=None,
            max_price=None,
            excluded_terms=["wool"],
        )

        sql = str(captured["sql"])
        self.assertIn("product_knowledge_chunks excluded_pc", sql)
        self.assertIn("product_skus excluded_ps", sql)
        self.assertIn("pc.is_active = TRUE", sql)
        self.assertIn("excluded_pc.is_active = TRUE", sql)
        self.assertIn("excluded_ps.properties::text ILIKE", sql)
        self.assertIn("p.category NOT ILIKE", sql)
        self.assertIn("COALESCE(p.sub_category, '') NOT ILIKE", sql)

    async def test_product_image_vector_query_joins_products_and_applies_filters(self):
        captured: dict[str, object] = {}

        class FakeConnection:
            async def fetchval(self, sql, *params):
                return True

            async def fetch(self, sql, *params):
                captured["sql"] = sql
                captured["params"] = params
                return []

        class FakeAcquire:
            async def __aenter__(self):
                return FakeConnection()

            async def __aexit__(self, exc_type, exc, tb):
                return False

        class FakePool:
            def acquire(self):
                return FakeAcquire()

        async def fake_get_database_pool():
            return FakePool()

        rag_repository.get_database_pool = fake_get_database_pool

        await rag_repository.search_product_images_by_embedding(
            query_embedding=[0.1, 0.2],
            top_k=5,
            category="clothing",
            min_price=Decimal("50"),
            max_price=Decimal("300"),
            brand="Brand A",
            attributes={"size": "M"},
            excluded_terms=["wool"],
        )

        sql = str(captured["sql"])
        self.assertIn("FROM product_images pi", sql)
        self.assertIn("JOIN products p ON p.id = pi.product_id", sql)
        self.assertIn("pi.embedding <=>", sql)
        self.assertIn("pi.image_url AS matched_image_url", sql)
        self.assertIn("pi.embedding_model AS image_embedding_model", sql)
        self.assertIn("COALESCE(pi.is_primary, FALSE) AS image_is_primary", sql)
        self.assertIn("COALESCE(pi.is_primary, FALSE) DESC", sql)
        self.assertIn("ps_attr.properties ->>", sql)
        self.assertIn("product_knowledge_chunks excluded_pc", sql)
        self.assertIn("product_skus excluded_ps", sql)

    async def test_product_image_vector_query_falls_back_when_primary_column_missing(self):
        captured: dict[str, object] = {}

        class FakeConnection:
            async def fetchval(self, sql, *params):
                return False

            async def fetch(self, sql, *params):
                captured["sql"] = sql
                captured["params"] = params
                return []

        class FakeAcquire:
            async def __aenter__(self):
                return FakeConnection()

            async def __aexit__(self, exc_type, exc, tb):
                return False

        class FakePool:
            def acquire(self):
                return FakeAcquire()

        async def fake_get_database_pool():
            return FakePool()

        rag_repository.get_database_pool = fake_get_database_pool

        await rag_repository.search_product_images_by_embedding(
            query_embedding=[0.1, 0.2],
            top_k=5,
            category=None,
            min_price=None,
            max_price=None,
        )

        sql = str(captured["sql"])
        self.assertIn("FALSE AS image_is_primary", sql)
        self.assertNotIn("pi.is_primary", sql)
