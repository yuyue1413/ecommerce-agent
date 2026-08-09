CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS user_preferences (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    key TEXT NOT NULL,
    value JSONB NOT NULL DEFAULT '{}',
    confidence DOUBLE PRECISION NOT NULL DEFAULT 1.0,
    source TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (user_id, key)
);

CREATE INDEX IF NOT EXISTS idx_user_preferences_user_id
    ON user_preferences (user_id);

CREATE TABLE IF NOT EXISTS agent_memories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    session_id UUID NULL,
    memory_type TEXT NOT NULL CHECK (memory_type IN ('semantic', 'episodic')),
    content TEXT NOT NULL,
    structured_data JSONB NOT NULL DEFAULT '{}',
    embedding HALFVEC(2048) NULL,
    importance DOUBLE PRECISION NOT NULL DEFAULT 0.5,
    last_accessed_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_agent_memories_user_type_created
    ON agent_memories (user_id, memory_type, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_agent_memories_session
    ON agent_memories (session_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_agent_memories_embedding
    ON agent_memories USING hnsw (embedding halfvec_cosine_ops)
    WHERE embedding IS NOT NULL;
