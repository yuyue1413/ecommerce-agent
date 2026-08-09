from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import sys
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.database import close_database, get_database_pool  # noqa: E402
from app.core.errors import DatabaseUnavailableError  # noqa: E402
from app.modules.search.embedding_service import embed_multimodal_query  # noqa: E402
from app.modules.search.rag_repository_helpers import _vector_cast, _vector_literal, _vector_opclass  # noqa: E402


async def main() -> None:
    parser = argparse.ArgumentParser(description="Backfill product_images embeddings in cloud PostgreSQL.")
    parser.add_argument("--limit", type=int, default=50, help="Maximum images to backfill in this run.")
    parser.add_argument(
        "--dry-run", action="store_true", help="Only report candidate rows; do not call embedding provider or write DB."
    )
    parser.add_argument(
        "--rebuild-index", action="store_true", help="Create the product_images embedding HNSW index after updates."
    )
    args = parser.parse_args()

    settings = get_settings()
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    updated = 0
    failures: list[dict[str, Any]] = []
    try:
        async with pool.acquire() as connection:
            rows = await connection.fetch(
                """
                SELECT id, product_id, image_url
                FROM product_images
                WHERE embedding IS NULL
                  AND COALESCE(image_url, '') <> ''
                ORDER BY id
                LIMIT $1
                """,
                max(1, min(args.limit, 500)),
            )
            if args.dry_run:
                print(
                    json.dumps(
                        {
                            "dry_run": True,
                            "candidate_count": len(rows),
                            "candidates": [dict(row) for row in rows[:20]],
                        },
                        ensure_ascii=False,
                        indent=2,
                        default=str,
                    )
                )
                return

            for row in rows:
                image_id = row["id"]
                image_url = str(row["image_url"] or "").strip()
                try:
                    embedding = await embed_multimodal_query(text="", image_urls=[image_url])
                    await connection.execute(
                        f"""
                        UPDATE product_images
                        SET embedding = $2::{_vector_cast()},
                            embedding_model = $3,
                            embedded_at = NOW()
                        WHERE id = $1
                        """,
                        image_id,
                        _vector_literal(embedding),
                        settings.embedding_model,
                    )
                    updated += 1
                except Exception as exc:  # noqa: BLE001 - continue batch and report failures.
                    failures.append(
                        {
                            "id": image_id,
                            "product_id": row.get("product_id"),
                            "image_url": image_url,
                            "error": f"{exc.__class__.__name__}: {str(exc)[:160]}",
                        }
                    )

            if args.rebuild_index and updated:
                await connection.execute(
                    f"""
                    CREATE INDEX IF NOT EXISTS idx_product_images_embedding
                    ON product_images USING hnsw (embedding {_vector_opclass()})
                    WHERE embedding IS NOT NULL
                    """
                )
    finally:
        await close_database()

    print(
        json.dumps(
            {
                "dry_run": False,
                "embedding_model": settings.embedding_model,
                "updated": updated,
                "failed": len(failures),
                "failures": failures[:20],
            },
            ensure_ascii=False,
            indent=2,
            default=str,
        )
    )


if __name__ == "__main__":
    asyncio.run(main())
