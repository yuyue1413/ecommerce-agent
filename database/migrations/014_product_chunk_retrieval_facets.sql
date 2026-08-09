-- Retrieval facet columns for product knowledge chunks.
-- Run manually on the cloud PostgreSQL database before enabling metadata-aware RAG scoring.

ALTER TABLE product_knowledge_chunks
    ADD COLUMN IF NOT EXISTS brand TEXT,
    ADD COLUMN IF NOT EXISTS category TEXT,
    ADD COLUMN IF NOT EXISTS sub_category TEXT,
    ADD COLUMN IF NOT EXISTS source TEXT,
    ADD COLUMN IF NOT EXISTS topic TEXT,
    ADD COLUMN IF NOT EXISTS sentiment TEXT,
    ADD COLUMN IF NOT EXISTS rating NUMERIC,
    ADD COLUMN IF NOT EXISTS price_min NUMERIC,
    ADD COLUMN IF NOT EXISTS price_max NUMERIC,
    ADD COLUMN IF NOT EXISTS trust_level TEXT;

WITH chunk_facets AS (
    SELECT
        pc.id,
        COALESCE(NULLIF(pc.source_metadata ->> 'brand', ''), p.brand) AS brand,
        COALESCE(NULLIF(pc.source_metadata ->> 'category', ''), p.category) AS category,
        COALESCE(NULLIF(pc.source_metadata ->> 'sub_category', ''), p.sub_category) AS sub_category,
        COALESCE(NULLIF(pc.source_metadata ->> 'source', ''), pc.source_table) AS source,
        COALESCE(NULLIF(pc.source_metadata ->> 'topic', ''), pf.topic) AS topic,
        COALESCE(NULLIF(pc.source_metadata ->> 'sentiment', ''), pr.sentiment) AS sentiment,
        COALESCE(
            NULLIF(pc.source_metadata ->> 'rating', '')::numeric,
            pr.rating::numeric,
            prs.avg_rating
        ) AS rating,
        COALESCE(NULLIF(pc.source_metadata ->> 'price_min', '')::numeric, p.price_min, p.price) AS price_min,
        COALESCE(NULLIF(pc.source_metadata ->> 'price_max', '')::numeric, p.price_max, p.price) AS price_max,
        COALESCE(
            NULLIF(pc.source_metadata ->> 'trust_level', ''),
            CASE
                WHEN pc.chunk_type IN ('official_faq', 'product_profile', 'sku_guide') THEN 'high'
                WHEN pc.chunk_type IN ('review_summary', 'risk_notice') THEN 'medium'
                WHEN pc.chunk_type = 'user_review' THEN 'user_generated'
                ELSE NULL
            END
        ) AS trust_level
    FROM product_knowledge_chunks pc
    JOIN products p ON p.id = pc.product_id
    LEFT JOIN product_faqs pf
        ON pc.source_table = 'product_faqs'
       AND pc.source_id = ('faq:' || pf.id::text)
    LEFT JOIN product_reviews pr
        ON pc.source_table = 'product_reviews'
       AND pc.source_id = ('review:' || pr.id::text)
    LEFT JOIN product_review_summaries prs
        ON pc.source_table = 'product_review_summaries'
       AND pc.product_id = prs.product_id
)
UPDATE product_knowledge_chunks pc
SET
    brand = chunk_facets.brand,
    category = chunk_facets.category,
    sub_category = chunk_facets.sub_category,
    source = chunk_facets.source,
    topic = chunk_facets.topic,
    sentiment = chunk_facets.sentiment,
    rating = chunk_facets.rating,
    price_min = chunk_facets.price_min,
    price_max = chunk_facets.price_max,
    trust_level = chunk_facets.trust_level
FROM chunk_facets
WHERE pc.id = chunk_facets.id;

CREATE INDEX IF NOT EXISTS idx_product_chunks_retrieval_facets
    ON product_knowledge_chunks (is_active, chunk_type, category, sub_category);

CREATE INDEX IF NOT EXISTS idx_product_chunks_brand_active
    ON product_knowledge_chunks (brand)
    WHERE is_active = TRUE AND brand IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_product_chunks_topic_active
    ON product_knowledge_chunks (topic)
    WHERE is_active = TRUE AND topic IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_product_chunks_sentiment_active
    ON product_knowledge_chunks (sentiment)
    WHERE is_active = TRUE AND sentiment IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_product_chunks_price_range
    ON product_knowledge_chunks (price_min, price_max)
    WHERE is_active = TRUE;
