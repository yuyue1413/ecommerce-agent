from datetime import datetime

from pydantic import BaseModel, Field


class AddressRegion(BaseModel):
    code: str
    parent_code: str | None = None
    level: str
    name: str
    sort_order: int = 0
    is_active: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None


class AddressRegionListResponse(BaseModel):
    items: list[AddressRegion] = Field(default_factory=list)
