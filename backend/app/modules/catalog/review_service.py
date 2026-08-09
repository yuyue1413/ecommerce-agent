from uuid import UUID

from fastapi import HTTPException

from app.core.errors import DatabaseUnavailableError
from app.modules.catalog.review_repository import list_product_reviews, upsert_product_review
from app.modules.catalog.review_schemas import ProductReview, ProductReviewListResponse, ProductReviewUpsertRequest


async def list_reviews_for_product(product_id: str) -> ProductReviewListResponse:
    try:
        rows = await list_product_reviews(product_id=product_id)
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc
    return ProductReviewListResponse(items=[_review(row) for row in rows])


async def rate_product(
    *, user_id: str, nickname: str, product_id: str, request: ProductReviewUpsertRequest
) -> ProductReview:
    try:
        row = await upsert_product_review(
            user_id=UUID(user_id),
            nickname=nickname,
            product_id=product_id,
            rating=request.rating,
            content=request.content,
        )
    except ValueError as exc:
        if str(exc) == "PRODUCT_NOT_FOUND":
            raise HTTPException(
                status_code=404, detail={"code": "PRODUCT_NOT_FOUND", "message": "Product not found"}
            ) from exc
        raise
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc
    return _review(row)


def _review(row: dict) -> ProductReview:
    return ProductReview(
        id=str(row["id"]),
        user_id=str(row["user_id"]) if row.get("user_id") else None,
        product_id=str(row["product_id"]),
        nickname=str(row.get("nickname") or "匿名用户"),
        rating=int(row["rating"]),
        content=row.get("content"),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )
