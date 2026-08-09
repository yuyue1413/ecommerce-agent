from __future__ import annotations

import argparse
import asyncio
import json
import sys
import traceback
from pathlib import Path
from time import perf_counter
from typing import Any


# Allow running this script directly from the project root or backend/scripts.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_ROOT / ".env")
except Exception:
    pass


from app.core.config import get_settings  # noqa: E402
from app.modules.search.embedding_service import (  # noqa: E402
    EmbeddingUnavailableError,
    clear_query_embedding_cache,
    close_embedding_client,
    embed_multimodal_query,
    embed_query,
    embed_texts,
    get_embedding_client,
)


def _mask_secret(value: str) -> str:
    if not value:
        return "<missing>"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _embedding_base_url() -> str:
    settings = get_settings()
    if settings.embedding_base_url:
        return settings.embedding_base_url
    provider = settings.embedding_provider.lower()
    if provider == "siliconflow":
        return settings.siliconflow_base_url
    if provider == "openai":
        return "https://api.openai.com/v1"
    if provider in {"ark", "doubao", "volcengine"}:
        return "https://ark.cn-beijing.volces.com/api/v3"
    return ""


def _embedding_api_key() -> str:
    settings = get_settings()
    if settings.embedding_api_key:
        return settings.embedding_api_key
    if settings.embedding_provider.lower() == "siliconflow":
        return settings.siliconflow_api_key
    return ""


def _uses_multimodal_embeddings() -> bool:
    settings = get_settings()
    input_type = settings.embedding_input_type.lower()
    model = settings.embedding_model.lower()
    return input_type == "multimodal" or "embedding-vision" in model


def _embedding_endpoint() -> str:
    path = "embeddings/multimodal" if _uses_multimodal_embeddings() else "embeddings"
    return f"{_embedding_base_url().rstrip('/')}/{path}" if _embedding_base_url() else "<missing>"


def _client_config() -> dict[str, Any]:
    settings = get_settings()
    return {
        "provider": settings.embedding_provider,
        "base_url": _embedding_base_url() or "<missing>",
        "endpoint": _embedding_endpoint(),
        "model": settings.embedding_model or "<missing>",
        "api_key": _mask_secret(_embedding_api_key()),
        "dimensions": settings.embedding_dimensions,
        "vector_type": settings.embedding_vector_type,
        "input_type": settings.embedding_input_type,
        "batch_size": settings.embedding_batch_size,
        "client": get_embedding_client().__class__.__name__,
    }


def _embedding_summary(vector: list[float]) -> dict[str, Any]:
    head = [round(float(value), 6) for value in vector[:5]]
    return {
        "dimension": len(vector),
        "head": head,
        "norm_sample": round(sum(abs(float(value)) for value in vector[:20]), 6),
    }


def _validate_dimension(vector: list[float]) -> bool:
    expected = int(get_settings().embedding_dimensions)
    actual = len(vector)
    if actual != expected:
        print(f"[FAIL] Embedding dimension mismatch: expected {expected}, got {actual}")
        return False
    print(f"[OK] Embedding dimension matches EMBEDDING_DIMENSIONS={expected}.")
    return True


async def _check_embed_texts(texts: list[str]) -> bool:
    print("\n[2] Calling embed_texts(...) through configured embedding client")
    print(json.dumps({"texts": texts}, ensure_ascii=False, indent=2))
    started = perf_counter()
    try:
        vectors = await embed_texts(texts)
    except EmbeddingUnavailableError as exc:
        print(f"[FAIL] EmbeddingUnavailableError: {exc}")
        return False
    except Exception as exc:  # noqa: BLE001 - diagnostic script should show the real failure.
        print(f"[FAIL] Unexpected error: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return False

    latency_ms = round((perf_counter() - started) * 1000)
    print(f"[OK] embed_texts returned {len(vectors)} vector(s) in {latency_ms} ms:")
    print(json.dumps([_embedding_summary(vector) for vector in vectors], ensure_ascii=False, indent=2))

    if len(vectors) != len(texts):
        print(f"[FAIL] Expected {len(texts)} vector(s), got {len(vectors)}.")
        return False
    return all(_validate_dimension(vector) for vector in vectors)


async def _check_embed_query(text: str) -> bool:
    print("\n[3] Calling embed_query(...) used by RAG search")
    print(f"    query: {text}")
    clear_query_embedding_cache()

    started = perf_counter()
    try:
        first_vector = await embed_query(text)
    except EmbeddingUnavailableError as exc:
        print(f"[FAIL] EmbeddingUnavailableError: {exc}")
        return False
    except Exception as exc:  # noqa: BLE001 - diagnostic script should show the real failure.
        print(f"[FAIL] Unexpected error: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return False

    first_latency_ms = round((perf_counter() - started) * 1000)
    print(f"[OK] first embed_query returned in {first_latency_ms} ms:")
    print(json.dumps(_embedding_summary(first_vector), ensure_ascii=False, indent=2))
    dimension_ok = _validate_dimension(first_vector)

    started = perf_counter()
    try:
        cached_vector = await embed_query(text)
    except Exception as exc:  # noqa: BLE001 - cache path should not fail after first success.
        print(f"[FAIL] Cached embed_query path failed: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return False

    cached_latency_ms = round((perf_counter() - started) * 1000)
    same_vector = cached_vector == first_vector
    print(f"[OK] second embed_query returned in {cached_latency_ms} ms; cache_same_vector={same_vector}")
    if not same_vector:
        print("[FAIL] Cached query embedding differs from the first embedding.")
        return False
    return dimension_ok


async def _check_multimodal(text: str, image_url: str | None) -> bool:
    print("\n[4] Calling embed_multimodal_query(...)")
    if not image_url:
        print("[SKIP] No --image-url provided. Text-only embedding checks already covered the configured endpoint.")
        return True
    print(json.dumps({"text": text, "image_url": image_url}, ensure_ascii=False, indent=2))

    started = perf_counter()
    try:
        vector = await embed_multimodal_query(text=text, image_urls=[image_url])
    except EmbeddingUnavailableError as exc:
        print(f"[FAIL] EmbeddingUnavailableError: {exc}")
        return False
    except Exception as exc:  # noqa: BLE001 - diagnostic script should show the real failure.
        print(f"[FAIL] Unexpected error: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return False

    latency_ms = round((perf_counter() - started) * 1000)
    print(f"[OK] embed_multimodal_query returned in {latency_ms} ms:")
    print(json.dumps(_embedding_summary(vector), ensure_ascii=False, indent=2))
    return _validate_dimension(vector)


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check whether the configured Embedding service used by RAG is available."
    )
    parser.add_argument(
        "--text",
        default="通勤抗皱衬衫",
        help="Text used for the single query embedding check.",
    )
    parser.add_argument(
        "--batch-text",
        action="append",
        help="Additional text for the embed_texts batch check. Repeat this flag for multiple texts.",
    )
    parser.add_argument(
        "--image-url",
        help="Optional image URL/data URL used to exercise multimodal embedding.",
    )
    parser.add_argument(
        "--skip-multimodal",
        action="store_true",
        help="Skip embed_multimodal_query even when --image-url is provided.",
    )
    args = parser.parse_args()

    texts = [args.text, *(args.batch_text or [])]
    print("[1] Embedding config:")
    print(json.dumps(_client_config(), ensure_ascii=False, indent=2))

    embed_texts_ok = await _check_embed_texts(texts)
    embed_query_ok = await _check_embed_query(args.text) if embed_texts_ok else False
    multimodal_ok = True
    if not args.skip_multimodal:
        multimodal_ok = await _check_multimodal(args.text, args.image_url)

    await close_embedding_client()

    print("\n[5] Summary:")
    print(f"    embed_texts: {'PASS' if embed_texts_ok else 'FAIL'}")
    print(f"    embed_query_rag_path: {'PASS' if embed_query_ok else 'FAIL'}")
    if not args.skip_multimodal:
        print(f"    embed_multimodal_query: {'PASS' if multimodal_ok else 'FAIL'}")

    raise SystemExit(0 if embed_texts_ok and embed_query_ok and multimodal_ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
