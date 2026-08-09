from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings
from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError
from app.modules.search.repositories.helpers import (
    _content_hash,
    _record_to_dict,
    _vector_cast,
    _vector_literal,
    _vector_opclass,
)


async def fetch_products_for_chunking() -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, name, brand, category, sub_category, price, description, image_url
            FROM products
            ORDER BY created_at ASC, id ASC
            """
        )
        skus = await connection.fetch(
            """
            SELECT product_id, id, properties, price
            FROM product_skus
            ORDER BY created_at ASC, id ASC
            """
        )

    skus_by_product: dict[str, list[dict[str, Any]]] = {}
    for sku in skus:
        sku_data = dict(sku)
        properties = sku_data.get("properties")
        if isinstance(properties, str):
            properties = json.loads(properties)
        skus_by_product.setdefault(sku_data["product_id"], []).append(
            {
                "sku_id": sku_data["id"],
                "properties": properties or {},
                "price": float(sku_data["price"]),
            }
        )

    products = []
    for row in rows:
        product = _record_to_dict(row)
        attributes = {
            "brand": product.get("brand"),
            "sub_category": product.get("sub_category"),
            "skus": skus_by_product.get(product["id"], []),
        }
        product["attributes"] = attributes
        products.append(product)
    return products


async def get_product_chunk_embedding_type() -> str | None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        return await connection.fetchval(
            """
            SELECT format_type(a.atttypid, a.atttypmod)
            FROM pg_attribute a
            JOIN pg_class c ON c.oid = a.attrelid
            WHERE c.relname = 'product_knowledge_chunks'
              AND a.attname = 'embedding'
              AND NOT a.attisdropped
            """
        )


async def replace_product_chunks(product_chunks: dict[str, list[dict[str, Any]]]) -> int:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    settings = get_settings()
    vector_cast = _vector_cast()
    vector_opclass = _vector_opclass()
    total = 0
    async with pool.acquire() as connection:
        async with connection.transaction():
            await connection.execute("DROP INDEX IF EXISTS idx_product_chunks_embedding")
            await connection.execute("DELETE FROM product_knowledge_chunks")
            for product_id, chunks in product_chunks.items():
                for chunk in chunks:
                    content = chunk["content"]
                    await connection.execute(
                        f"""
                        INSERT INTO product_knowledge_chunks (
                            product_id, chunk_type, content, content_hash, embedding, embedding_model, embedded_at
                        )
                        VALUES ($1, $2, $3, $4, $5::{vector_cast}, $6, NOW())
                        ON CONFLICT (product_id, chunk_type, content_hash) DO UPDATE SET
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding,
                            embedding_model = EXCLUDED.embedding_model,
                            embedded_at = NOW()
                        """,
                        product_id,
                        chunk["chunk_type"],
                        content,
                        _content_hash(content),
                        _vector_literal(chunk["embedding"]),
                        settings.embedding_model,
                    )
                    total += 1
            await connection.execute(
                f"""
                CREATE INDEX IF NOT EXISTS idx_product_chunks_embedding
                    ON product_knowledge_chunks USING hnsw (embedding {vector_opclass})
                    WHERE embedding IS NOT NULL
                """
            )
            await connection.execute("ANALYZE product_knowledge_chunks")
    return total


async def fetch_product_chunks_for_embedding() -> list[dict[str, Any]]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT id, product_id, chunk_type, content
            FROM product_knowledge_chunks
            ORDER BY created_at ASC, id ASC
            """
        )
    return [dict(row) for row in rows]


async def update_product_chunk_embeddings(chunks: list[dict[str, Any]]) -> int:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    settings = get_settings()
    vector_cast = _vector_cast()
    vector_opclass = _vector_opclass()
    async with pool.acquire() as connection:
        async with connection.transaction():
            await connection.execute("DROP INDEX IF EXISTS idx_product_chunks_embedding")
            for chunk in chunks:
                await connection.execute(
                    f"""
                    UPDATE product_knowledge_chunks
                    SET embedding = $2::{vector_cast},
                        embedding_model = $3,
                        embedded_at = NOW()
                    WHERE id = $1
                    """,
                    chunk["id"],
                    _vector_literal(chunk["embedding"]),
                    settings.embedding_model,
                )
            await connection.execute(
                f"""
                CREATE INDEX IF NOT EXISTS idx_product_chunks_embedding
                    ON product_knowledge_chunks USING hnsw (embedding {vector_opclass})
                    WHERE embedding IS NOT NULL
                """
            )
            await connection.execute("ANALYZE product_knowledge_chunks")
    return len(chunks)
