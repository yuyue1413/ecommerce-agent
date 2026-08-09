-- Optional migration for multimodal product retrieval metadata.
-- Run manually on the cloud PostgreSQL database before rebuilding image+text product embeddings.

ALTER TABLE product_knowledge_chunks
    ADD COLUMN IF NOT EXISTS modality TEXT NOT NULL DEFAULT 'text',
    ADD COLUMN IF NOT EXISTS image_url TEXT,
    ADD COLUMN IF NOT EXISTS source_metadata JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS idx_product_chunks_modality
    ON product_knowledge_chunks (modality);

CREATE INDEX IF NOT EXISTS idx_product_chunks_source_metadata
    ON product_knowledge_chunks USING gin (source_metadata);
