import asyncio
from collections import OrderedDict
import logging
from typing import Any, Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmbeddingUnavailableError(RuntimeError):
    pass


class EmbeddingClient(Protocol):
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        pass


class OpenAICompatibleEmbeddingClient:
    def __init__(self) -> None:
        self._client: httpx.AsyncClient | None = None

    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        settings = get_settings()
        api_key = _embedding_api_key()
        base_url = _embedding_base_url()
        if not api_key:
            raise EmbeddingUnavailableError("Embedding API key is not configured")
        if not base_url:
            raise EmbeddingUnavailableError("Embedding base URL is not configured")

        endpoint = _embedding_endpoint(base_url)
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        embeddings: list[list[float]] = []

        client = self._http_client()
        batch_size = 1 if _uses_multimodal_embeddings() else settings.embedding_batch_size
        for start in range(0, len(texts), batch_size):
            batch = texts[start : start + batch_size]
            try:
                response = await client.post(
                    endpoint,
                    headers=headers,
                    json=_embedding_payload(batch),
                )
            except httpx.HTTPError as exc:
                logger.warning("Embedding request error provider=%s error=%s", settings.embedding_provider, exc)
                raise EmbeddingUnavailableError("Embedding service request failed") from exc

            if response.status_code >= 400:
                error_message = _extract_error_message(response)
                logger.warning(
                    "Embedding request failed provider=%s status=%s body=%s",
                    settings.embedding_provider,
                    response.status_code,
                    response.text[:500],
                )
                raise EmbeddingUnavailableError(error_message)

            try:
                payload = response.json()
            except ValueError as exc:
                raise EmbeddingUnavailableError("Embedding service returned invalid JSON") from exc

            batch_embeddings = _extract_embeddings(payload)
            for embedding in batch_embeddings:
                if len(embedding) != settings.embedding_dimensions:
                    raise EmbeddingUnavailableError(
                        f"Embedding dimension mismatch: expected {settings.embedding_dimensions}, got {len(embedding)}"
                    )
            embeddings.extend(batch_embeddings)

        if len(embeddings) != len(texts):
            raise EmbeddingUnavailableError("Embedding service returned incomplete data")
        return embeddings

    async def embed_multimodal_query(self, *, text: str, image_urls: list[str]) -> list[float]:
        settings = get_settings()
        if not _uses_multimodal_embeddings():
            return (await self.embed_texts([text]))[0]

        api_key = _embedding_api_key()
        base_url = _embedding_base_url()
        if not api_key:
            raise EmbeddingUnavailableError("Embedding API key is not configured")
        if not base_url:
            raise EmbeddingUnavailableError("Embedding base URL is not configured")

        try:
            response = await self._http_client().post(
                _embedding_endpoint(base_url),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                json=_multimodal_query_payload(text=text, image_urls=image_urls),
            )
        except httpx.HTTPError as exc:
            logger.warning("Multimodal embedding request error provider=%s error=%s", settings.embedding_provider, exc)
            raise EmbeddingUnavailableError("Embedding service request failed") from exc

        if response.status_code >= 400:
            error_message = _extract_error_message(response)
            logger.warning(
                "Multimodal embedding request failed provider=%s status=%s body=%s",
                settings.embedding_provider,
                response.status_code,
                response.text[:500],
            )
            raise EmbeddingUnavailableError(error_message)

        try:
            payload = response.json()
        except ValueError as exc:
            raise EmbeddingUnavailableError("Embedding service returned invalid JSON") from exc

        embedding = _extract_embeddings(payload)[0]
        if len(embedding) != settings.embedding_dimensions:
            raise EmbeddingUnavailableError(
                f"Embedding dimension mismatch: expected {settings.embedding_dimensions}, got {len(embedding)}"
            )
        return embedding

    def _http_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(60.0))
        return self._client

    async def aclose(self) -> None:
        if self._client is None:
            return
        await self._client.aclose()
        self._client = None


_embedding_client: EmbeddingClient | None = None
_QUERY_EMBEDDING_CACHE_SIZE = 256
_query_embedding_cache: OrderedDict[tuple[Any, ...], list[float]] = OrderedDict()
_query_embedding_inflight: dict[tuple[Any, ...], asyncio.Task[list[float]]] = {}


def get_embedding_client() -> EmbeddingClient:
    global _embedding_client
    if _embedding_client is None:
        _embedding_client = OpenAICompatibleEmbeddingClient()
    return _embedding_client


async def close_embedding_client() -> None:
    global _embedding_client
    client = _embedding_client
    _embedding_client = None
    close = getattr(client, "aclose", None)
    if close is not None:
        await close()


async def embed_texts(texts: list[str]) -> list[list[float]]:
    return await get_embedding_client().embed_texts(texts)


async def embed_query(query: str) -> list[float]:
    text = str(query)
    cache_key = _query_embedding_cache_key(text)
    cached = _get_cached_query_embedding(cache_key)
    if cached is not None:
        return cached

    task = _query_embedding_inflight.get(cache_key)
    if task is None:
        task = asyncio.create_task(_embed_and_cache_query(cache_key, text))
        _query_embedding_inflight[cache_key] = task
        task.add_done_callback(lambda done_task, key=cache_key: _finish_query_embedding_task(key, done_task))

    return list(await asyncio.shield(task))


async def embed_multimodal_query(*, text: str, image_urls: list[str]) -> list[float]:
    clean_text = str(text or "").strip()
    clean_image_urls = _valid_image_urls(image_urls)
    if not clean_image_urls:
        return await embed_query(clean_text)

    cache_key = _query_embedding_cache_key(("multimodal", clean_text, tuple(clean_image_urls)))
    cached = _get_cached_query_embedding(cache_key)
    if cached is not None:
        return cached

    task = _query_embedding_inflight.get(cache_key)
    if task is None:
        task = asyncio.create_task(_embed_and_cache_multimodal_query(cache_key, clean_text, clean_image_urls))
        _query_embedding_inflight[cache_key] = task
        task.add_done_callback(lambda done_task, key=cache_key: _finish_query_embedding_task(key, done_task))

    return list(await asyncio.shield(task))


def clear_query_embedding_cache() -> None:
    _query_embedding_cache.clear()
    _query_embedding_inflight.clear()


async def _embed_and_cache_query(cache_key: tuple[Any, ...], query: str) -> list[float]:
    embeddings = await embed_texts([query])
    embedding = list(embeddings[0])
    _store_query_embedding(cache_key, embedding)
    return embedding


async def _embed_and_cache_multimodal_query(
    cache_key: tuple[Any, ...],
    text: str,
    image_urls: list[str],
) -> list[float]:
    client = get_embedding_client()
    embed_multimodal = getattr(client, "embed_multimodal_query", None)
    if embed_multimodal is None:
        embedding = await embed_query(text)
    else:
        embedding = list(await embed_multimodal(text=text, image_urls=image_urls))
    _store_query_embedding(cache_key, embedding)
    return embedding


def _query_embedding_cache_key(query: str) -> tuple[Any, ...]:
    settings = get_settings()
    return (
        settings.embedding_provider,
        _embedding_base_url(),
        settings.embedding_model,
        settings.embedding_dimensions,
        settings.embedding_input_type,
        query,
    )


def _get_cached_query_embedding(cache_key: tuple[Any, ...]) -> list[float] | None:
    cached = _query_embedding_cache.get(cache_key)
    if cached is None:
        return None
    _query_embedding_cache.move_to_end(cache_key)
    return list(cached)


def _store_query_embedding(cache_key: tuple[Any, ...], embedding: list[float]) -> None:
    _query_embedding_cache[cache_key] = list(embedding)
    _query_embedding_cache.move_to_end(cache_key)
    while len(_query_embedding_cache) > _QUERY_EMBEDDING_CACHE_SIZE:
        _query_embedding_cache.popitem(last=False)


def _finish_query_embedding_task(cache_key: tuple[Any, ...], task: asyncio.Task[list[float]]) -> None:
    if _query_embedding_inflight.get(cache_key) is task:
        _query_embedding_inflight.pop(cache_key, None)
    try:
        task.exception()
    except asyncio.CancelledError:
        return
    except Exception:
        return


def _embedding_api_key() -> str:
    settings = get_settings()
    if settings.embedding_api_key:
        return settings.embedding_api_key
    provider = settings.embedding_provider.lower()
    if provider == "siliconflow":
        return settings.siliconflow_api_key
    return ""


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


def _embedding_endpoint(base_url: str) -> str:
    path = "embeddings/multimodal" if _uses_multimodal_embeddings() else "embeddings"
    return f"{base_url.rstrip('/')}/{path}"


def _embedding_payload(texts: list[str]) -> dict[str, Any]:
    settings = get_settings()
    if _uses_multimodal_embeddings():
        return {
            "model": settings.embedding_model,
            "encoding_format": "float",
            "dimensions": settings.embedding_dimensions,
            "input": [{"type": "text", "text": text} for text in texts],
        }
    return {"model": settings.embedding_model, "input": texts}


def _multimodal_query_payload(*, text: str, image_urls: list[str]) -> dict[str, Any]:
    settings = get_settings()
    input_items: list[dict[str, Any]] = []
    if text:
        input_items.append({"type": "text", "text": text})
    input_items.extend({"type": "image_url", "image_url": {"url": url}} for url in image_urls)
    return {
        "model": settings.embedding_model,
        "encoding_format": "float",
        "dimensions": settings.embedding_dimensions,
        "input": input_items or [{"type": "text", "text": ""}],
    }


def _uses_multimodal_embeddings() -> bool:
    settings = get_settings()
    input_type = settings.embedding_input_type.lower()
    model = settings.embedding_model.lower()
    return input_type == "multimodal" or "embedding-vision" in model


def _valid_image_urls(values: list[str]) -> list[str]:
    result: list[str] = []
    for value in values or []:
        url = str(value or "").strip()
        if not url or url in result:
            continue
        if url.startswith(("http://", "https://", "data:image/")):
            result.append(url)
    return result[:3]


def _extract_embedding(item: Any) -> list[float]:
    if not isinstance(item, dict) or not isinstance(item.get("embedding"), list):
        raise EmbeddingUnavailableError("Embedding service returned invalid embedding")
    embedding = item["embedding"]
    if embedding and isinstance(embedding[0], list):
        embedding = embedding[0]
    return [float(value) for value in embedding]


def _extract_embeddings(payload: dict[str, Any]) -> list[list[float]]:
    data = payload.get("data")
    if isinstance(data, list):
        return [_extract_embedding(item) for item in data]
    if isinstance(data, dict):
        return [_extract_embedding(data)]
    raise EmbeddingUnavailableError("Embedding service returned invalid data")


def _extract_error_message(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return f"Embedding service request failed with status {response.status_code}"

    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        code = error.get("code") or error.get("type") or "UNKNOWN"
        message = error.get("message") or "Embedding service request failed"
        return f"{code}: {message}"
    return f"Embedding service request failed with status {response.status_code}"
