from fastapi import APIRouter, Depends, Request

from app.modules.users.schemas import UserPublic
from app.modules.commerce.cart.schemas import AddCartItemRequest, CartResponse, UpdateCartItemRequest
from app.modules.users.auth_service import get_current_user
from app.modules.commerce.cart.service import add_cart_item, delete_cart_item, list_cart_items, update_cart_item

router = APIRouter()


@router.get("/items", response_model=CartResponse)
async def list_cart_api(request: Request, current_user: UserPublic = Depends(get_current_user)) -> CartResponse:
    return await list_cart_items(base_url=str(request.base_url).rstrip("/"), user_id=current_user.id)


@router.post("/items", response_model=CartResponse)
async def add_cart_api(
    payload: AddCartItemRequest,
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
) -> CartResponse:
    return await add_cart_item(base_url=str(request.base_url).rstrip("/"), user_id=current_user.id, request=payload)


@router.delete("/items/{item_id}", response_model=CartResponse)
async def delete_cart_api(
    item_id: str,
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
) -> CartResponse:
    return await delete_cart_item(base_url=str(request.base_url).rstrip("/"), user_id=current_user.id, item_id=item_id)


@router.patch("/items/{item_id}", response_model=CartResponse)
async def update_cart_api(
    item_id: str,
    payload: UpdateCartItemRequest,
    request: Request,
    current_user: UserPublic = Depends(get_current_user),
) -> CartResponse:
    return await update_cart_item(
        base_url=str(request.base_url).rstrip("/"),
        user_id=current_user.id,
        item_id=item_id,
        quantity=payload.quantity,
    )
