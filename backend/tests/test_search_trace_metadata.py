from unittest import TestCase

from app.agent.graph.nodes.base import _safe_search_metadata


class SearchTraceMetadataTest(TestCase):
    def test_safe_search_metadata_keeps_recall_debug_fields(self):
        metadata = {
            "final_stage": "strict",
            "fallback_used": False,
            "rag_hits": 0,
            "catalog_hits": 3,
            "final_hits": 3,
            "candidate_count": 3,
            "final_product_count": 3,
            "input": {"query": "apparel", "category": "clothing"},
            "executed": {"query": "apparel", "embedding_query": "apparel shirt dress"},
            "filters": {"category": "clothing", "max_price": "300", "excluded_terms": ["wool"]},
            "search_degradation": {"final_stage": "strict", "terms": ["apparel", "shirt", "dress"]},
            "recall_channels": {"dense_primary_recall": {"hits": 2}, "bm25_keyword_recall": {"hits": 3}},
            "channel_counts": {"dense_primary_recall": 2, "bm25_keyword_recall": 3},
            "score_breakdown": {
                "chunk_type_counts": {"official_faq": 2},
                "hybrid": [{"product_id": "p1", "chunk_type": "official_faq", "score": 0.91}],
            },
            "stage_attempts": [{"stage": "strict", "rag_hits": 0, "catalog_hits": 3, "candidate_count": 3}],
            "unsafe": "hidden",
        }

        safe = _safe_search_metadata(metadata)

        self.assertEqual("apparel shirt dress", safe["executed"]["embedding_query"])
        self.assertEqual({"query": "apparel", "category": "clothing"}, safe["input"])
        self.assertEqual({"category": "clothing", "max_price": "300", "excluded_terms": ["wool"]}, safe["filters"])
        self.assertEqual("strict", safe["final_stage"])
        self.assertEqual(3, safe["candidate_count"])
        self.assertEqual(3, safe["final_product_count"])
        self.assertEqual(["apparel", "shirt", "dress"], safe["search_degradation"]["terms"])
        self.assertEqual({"dense_primary_recall": 2, "bm25_keyword_recall": 3}, safe["channel_counts"])
        self.assertEqual({"hits": 3}, safe["recall_channels"]["bm25_keyword_recall"])
        self.assertEqual({"official_faq": 2}, safe["score_breakdown"]["chunk_type_counts"])
        self.assertEqual(
            [{"product_id": "p1", "chunk_type": "official_faq", "score": 0.91}], safe["score_breakdown"]["hybrid"]
        )
        self.assertEqual(
            [{"stage": "strict", "rag_hits": 0, "catalog_hits": 3, "candidate_count": 3}], safe["stage_attempts"]
        )
        self.assertNotIn("unsafe", safe)
