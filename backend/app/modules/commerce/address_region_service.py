from typing import Any

from fastapi import HTTPException

from app.core.errors import DatabaseUnavailableError
from app.modules.commerce.address_region_repository import fetch_address_regions_by_codes, list_address_regions
from app.modules.commerce.address_region_schemas import AddressRegion, AddressRegionListResponse


REGION_LEVELS = {
    "province_code": "province",
    "city_code": "city",
    "district_code": "district",
    "street_code": "street",
}


async def list_regions(parent_code: str | None) -> AddressRegionListResponse:
    try:
        rows = await list_address_regions(parent_code=parent_code)
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    return AddressRegionListResponse(items=[_region(row) for row in rows])


async def resolve_address_region_path(*, province_code: str, city_code: str, district_code: str, street_code: str) -> dict[str, str]:
    codes_by_key = {
        "province_code": province_code,
        "city_code": city_code,
        "district_code": district_code,
        "street_code": street_code,
    }
    try:
        regions = await fetch_address_regions_by_codes(list(codes_by_key.values()))
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)

    for key, expected_level in REGION_LEVELS.items():
        code = codes_by_key[key]
        region = regions.get(code)
        if region is None or region.get("level") != expected_level or not bool(region.get("is_active")):
            raise HTTPException(
                status_code=400,
                detail={"code": "ADDRESS_REGION_INVALID", "message": f"Invalid {key}"},
            )

    parent_checks = [
        ("city_code", "province_code"),
        ("district_code", "city_code"),
        ("street_code", "district_code"),
    ]
    for child_key, parent_key in parent_checks:
        child = regions[codes_by_key[child_key]]
        if child.get("parent_code") != codes_by_key[parent_key]:
            raise HTTPException(
                status_code=400,
                detail={"code": "ADDRESS_REGION_MISMATCH", "message": "Address region hierarchy mismatch"},
            )

    return {
        "province_code": province_code,
        "province": regions[province_code]["name"],
        "city_code": city_code,
        "city": regions[city_code]["name"],
        "district_code": district_code,
        "district": regions[district_code]["name"],
        "street_code": street_code,
        "street": regions[street_code]["name"],
    }


def _region(row: dict[str, Any]) -> AddressRegion:
    return AddressRegion(
        code=row["code"],
        parent_code=row.get("parent_code"),
        level=row["level"],
        name=row["name"],
        sort_order=int(row.get("sort_order") or 0),
        is_active=bool(row.get("is_active", True)),
        created_at=row.get("created_at"),
        updated_at=row.get("updated_at"),
    )


def _database_error(exc: Exception) -> HTTPException:
    return HTTPException(status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"})
