from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
import httpx
from starlette.responses import StreamingResponse

from app.modules.users.schemas import UserPublic
from app.modules.catalog.product_schemas import ProductDetail, ProductListResponse
from app.modules.catalog.review_schemas import ProductReview, ProductReviewListResponse, ProductReviewUpsertRequest
from app.modules.users.auth_service import get_current_user, get_optional_current_user
from app.modules.catalog.product_service import get_product, get_product_source_image_url, list_products
from app.modules.catalog.review_service import list_reviews_for_product, rate_product

router = APIRouter()


@router.get("", response_model=ProductListResponse)
async def list_product_api(
    request: Request,
    current_user: UserPublic | None = Depends(get_optional_current_user),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    category: str | None = Query(default=None, min_length=1),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
) -> ProductListResponse:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=400, detail={"code": "INVALID_PRICE_RANGE", "message": "min_price cannot exceed max_price"}
        )

    return await list_products(
        base_url=str(request.base_url).rstrip("/"),
        page=page,
        page_size=page_size,
        category=category,
        min_price=min_price,
        max_price=max_price,
        user_id=current_user.id if current_user else None,
    )


@router.get("/{product_id}/image")
async def get_product_image_api(product_id: str):
    source_url = await get_product_source_image_url(product_id)
    if not source_url:
        raise HTTPException(
            status_code=404, detail={"code": "PRODUCT_IMAGE_NOT_FOUND", "message": "Product image not found"}
        )

    if not source_url.startswith("http://") and not source_url.startswith("https://"):
        raise HTTPException(
            status_code=502,
            detail={"code": "PRODUCT_IMAGE_SOURCE_UNSUPPORTED", "message": "Product image source must be a remote URL"},
        )

    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=20.0) as client:
            upstream = await client.get(source_url)
            upstream.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=502,
            detail={
                "code": "PRODUCT_IMAGE_UPSTREAM_ERROR",
                "message": f"Image upstream returned {exc.response.status_code}",
            },
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=502,
            detail={"code": "PRODUCT_IMAGE_UNAVAILABLE", "message": "Product image is unavailable"},
        ) from exc

    content_type = upstream.headers.get("content-type") or "image/jpeg"
    return StreamingResponse(iter([upstream.content]), media_type=content_type)


@router.get("/{product_id}", response_model=ProductDetail)
async def get_product_api(
    request: Request,
    product_id: str,
    current_user: UserPublic | None = Depends(get_optional_current_user),
) -> ProductDetail:
    product = await get_product(
        base_url=str(request.base_url).rstrip("/"),
        product_id=product_id,
        user_id=current_user.id if current_user else None,
    )
    if product is None:
        raise HTTPException(status_code=404, detail={"code": "PRODUCT_NOT_FOUND", "message": "Product not found"})
    return product


@router.get("/{product_id}/reviews", response_model=ProductReviewListResponse)
async def list_product_reviews_api(product_id: str) -> ProductReviewListResponse:
    return await list_reviews_for_product(product_id)


@router.put("/{product_id}/reviews/me", response_model=ProductReview)
async def rate_product_api(
    product_id: str,
    request: ProductReviewUpsertRequest,
    current_user: UserPublic = Depends(get_current_user),
) -> ProductReview:
    nickname = (current_user.nickname or "").strip() or current_user.account
    return await rate_product(user_id=current_user.id, nickname=nickname, product_id=product_id, request=request)
