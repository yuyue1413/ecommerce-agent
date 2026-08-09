from fastapi import APIRouter, HTTPException

from app.core.config import get_settings
from app.agent.schemas.trace import TraceTimelineResponse
from app.agent.services.trace_service import get_trace_timeline

router = APIRouter()


@router.get("/traces/{trace_id}", response_model=TraceTimelineResponse)
async def trace_timeline_api(
    trace_id: str,
) -> TraceTimelineResponse:
    settings = get_settings()
    assert_debug_trace_access(enabled=settings.enable_debug_trace_api)
    return await get_trace_timeline(trace_id)


def assert_debug_trace_access(*, enabled: bool) -> None:
    if not enabled:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Not found"})
