from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.modules.ops.health_schemas import HealthResponse
from app.modules.ops.health_service import get_health

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check():
    health = await get_health()
    if health.database != "ok":
        return JSONResponse(status_code=503, content=health.model_dump())
    return health
