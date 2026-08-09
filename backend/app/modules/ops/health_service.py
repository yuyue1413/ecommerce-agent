from app.core.config import get_settings
from app.core.database import check_database
from app.modules.ops.health_schemas import HealthResponse


async def get_health() -> HealthResponse:
    settings = get_settings()
    database_ok = await check_database()
    return HealthResponse(
        status="ok" if database_ok else "error",
        service=settings.app_name,
        database="ok" if database_ok else "unavailable",
    )
