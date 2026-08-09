from pydantic import BaseModel, Field


class AddCartItemRequest(BaseModel):
    product_id: str = Field(min_length=1)
    sku_id: str | None = None
    quantity: int = Field(default=1, ge=1, le=999)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=999)


class CartItem(BaseModel):
    id: str
    product_id: str
    sku_id: str | None = None
    name: str
    price: float
    image_url: str | None = None
    quantity: int


class CartResponse(BaseModel):
    items: list[CartItem]
    total_quantity: int
    total_amount: float = 0
