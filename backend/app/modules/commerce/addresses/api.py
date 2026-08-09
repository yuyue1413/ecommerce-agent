from fastapi import APIRouter, Query

from app.modules.commerce.addresses.schemas import AddressRegionListResponse
from app.modules.commerce.addresses.service import list_regions

router = APIRouter()


@router.get("/address-regions", response_model=AddressRegionListResponse)
async def list_address_regions_api(parent_code: str | None = Query(default=None)) -> AddressRegionListResponse:
    return await list_regions(parent_code=parent_code)
