from datetime import datetime, timezone
from typing import Any

import httpx
from pydantic import BaseModel, Field

from app.agent.tools.base import BaseTool, ToolContext, ToolResult
from app.core.config import get_settings


class EmptyInput(BaseModel):
    pass


class GetWeatherInput(BaseModel):
    city: str | None = None
    latitude: float | None = None
    longitude: float | None = None


class ExternalContextInput(BaseModel):
    query: str = Field(default="", max_length=500)


class GetTimeTool(BaseTool[EmptyInput]):
    name = "get_time"
    description = "Get current server time."
    input_model = EmptyInput

    async def run(self, context: ToolContext, input_model: EmptyInput) -> ToolResult:
        now = datetime.now(timezone.utc)
        return ToolResult(
            data={
                "iso_utc": now.isoformat(),
                "client_timezone": context.client_context.get("client_timezone"),
            },
            summary="time_loaded",
        )


class GetLocationTool(BaseTool[EmptyInput]):
    name = "get_location"
    description = "Read client supplied location context."
    input_model = EmptyInput

    async def run(self, context: ToolContext, input_model: EmptyInput) -> ToolResult:
        city = context.client_context.get("location_city")
        latitude = context.client_context.get("location_lat")
        longitude = context.client_context.get("location_lng")
        source = "client" if city or latitude is not None or longitude is not None else "none"
        return ToolResult(
            data={"city": city, "latitude": latitude, "longitude": longitude, "source": source},
            summary=f"source={source}",
        )


class GetWeatherTool(BaseTool[GetWeatherInput]):
    name = "get_weather"
    description = "Get weather by city or coordinates. Failure does not block shopping."
    input_model = GetWeatherInput

    def __init__(self, *, fetch_weather_func=None) -> None:
        self._fetch_weather = fetch_weather_func or _fetch_open_meteo_weather

    async def run(self, context: ToolContext, input_model: GetWeatherInput) -> ToolResult:
        city = input_model.city or context.client_context.get("location_city")
        latitude = (
            input_model.latitude if input_model.latitude is not None else context.client_context.get("location_lat")
        )
        longitude = (
            input_model.longitude if input_model.longitude is not None else context.client_context.get("location_lng")
        )
        if not city and (latitude is None or longitude is None):
            return ToolResult(data={"unavailable": True, "reason": "location_missing"}, summary="weather_unavailable")
        try:
            weather = await self._fetch_weather(city=city, latitude=latitude, longitude=longitude)
            return ToolResult(data=weather, summary=str(weather.get("summary") or "weather_loaded"))
        except Exception as exc:
            return ToolResult(data={"unavailable": True, "reason": str(exc)}, summary="weather_unavailable")


class GetExternalContextTool(BaseTool[ExternalContextInput]):
    name = "external_context"
    description = "Load optional external context for weather/location/season understanding only."
    input_model = ExternalContextInput

    def __init__(self, *, search_func=None) -> None:
        self._search = search_func or _fetch_tavily_context

    async def run(self, context: ToolContext, input_model: ExternalContextInput) -> ToolResult:
        settings = get_settings()
        if settings.external_context_provider.lower() != "tavily" or not settings.tavily_api_key:
            return ToolResult(
                data={"unavailable": True, "reason": "provider_disabled"},
                summary="external_context_disabled",
            )
        query = _build_context_query(input_model.query, context.client_context)
        if not query:
            return ToolResult(
                data={"unavailable": True, "reason": "query_missing"}, summary="external_context_unavailable"
            )
        try:
            result = await self._search(query=query)
        except Exception as exc:
            return ToolResult(data={"unavailable": True, "reason": str(exc)}, summary="external_context_unavailable")
        return ToolResult(data=result, summary=result.get("summary") or "external_context_loaded")


async def _fetch_open_meteo_weather(
    *, city: str | None, latitude: float | None, longitude: float | None
) -> dict[str, Any]:
    if latitude is None or longitude is None:
        return {"unavailable": True, "city": city, "reason": "coordinates_missing"}
    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current": "temperature_2m,relative_humidity_2m,weather_code",
    }
    async with httpx.AsyncClient(timeout=3.0) as client:
        response = await client.get(url, params=params)
        response.raise_for_status()
        payload = response.json()
    current = payload.get("current") or {}
    return {
        "city": city,
        "temperature": current.get("temperature_2m"),
        "humidity": current.get("relative_humidity_2m"),
        "weather_code": current.get("weather_code"),
        "summary": f"temperature={current.get('temperature_2m')} humidity={current.get('relative_humidity_2m')}",
    }


async def _fetch_tavily_context(*, query: str) -> dict[str, Any]:
    settings = get_settings()
    url = f"{settings.tavily_base_url.rstrip('/')}/search"
    payload = {
        "api_key": settings.tavily_api_key,
        "query": query,
        "search_depth": "basic",
        "max_results": 3,
        "include_answer": True,
    }
    async with httpx.AsyncClient(timeout=float(settings.tavily_timeout_seconds)) as client:
        response = await client.post(url, json=payload)
        response.raise_for_status()
        data = response.json()
    answer = str(data.get("answer") or "").strip()
    results = data.get("results") or []
    snippets = [str(item.get("content") or "").strip() for item in results if isinstance(item, dict)]
    summary = answer or " ".join(snippets)[:200]
    return {
        "summary": summary[:240],
        "query_boost_terms": _extract_context_terms(summary),
        "source": "tavily",
    }


def _build_context_query(message: str, client_context: dict[str, Any]) -> str:
    city = client_context.get("location_city")
    parts = [str(message or "").strip()]
    if city:
        parts.append(f"{city} 当前天气 季节 穿搭 护肤 建议")
    return " ".join(part for part in parts if part)


def _extract_context_terms(summary: str) -> list[str]:
    terms: list[str] = []
    mapping = {
        "炎热": ["透气", "防晒", "清爽"],
        "高温": ["透气", "防晒", "清爽"],
        "干燥": ["补水", "保湿"],
        "寒冷": ["保暖", "冬季"],
        "下雨": ["防水", "防滑"],
        "紫外线": ["防晒"],
    }
    for marker, values in mapping.items():
        if marker in summary:
            for value in values:
                if value not in terms:
                    terms.append(value)
    return terms
