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
from app.core.database import close_database  # noqa: E402
from app.modules.search.embedding_service import embed_multimodal_query  # noqa: E402
from app.modules.search.rag_repository import (  # noqa: E402
    product_image_embedding_diagnostics,
    search_product_images_by_embedding,
)


async def main() -> None:
    parser = argparse.ArgumentParser(description="Check cloud PostgreSQL product_images embedding coverage and recall.")
    parser.add_argument(
        "--image-url", default="", help="Optional image URL or data URL used for a top-k image recall smoke test."
    )
    parser.add_argument("--text", default="", help="Optional text sent with --image-url to multimodal embedding.")
    parser.add_argument("--top-k", type=int, default=5, help="Top-k for optional image recall smoke test.")
    args = parser.parse_args()

    settings = get_settings()
    output: dict[str, Any] = {
        "embedding_config": {
            "provider": settings.embedding_provider,
            "model": settings.embedding_model,
            "dimensions": settings.embedding_dimensions,
            "vector_type": settings.embedding_vector_type,
            "input_type": settings.embedding_input_type,
        }
    }

    try:
        output["product_images"] = await product_image_embedding_diagnostics()
        if args.image_url:
            query_embedding = await embed_multimodal_query(text=args.text, image_urls=[args.image_url])
            rows = await search_product_images_by_embedding(
                query_embedding=query_embedding,
                top_k=max(1, min(args.top_k, 20)),
                product_ids=None,
                category=None,
                subcategory=None,
                min_price=None,
                max_price=None,
                brand=None,
                attributes=None,
                excluded_terms=[],
            )
            output["smoke_recall"] = {
                "image_embedding_dimension": len(query_embedding),
                "raw_hits": len(rows),
                "top_products": [
                    {
                        "id": row.get("id"),
                        "name": row.get("name"),
                        "category": row.get("category"),
                        "subcategory": row.get("sub_category"),
                        "distance": row.get("distance"),
                        "matched_image_url": row.get("matched_image_url"),
                    }
                    for row in rows[: args.top_k]
                ],
            }
    finally:
        await close_database()

    print(json.dumps(output, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    asyncio.run(main())
