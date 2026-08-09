import json
from typing import Any
from uuid import UUID

from fastapi import HTTPException

from app.modules.commerce.order_repository import (
    create_address_for_user,
    create_order_from_cart,
    delete_address_for_user,
    fetch_order_for_user,
    list_addresses_for_user,
    list_orders_for_user,
    update_address_for_user,
)
from app.core.errors import DatabaseUnavailableError
from app.modules.commerce.order_schemas import (
    AddressListResponse,
    AddressRequest,
    CreateOrderRequest,
    OrderDetail,
    OrderItem,
    OrderListResponse,
    UserAddress,
)
from app.modules.commerce.address_region_service import resolve_address_region_path


async def list_addresses(user_id: str) -> AddressListResponse:
    try:
        rows = await list_addresses_for_user(UUID(user_id))
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    return AddressListResponse(items=[_address(row) for row in rows])


async def create_address(*, user_id: str, request: AddressRequest) -> UserAddress:
    data = await _address_data(request)
    try:
        row = await create_address_for_user(user_id=UUID(user_id), data=data)
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    return _address(row)


async def update_address(*, user_id: str, address_id: str, request: AddressRequest) -> UserAddress:
    data = await _address_data(request)
    try:
        row = await update_address_for_user(user_id=UUID(user_id), address_id=UUID(address_id), data=data)
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "ADDRESS_NOT_FOUND", "message": "Address not found"})
    return _address(row)


async def delete_address(*, user_id: str, address_id: str) -> None:
    try:
        deleted = await delete_address_for_user(user_id=UUID(user_id), address_id=UUID(address_id))
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    if not deleted:
        raise HTTPException(status_code=404, detail={"code": "ADDRESS_NOT_FOUND", "message": "Address not found"})


async def create_order(*, user_id: str, request: CreateOrderRequest) -> OrderDetail:
    try:
        row = await create_order_from_cart(
            user_id=UUID(user_id),
            address_id=UUID(request.address_id),
            clear_cart=request.clear_cart,
        )
    except ValueError as exc:
        code = str(exc)
        if code == "ADDRESS_NOT_FOUND":
            raise HTTPException(status_code=404, detail={"code": code, "message": "Address not found"}) from exc
        if code == "CART_EMPTY":
            raise HTTPException(status_code=400, detail={"code": code, "message": "Cart is empty"}) from exc
        raise
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    return _order(row)


async def list_orders(user_id: str) -> OrderListResponse:
    try:
        rows = await list_orders_for_user(UUID(user_id))
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    return OrderListResponse(items=[_order(row) for row in rows])


async def get_order(*, user_id: str, order_id: str) -> OrderDetail:
    try:
        row = await fetch_order_for_user(user_id=UUID(user_id), order_id=UUID(order_id))
    except DatabaseUnavailableError as exc:
        raise _database_error(exc)
    if row is None:
        raise HTTPException(status_code=404, detail={"code": "ORDER_NOT_FOUND", "message": "Order not found"})
    return _order(row)


def _address(row: dict) -> UserAddress:
    return UserAddress(
        id=str(row["id"]),
        receiver_name=row["receiver_name"],
        phone=row["phone"],
        province_code=row["province_code"],
        province=row["province"],
        city_code=row["city_code"],
        city=row["city"],
        district_code=row["district_code"],
        district=row["district"],
        street_code=row["street_code"],
        street=row["street"],
        detail=row["detail"],
        is_default=bool(row["is_default"]),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _order(row: dict) -> OrderDetail:
    return OrderDetail(
        id=str(row["id"]),
        status=row["status"],
        total_quantity=int(row["total_quantity"]),
        total_amount=float(row["total_amount"]),
        address=_address_snapshot(row.get("address_snapshot")),
        items=[
            OrderItem(
                id=str(item["id"]),
                product_id=item["product_id"],
                product_name=item["product_name"],
                image_url=item.get("image_url"),
                unit_price=float(item["unit_price"]),
                quantity=int(item["quantity"]),
                line_amount=float(item["line_amount"]),
            )
            for item in row.get("items") or []
        ],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _address_snapshot(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, dict):
        return value
    if isinstance(value, str):
        try:
            decoded = json.loads(value)
        except json.JSONDecodeError:
            return {}
        return decoded if isinstance(decoded, dict) else {}
    try:
        return dict(value)
    except (TypeError, ValueError):
        return {}


async def _address_data(request: AddressRequest) -> dict[str, Any]:
    region_path = await resolve_address_region_path(
        province_code=request.province_code,
        city_code=request.city_code,
        district_code=request.district_code,
        street_code=request.street_code,
    )
    return {
        "receiver_name": request.receiver_name,
        "phone": request.phone,
        **region_path,
        "detail": request.detail,
        "is_default": request.is_default,
    }


def _database_error(exc: Exception) -> HTTPException:
    return HTTPException(status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"})
