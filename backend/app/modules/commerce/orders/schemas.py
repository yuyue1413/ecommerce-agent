from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class AddressRequest(BaseModel):
    receiver_name: str = Field(min_length=1, max_length=80)
    phone: str = Field(pattern=r"^1[3-9][0-9]{9}$")
    province_code: str = Field(min_length=6, max_length=6)
    city_code: str = Field(min_length=6, max_length=6)
    district_code: str = Field(min_length=6, max_length=6)
    street_code: str = Field(min_length=12, max_length=12)
    detail: str = Field(min_length=1, max_length=300)
    is_default: bool = False

    @field_validator(
        "receiver_name", "phone", "province_code", "city_code", "district_code", "street_code", "detail", mode="before"
    )
    @classmethod
    def _strip_string(cls, value: str) -> str:
        return value.strip() if isinstance(value, str) else value


class UserAddress(BaseModel):
    id: str
    receiver_name: str
    phone: str
    province_code: str
    province: str
    city_code: str
    city: str
    district_code: str
    district: str
    street_code: str
    street: str
    detail: str
    is_default: bool
    created_at: datetime
    updated_at: datetime


class AddressListResponse(BaseModel):
    items: list[UserAddress] = Field(default_factory=list)


class CreateOrderRequest(BaseModel):
    address_id: str
    clear_cart: bool = True


class OrderItem(BaseModel):
    id: str
    product_id: str
    product_name: str
    image_url: str | None = None
    unit_price: float
    quantity: int
    line_amount: float


class OrderDetail(BaseModel):
    id: str
    status: str
    total_quantity: int
    total_amount: float
    address: dict
    items: list[OrderItem] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class OrderListResponse(BaseModel):
    items: list[OrderDetail] = Field(default_factory=list)
