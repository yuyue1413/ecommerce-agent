CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS product_faqs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    product_id TEXT NOT NULL REFERENCES products(id),
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (btrim(question) <> ''),
    CHECK (btrim(answer) <> '')
);

CREATE INDEX IF NOT EXISTS idx_product_faqs_product_created
    ON product_faqs(product_id, created_at ASC, id ASC);

ALTER TABLE product_reviews
    ALTER COLUMN user_id DROP NOT NULL;

ALTER TABLE product_reviews
    ADD COLUMN IF NOT EXISTS nickname TEXT;

UPDATE product_reviews
SET nickname = '匿名用户'
WHERE nickname IS NULL OR btrim(nickname) = '';

ALTER TABLE product_reviews
    ALTER COLUMN nickname SET DEFAULT '匿名用户';

ALTER TABLE product_reviews
    ALTER COLUMN nickname SET NOT NULL;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'product_reviews_nickname_non_blank'
    ) THEN
        ALTER TABLE product_reviews
            ADD CONSTRAINT product_reviews_nickname_non_blank CHECK (btrim(nickname) <> '') NOT VALID;
    END IF;
END $$;

ALTER TABLE product_reviews
    VALIDATE CONSTRAINT product_reviews_nickname_non_blank;

ALTER TABLE product_reviews
    DROP CONSTRAINT IF EXISTS product_reviews_user_id_product_id_key;

CREATE UNIQUE INDEX IF NOT EXISTS idx_product_reviews_user_product_not_null
    ON product_reviews(user_id, product_id)
    WHERE user_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_product_reviews_product_updated
    ON product_reviews(product_id, updated_at DESC, id DESC);
