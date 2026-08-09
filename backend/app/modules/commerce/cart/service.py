from uuid import UUID

from fastapi import HTTPException

from app.modules.commerce.cart.repository import (
    delete_cart_item_by_id,
    fetch_cart_items,
    update_cart_item_quantity,
    upsert_cart_item,
)
from app.core.errors import DatabaseUnavailableError
from app.modules.commerce.cart.schemas import AddCartItemRequest, CartItem, CartResponse
from app.modules.catalog.product_service import product_image_url


async def add_cart_item(*, base_url: str, user_id: str, request: AddCartItemRequest) -> CartResponse:
    try:
        await upsert_cart_item(
            user_id=UUID(user_id),
            product_id=request.product_id,
            sku_id=request.sku_id,
            quantity=request.quantity,
        )
    except ValueError as exc:
        code = str(exc)
        if code == "PRODUCT_NOT_FOUND":
            raise HTTPException(status_code=404, detail={"code": code, "message": "Product not found"}) from exc
        if code == "SKU_NOT_FOUND":
            raise HTTPException(status_code=404, detail={"code": code, "message": "SKU not found"}) from exc
        raise
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    return await list_cart_items(base_url=base_url, user_id=user_id)


async def list_cart_items(*, base_url: str, user_id: str) -> CartResponse:
    try:
        rows = await fetch_cart_items(UUID(user_id))
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    items = [
        CartItem(
            id=str(row["id"]),
            product_id=row["product_id"],
            sku_id=row.get("sku_id"),
            name=row["name"],
            price=float(row["price"]),
            image_url=product_image_url(base_url, {"id": row["product_id"], "image_url": row.get("image_url")}),
            quantity=int(row["quantity"]),
        )
        for row in rows
    ]
    total_amount = sum(item.price * item.quantity for item in items)
    return CartResponse(
        items=items, total_quantity=sum(item.quantity for item in items), total_amount=round(total_amount, 2)
    )


async def update_cart_item(*, base_url: str, user_id: str, item_id: str, quantity: int) -> CartResponse:
    try:
        updated = await update_cart_item_quantity(user_id=UUID(user_id), item_id=UUID(item_id), quantity=quantity)
    except ValueError as exc:
        raise HTTPException(
            status_code=404, detail={"code": "CART_ITEM_NOT_FOUND", "message": "Cart item not found"}
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    if not updated:
        raise HTTPException(status_code=404, detail={"code": "CART_ITEM_NOT_FOUND", "message": "Cart item not found"})
    return await list_cart_items(base_url=base_url, user_id=user_id)


async def delete_cart_item(*, base_url: str, user_id: str, item_id: str) -> CartResponse:
    try:
        deleted = await delete_cart_item_by_id(user_id=UUID(user_id), item_id=UUID(item_id))
    except ValueError as exc:
        raise HTTPException(
            status_code=404, detail={"code": "CART_ITEM_NOT_FOUND", "message": "Cart item not found"}
        ) from exc
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    if not deleted:
        raise HTTPException(status_code=404, detail={"code": "CART_ITEM_NOT_FOUND", "message": "Cart item not found"})
    return await list_cart_items(base_url=base_url, user_id=user_id)
