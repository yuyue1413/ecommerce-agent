from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.config import get_settings
from app.modules.search.schemas import RAGSearchResponse
from app.modules.search.rag_service import search_products

settings = get_settings()
router = APIRouter()


@router.get("/search", response_model=RAGSearchResponse)
async def search_rag_api(
    request: Request,
    query: str = Query(min_length=1),
    top_k: int = Query(default=settings.rag_top_k_default, ge=1, le=settings.rag_top_k_max),
    category: str | None = Query(default=None, min_length=1),
    subcategory: str | None = Query(default=None, min_length=1),
    min_price: Decimal | None = Query(default=None, ge=0),
    max_price: Decimal | None = Query(default=None, ge=0),
    excluded_terms: list[str] | None = Query(default=None),
    query_expansion_terms: list[str] | None = Query(default=None),
    image_refs: list[str] | None = Query(default=None),
    image_intent: str | None = Query(default=None),
    visual_terms: list[str] | None = Query(default=None),
) -> RAGSearchResponse:
    if min_price is not None and max_price is not None and min_price > max_price:
        raise HTTPException(
            status_code=400,
            detail={"code": "INVALID_PRICE_RANGE", "message": "min_price cannot exceed max_price"},
        )

    return await search_products(
        base_url=str(request.base_url).rstrip("/"),
        query=query,
        top_k=top_k,
        category=category,
        subcategory=subcategory,
        min_price=min_price,
        max_price=max_price,
        excluded_terms=excluded_terms,
        query_expansion_terms=query_expansion_terms,
        image_refs=image_refs,
        image_intent=image_intent,
        visual_terms=visual_terms,
    )
