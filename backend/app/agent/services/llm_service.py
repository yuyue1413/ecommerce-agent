import json
import logging
import asyncio
from typing import AsyncIterator, Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class LLMUnavailableError(RuntimeError):
    pass


class LLMClient(Protocol):
    async def stream_chat(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        pass

    async def complete_json(self, messages: list[dict[str, str]]) -> dict:
        pass


class OpenAICompatibleLLMClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.provider = settings.llm_provider.lower().strip()
        self.base_url = _resolve_base_url()
        self.api_key = _resolve_api_key()
        self.model = settings.llm_model.strip()
        self.temperature = settings.llm_temperature
        self.timeout_seconds = settings.llm_timeout_seconds
        self._client: httpx.AsyncClient | None = None
        self._client_loop: asyncio.AbstractEventLoop | None = None
        self._json_response_format_supported: bool | None = None

    async def stream_chat(self, messages: list[dict[str, str]]) -> AsyncIterator[str]:
        if not self.model:
            raise LLMUnavailableError("LLM_MODEL is not configured")
        if not self.api_key:
            raise LLMUnavailableError("LLM_API_KEY is not configured")
        if not self.base_url:
            raise LLMUnavailableError("LLM_BASE_URL is not configured")

        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "stream": True,
        }

        try:
            client = self._http_client()
            async with client.stream("POST", endpoint, headers=headers, json=payload) as response:
                if response.status_code >= 400:
                    body = await response.aread()
                    logger.warning(
                        "LLM stream request failed: provider=%s status=%s body=%s",
                        self.provider,
                        response.status_code,
                        body[:500].decode("utf-8", errors="ignore"),
                    )
                    raise LLMUnavailableError("LLM service request failed")

                async for line in response.aiter_lines():
                    delta = _parse_stream_delta(line)
                    if delta is None:
                        continue
                    if delta == "[DONE]":
                        break
                    yield delta
        except httpx.HTTPError as exc:
            logger.warning("LLM stream request error: provider=%s error=%s", self.provider, exc)
            raise LLMUnavailableError("LLM service request failed") from exc

    async def complete_json(self, messages: list[dict[str, str]]) -> dict:
        if not self.model:
            raise LLMUnavailableError("LLM_MODEL is not configured")
        if not self.api_key:
            raise LLMUnavailableError("LLM_API_KEY is not configured")
        if not self.base_url:
            raise LLMUnavailableError("LLM_BASE_URL is not configured")

        endpoint = f"{self.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "stream": False,
        }
        use_response_format = self._json_response_format_supported is not False
        if use_response_format:
            payload["response_format"] = {"type": "json_object"}

        try:
            client = self._http_client()
            response = await client.post(endpoint, headers=headers, json=payload)
            if response.status_code >= 400:
                if use_response_format and _json_mode_unsupported(response.text):
                    self._json_response_format_supported = False
                    fallback_payload = dict(payload)
                    fallback_payload.pop("response_format", None)
                    response = await client.post(endpoint, headers=headers, json=fallback_payload)
                if response.status_code >= 400:
                    logger.warning(
                        "LLM JSON request failed: provider=%s status=%s body=%s",
                        self.provider,
                        response.status_code,
                        response.text[:500],
                    )
                    raise LLMUnavailableError("LLM service request failed")
            elif use_response_format:
                self._json_response_format_supported = True
            content = _parse_non_stream_content(response.json())
            return json.loads(_extract_json_object(content))
        except (httpx.HTTPError, json.JSONDecodeError, KeyError, TypeError) as exc:
            logger.warning("LLM JSON request error: provider=%s error=%s", self.provider, exc)
            raise LLMUnavailableError("LLM service request failed") from exc

    def _http_client(self) -> httpx.AsyncClient:
        loop = asyncio.get_running_loop()
        if self._client is None or self._client.is_closed or self._client_loop is not loop:
            self._client = httpx.AsyncClient(timeout=httpx.Timeout(float(self.timeout_seconds)))
            self._client_loop = loop
        return self._client


_cached_client: LLMClient | None = None
_cached_client_signature: tuple[str, str, str, str, float, float] | None = None


def get_llm_client() -> LLMClient:
    global _cached_client, _cached_client_signature
    settings = get_settings()
    signature = (
        settings.llm_provider.lower().strip(),
        _resolve_base_url(),
        _resolve_api_key(),
        settings.llm_model.strip(),
        float(settings.llm_temperature),
        float(settings.llm_timeout_seconds),
    )
    if _cached_client is None or _cached_client_signature != signature:
        _cached_client = OpenAICompatibleLLMClient()
        _cached_client_signature = signature
    return _cached_client


def _resolve_base_url() -> str:
    settings = get_settings()
    configured = settings.llm_base_url.strip()
    if configured:
        return configured
    provider = settings.llm_provider.lower().strip()
    if provider == "openai":
        return "https://api.openai.com/v1"
    if provider == "siliconflow":
        return settings.siliconflow_base_url
    return ""


def _resolve_api_key() -> str:
    settings = get_settings()
    configured = settings.llm_api_key.strip()
    if configured:
        return configured
    if settings.llm_provider.lower().strip() == "siliconflow":
        return settings.siliconflow_api_key
    return ""


def _parse_stream_delta(line: str) -> str | None:
    if not line.startswith("data:"):
        return None

    data = line.removeprefix("data:").strip()
    if not data:
        return None
    if data == "[DONE]":
        return "[DONE]"

    try:
        payload = json.loads(data)
    except json.JSONDecodeError:
        return None

    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return None
    delta = choices[0].get("delta") or {}
    content = delta.get("content")
    return content if isinstance(content, str) and content else None


def _parse_non_stream_content(payload: dict) -> str:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise KeyError("choices")
    message = choices[0].get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise KeyError("message.content")
    return content.strip()


def _json_mode_unsupported(body: str) -> bool:
    normalized = body.lower()
    return "response_format" in normalized and ("not valid" in normalized or "not supported" in normalized)


def _extract_json_object(content: str) -> str:
    stripped = content.strip()
    if stripped.startswith("```"):
        stripped = stripped.strip("`").strip()
        if stripped.lower().startswith("json"):
            stripped = stripped[4:].strip()
    start = stripped.find("{")
    end = stripped.rfind("}")
    if start >= 0 and end > start:
        return stripped[start : end + 1]
    return stripped
