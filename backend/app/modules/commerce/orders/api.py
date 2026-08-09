from fastapi import APIRouter, Depends

from app.modules.users.schemas import UserPublic
from app.modules.commerce.orders.schemas import (
    AddressListResponse,
    AddressRequest,
    CreateOrderRequest,
    OrderDetail,
    OrderListResponse,
    UserAddress,
)
from app.modules.users.auth_service import get_current_user
from app.modules.commerce.orders.service import (
    create_address,
    create_order,
    delete_address,
    get_order,
    list_addresses,
    list_orders,
    update_address,
)

router = APIRouter()


@router.get("/users/me/addresses", response_model=AddressListResponse)
async def list_addresses_api(current_user: UserPublic = Depends(get_current_user)) -> AddressListResponse:
    return await list_addresses(current_user.id)


@router.post("/users/me/addresses", response_model=UserAddress)
async def create_address_api(
    request: AddressRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> UserAddress:
    return await create_address(user_id=current_user.id, request=request)


@router.put("/users/me/addresses/{address_id}", response_model=UserAddress)
async def update_address_api(
    address_id: str,
    request: AddressRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> UserAddress:
    return await update_address(user_id=current_user.id, address_id=address_id, request=request)


@router.delete("/users/me/addresses/{address_id}", status_code=204)
async def delete_address_api(address_id: str, current_user: UserPublic = Depends(get_current_user)) -> None:
    await delete_address(user_id=current_user.id, address_id=address_id)


@router.post("/orders", response_model=OrderDetail)
async def create_order_api(
    request: CreateOrderRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> OrderDetail:
    return await create_order(user_id=current_user.id, request=request)


@router.get("/orders", response_model=OrderListResponse)
async def list_orders_api(current_user: UserPublic = Depends(get_current_user)) -> OrderListResponse:
    return await list_orders(current_user.id)


@router.get("/orders/{order_id}", response_model=OrderDetail)
async def get_order_api(order_id: str, current_user: UserPublic = Depends(get_current_user)) -> OrderDetail:
    return await get_order(user_id=current_user.id, order_id=order_id)
