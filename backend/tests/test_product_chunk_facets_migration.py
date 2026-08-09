from pathlib import Path
from unittest import TestCase


class ProductChunkFacetsMigrationTest(TestCase):
    def test_migration_adds_retrieval_facet_columns_and_uses_cte_backfill(self):
        root = Path(__file__).resolve().parents[2]
        sql = (root / "database" / "migrations" / "014_product_chunk_retrieval_facets.sql").read_text(
            encoding="utf-8"
        )

        for column in [
            "brand",
            "category",
            "sub_category",
            "source",
            "topic",
            "sentiment",
            "rating",
            "price_min",
            "price_max",
            "trust_level",
        ]:
            self.assertIn(f"ADD COLUMN IF NOT EXISTS {column}", sql)

        self.assertIn("WITH chunk_facets AS", sql)
        self.assertIn("UPDATE product_knowledge_chunks pc", sql)
        self.assertIn("WHERE pc.id = chunk_facets.id", sql)
        self.assertIn("idx_product_chunks_retrieval_facets", sql)
        self.assertIn("idx_product_chunks_topic_active", sql)
