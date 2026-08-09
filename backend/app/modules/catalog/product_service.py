from decimal import Decimal
from typing import Any

from fastapi import HTTPException

from app.core.errors import DatabaseUnavailableError
from app.modules.catalog.product_repository import (
    fetch_product_by_id,
    fetch_product_image_url,
    fetch_products,
    fetch_products_by_ids_or_names as repository_fetch_products_by_ids_or_names,
    list_product_faqs,
)
from app.modules.catalog.review_repository import fetch_product_rating_summaries, list_product_reviews
from app.modules.catalog.product_schemas import ProductDetail, ProductFAQ, ProductListResponse, ProductSummary
from app.modules.catalog.review_schemas import ProductReview


async def list_products(
    *,
    base_url: str,
    page: int,
    page_size: int,
    category: str | None,
    min_price: Decimal | None,
    max_price: Decimal | None,
    user_id: str | None = None,
) -> ProductListResponse:
    try:
        rows, total = await fetch_products(
            page=page,
            page_size=page_size,
            category=category,
            min_price=min_price,
            max_price=max_price,
        )
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    rating_map = await _rating_map([str(row["id"]) for row in rows], user_id=user_id)
    return ProductListResponse(
        items=[_to_summary(base_url, row, rating_map.get(str(row["id"]))) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


async def get_product(*, base_url: str, product_id: str, user_id: str | None = None) -> ProductDetail | None:
    try:
        row = await fetch_product_by_id(product_id)
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc

    if row is None:
        return None
    rating_map = await _rating_map([str(row["id"])], user_id=user_id)
    try:
        faq_rows = await list_product_faqs(product_id=str(row["id"]))
        review_rows = await list_product_reviews(product_id=str(row["id"]))
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc
    return _to_detail(
        base_url,
        row,
        rating_map.get(str(row["id"])),
        faqs=[_to_faq(faq) for faq in faq_rows],
        reviews=[_to_review(review) for review in review_rows],
    )


async def fetch_products_by_ids_or_names(product_refs: list[str]) -> list[dict[str, Any]]:
    try:
        return await repository_fetch_products_by_ids_or_names(product_refs)
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc


def _to_summary(base_url: str, row: dict[str, Any], rating: dict[str, Any] | None = None) -> ProductSummary:
    rating = rating or {}
    return ProductSummary(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        price=float(row["price"]),
        image_url=product_image_url(base_url, row),
        average_rating=rating.get("average_rating"),
        review_count=int(rating.get("review_count") or 0),
        my_rating=rating.get("my_rating"),
    )


def _to_detail(
    base_url: str,
    row: dict[str, Any],
    rating: dict[str, Any] | None = None,
    *,
    faqs: list[ProductFAQ] | None = None,
    reviews: list[ProductReview] | None = None,
) -> ProductDetail:
    rating = rating or {}
    return ProductDetail(
        id=row["id"],
        name=row["name"],
        category=row["category"],
        price=float(row["price"]),
        image_url=product_image_url(base_url, row),
        average_rating=rating.get("average_rating"),
        review_count=int(rating.get("review_count") or 0),
        my_rating=rating.get("my_rating"),
        description=row.get("description"),
        attributes=row.get("attributes") or {},
        faqs=faqs or [],
        reviews=reviews or [],
    )


async def _rating_map(product_ids: list[str], user_id: str | None) -> dict[str, dict[str, Any]]:
    try:
        from uuid import UUID

        user_uuid = UUID(user_id) if user_id else None
        return await fetch_product_rating_summaries(product_ids=product_ids, user_id=user_uuid)
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc


async def get_product_source_image_url(product_id: str) -> str | None:
    try:
        return await fetch_product_image_url(product_id)
    except DatabaseUnavailableError as exc:
        raise HTTPException(
            status_code=503, detail={"code": "DATABASE_UNAVAILABLE", "message": "Database is unavailable"}
        ) from exc


def product_image_url(base_url: str, row: dict[str, Any]) -> str | None:
    image_url = row.get("image_url")
    if not image_url:
        return None
    if image_url.startswith("http://") or image_url.startswith("https://"):
        return f"{base_url}/api/products/{row['id']}/image"
    return None


def _to_faq(row: dict[str, Any]) -> ProductFAQ:
    return ProductFAQ(
        id=str(row["id"]),
        product_id=str(row["product_id"]),
        question=str(row["question"]),
        answer=str(row["answer"]),
    )


def _to_review(row: dict[str, Any]) -> ProductReview:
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


def absolute_image_url(base_url: str, image_url: str | None) -> str | None:
    if not image_url:
        return None
    if image_url.startswith("http://") or image_url.startswith("https://"):
        return image_url
    return None
