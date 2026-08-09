-- Optional image-vector index for multimodal product recall.
-- Run manually on the cloud PostgreSQL database after product_images embeddings exist.

DO $$
DECLARE
    embedding_type TEXT;
    vector_opclass TEXT;
BEGIN
    SELECT format_type(a.atttypid, a.atttypmod)
    INTO embedding_type
    FROM pg_attribute a
    JOIN pg_class c ON c.oid = a.attrelid
    WHERE c.relname = 'product_images'
      AND a.attname = 'embedding'
      AND NOT a.attisdropped;

    IF embedding_type IS NULL THEN
        RAISE NOTICE 'product_images.embedding not found; skipping vector index';
    ELSE
        vector_opclass := CASE
            WHEN embedding_type LIKE 'vector(%' THEN 'vector_cosine_ops'
            ELSE 'halfvec_cosine_ops'
        END;
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS idx_product_images_embedding ON product_images USING hnsw (embedding %s) WHERE embedding IS NOT NULL',
            vector_opclass
        );
    END IF;
END $$;

DO $$
BEGIN
    IF to_regclass('public.product_images') IS NULL THEN
        RAISE NOTICE 'product_images not found; skipping lookup indexes';
    ELSE
        CREATE INDEX IF NOT EXISTS idx_product_images_product_id
            ON product_images (product_id);
    END IF;
END $$;
