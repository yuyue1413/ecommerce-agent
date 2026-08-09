CREATE TABLE IF NOT EXISTS address_regions (
    code TEXT PRIMARY KEY,
    parent_code TEXT NULL REFERENCES address_regions(code),
    level TEXT NOT NULL CHECK (level IN ('province', 'city', 'district', 'street')),
    name TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_address_regions_parent_active
    ON address_regions(parent_code, is_active, sort_order);

CREATE INDEX IF NOT EXISTS idx_address_regions_level_active
    ON address_regions(level, is_active, sort_order);

UPDATE orders SET address_id = NULL;

DROP TABLE IF EXISTS user_addresses;

CREATE TABLE user_addresses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    receiver_name TEXT NOT NULL,
    phone TEXT NOT NULL CHECK (phone ~ '^1[3-9][0-9]{9}$'),
    province_code TEXT NOT NULL REFERENCES address_regions(code),
    province TEXT NOT NULL,
    city_code TEXT NOT NULL REFERENCES address_regions(code),
    city TEXT NOT NULL,
    district_code TEXT NOT NULL REFERENCES address_regions(code),
    district TEXT NOT NULL,
    street_code TEXT NOT NULL REFERENCES address_regions(code),
    street TEXT NOT NULL,
    detail TEXT NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (btrim(receiver_name) <> ''),
    CHECK (btrim(province) <> ''),
    CHECK (btrim(city) <> ''),
    CHECK (btrim(district) <> ''),
    CHECK (btrim(street) <> ''),
    CHECK (btrim(detail) <> '')
);

CREATE INDEX IF NOT EXISTS idx_user_addresses_user_id
    ON user_addresses(user_id);

CREATE UNIQUE INDEX IF NOT EXISTS idx_user_addresses_one_default
    ON user_addresses(user_id)
    WHERE is_default;
