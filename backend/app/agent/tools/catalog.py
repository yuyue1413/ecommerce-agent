from decimal import Decimal
import inspect
from typing import Any

from pydantic import BaseModel, Field

from app.agent.tools.base import BaseTool, ToolContext, ToolResult
from app.modules.commerce.cart.schemas import AddCartItemRequest
from app.agent.services.response.service import build_compare_table, resolve_compare_products


class SearchProductsInput(BaseModel):
    query: str = Field(min_length=1)
    category: str | None = None
    subcategory: str | None = None
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    brand: str | None = None
    attributes: dict[str, Any] = Field(default_factory=dict)
    excluded_terms: list[str] = Field(default_factory=list)
    query_expansion_terms: list[str] = Field(default_factory=list)
    recall_terms: list[str] = Field(default_factory=list)
    image_refs: list[str] = Field(default_factory=list)
    image_intent: str | None = None
    visual_terms: list[str] = Field(default_factory=list)
    visual_attributes: dict[str, Any] = Field(default_factory=dict)
    visual_soft_attributes: dict[str, Any] = Field(default_factory=dict)
    boost_terms: list[str] = Field(default_factory=list)
    ranking_hints: list[str] = Field(default_factory=list)
    question_type: str | None = None
    retrieval_focus: list[str] = Field(default_factory=list)
    core_product_type: str | None = None
    core_product_aliases: list[str] = Field(default_factory=list)
    must_match_product_type: bool = False
    taxonomy_path: list[str] = Field(default_factory=list)
    blocked_product_types: list[str] = Field(default_factory=list)
    allowed_product_type_aliases: list[str] = Field(default_factory=list)
    hard_constraints: list[str] = Field(default_factory=list)
    soft_constraints: list[str] = Field(default_factory=list)
    negative_constraints: list[str] = Field(default_factory=list)
    inferred_constraints: list[str] = Field(default_factory=list)
    relaxable_constraints: list[str] = Field(default_factory=list)
    non_relaxable_constraints: list[str] = Field(default_factory=list)
    limit: int = Field(default=10, ge=1, le=20)


class GetProductDetailInput(BaseModel):
    product_id: str = Field(min_length=1)


class CompareProductsInput(BaseModel):
    compare_refs: list[dict[str, Any]] = Field(default_factory=list)
    product_refs: list[str] = Field(default_factory=list)


class EmptyCartInput(BaseModel):
    pass


class AddToCartInput(BaseModel):
    product_id: str = Field(min_length=1)
    sku_id: str | None = None
    quantity: int = Field(default=1, ge=1, le=999)


class UpdateCartItemInput(BaseModel):
    item_id: str = Field(min_length=1)
    quantity: int = Field(ge=1, le=999)


class DeleteCartItemInput(BaseModel):
    item_id: str = Field(min_length=1)


class SearchProductsTool(BaseTool[SearchProductsInput]):
    name = "search_products"
    description = "Search products from the RAG product index."
    input_model = SearchProductsInput

    def __init__(self, *, search_products_func=None) -> None:
        if search_products_func is None:
            from app.modules.search.rag_service import search_products as search_products_func
        self._search_products = search_products_func

    async def run(self, context: ToolContext, input_model: SearchProductsInput) -> ToolResult:
        kwargs = {
            "base_url": context.base_url,
            "query": input_model.query,
            "top_k": input_model.limit,
            "category": input_model.category,
            "subcategory": input_model.subcategory,
            "min_price": input_model.min_price,
            "max_price": input_model.max_price,
            "brand": input_model.brand,
            "attributes": input_model.attributes,
            "excluded_terms": input_model.excluded_terms,
            "query_expansion_terms": input_model.query_expansion_terms,
            "recall_terms": input_model.recall_terms,
            "image_refs": input_model.image_refs,
            "boost_terms": input_model.boost_terms,
            "core_product_type": input_model.core_product_type,
            "core_product_aliases": input_model.core_product_aliases,
            "must_match_product_type": input_model.must_match_product_type,
            "taxonomy_path": input_model.taxonomy_path,
            "blocked_product_types": input_model.blocked_product_types,
            "allowed_product_type_aliases": input_model.allowed_product_type_aliases,
            "hard_constraints": input_model.hard_constraints,
            "soft_constraints": input_model.soft_constraints,
            "negative_constraints": input_model.negative_constraints,
            "inferred_constraints": input_model.inferred_constraints,
            "relaxable_constraints": input_model.relaxable_constraints,
            "non_relaxable_constraints": input_model.non_relaxable_constraints,
        }
        if _callable_accepts(self._search_products, "image_intent"):
            kwargs["image_intent"] = input_model.image_intent
        if not _callable_accepts(self._search_products, "subcategory"):
            kwargs.pop("subcategory", None)
        if _callable_accepts(self._search_products, "visual_terms"):
            kwargs["visual_terms"] = input_model.visual_terms
        if _callable_accepts(self._search_products, "visual_attributes"):
            kwargs["visual_attributes"] = input_model.visual_attributes
        if _callable_accepts(self._search_products, "visual_soft_attributes"):
            kwargs["visual_soft_attributes"] = input_model.visual_soft_attributes
        if _callable_accepts(self._search_products, "ranking_hints"):
            kwargs["ranking_hints"] = input_model.ranking_hints
        if _callable_accepts(self._search_products, "question_type"):
            kwargs["question_type"] = input_model.question_type
        if _callable_accepts(self._search_products, "retrieval_focus"):
            kwargs["retrieval_focus"] = input_model.retrieval_focus
        for optional_name in (
            "recall_terms",
            "hard_constraints",
            "soft_constraints",
            "negative_constraints",
            "core_product_type",
            "core_product_aliases",
            "must_match_product_type",
            "taxonomy_path",
            "blocked_product_types",
            "allowed_product_type_aliases",
            "inferred_constraints",
            "relaxable_constraints",
            "non_relaxable_constraints",
        ):
            if not _callable_accepts(self._search_products, optional_name):
                kwargs.pop(optional_name, None)
        response = await self._search_products(**kwargs)
        hits = len(getattr(response, "items", []) or [])
        metadata = getattr(response, "metadata", {}) or {}
        summary = (
            f"hits={hits} "
            f"stage={metadata.get('final_stage') or 'unknown'} "
            f"rag_hits={metadata.get('rag_hits', 0)} "
            f"catalog_hits={metadata.get('catalog_hits', 0)}"
        )
        return ToolResult(data=response, summary=summary, retryable=False)


def _callable_accepts(func: Any, name: str) -> bool:
    try:
        parameters = inspect.signature(func).parameters
    except (TypeError, ValueError):
        return True
    return name in parameters or any(param.kind == inspect.Parameter.VAR_KEYWORD for param in parameters.values())


class GetProductDetailTool(BaseTool[GetProductDetailInput]):
    name = "get_product_detail"
    description = "Fetch a product detail by product id."
    input_model = GetProductDetailInput

    def __init__(self, *, get_product_func=None) -> None:
        if get_product_func is None:
            from app.modules.catalog.product_service import get_product as get_product_func
        self._get_product = get_product_func

    async def run(self, context: ToolContext, input_model: GetProductDetailInput) -> ToolResult:
        product = await self._get_product(base_url=context.base_url, product_id=input_model.product_id)
        return ToolResult(data=product, summary="found" if product else "not_found", retryable=product is None)


class CompareProductsTool(BaseTool[CompareProductsInput]):
    name = "compare_products"
    description = "Resolve and compare two products."
    input_model = CompareProductsInput

    def __init__(self, *, fetch_products_func=None) -> None:
        if fetch_products_func is None:
            from app.modules.catalog.product_service import fetch_products_by_ids_or_names as fetch_products_func
        self._fetch_products = fetch_products_func

    async def run(self, context: ToolContext, input_model: CompareProductsInput) -> ToolResult:
        product_refs = input_model.product_refs or resolve_compare_products(
            input_model.compare_refs, context.current_state
        )
        products = await self._fetch_products(product_refs)
        if len(products) < 2:
            return ToolResult(
                data={"product_refs": product_refs, "products": products, "table": None},
                summary=f"products={len(products)}",
                retryable=True,
            )
        table = build_compare_table(products)
        return ToolResult(
            data={"product_refs": product_refs, "products": products, "table": table},
            summary=f"products={len(products)}",
            retryable=False,
        )


class GetCartTool(BaseTool[EmptyCartInput]):
    name = "get_cart"
    description = "Get the current authenticated user's cart."
    input_model = EmptyCartInput

    def __init__(self, *, list_cart_items_func=None) -> None:
        if list_cart_items_func is None:
            from app.modules.commerce.cart.service import list_cart_items as list_cart_items_func
        self._list_cart_items = list_cart_items_func

    async def run(self, context: ToolContext, input_model: EmptyCartInput) -> ToolResult:
        cart = await self._list_cart_items(base_url=context.base_url, user_id=str(context.authenticated_user_id))
        return ToolResult(data=cart, summary=f"total_quantity={cart.total_quantity}")


class AddToCartTool(BaseTool[AddToCartInput]):
    name = "add_to_cart"
    description = "Add a product to the current authenticated user's cart."
    input_model = AddToCartInput

    def __init__(self, *, add_cart_item_func=None) -> None:
        if add_cart_item_func is None:
            from app.modules.commerce.cart.service import add_cart_item as add_cart_item_func
        self._add_cart_item = add_cart_item_func

    async def run(self, context: ToolContext, input_model: AddToCartInput) -> ToolResult:
        cart = await self._add_cart_item(
            base_url=context.base_url,
            user_id=str(context.authenticated_user_id),
            request=AddCartItemRequest(
                product_id=input_model.product_id,
                sku_id=input_model.sku_id,
                quantity=input_model.quantity,
            ),
        )
        return ToolResult(data=cart, summary=f"total_quantity={cart.total_quantity}")


class UpdateCartItemTool(BaseTool[UpdateCartItemInput]):
    name = "update_cart_item"
    description = "Update a cart item quantity for the authenticated user."
    input_model = UpdateCartItemInput

    def __init__(self, *, update_cart_item_func=None) -> None:
        if update_cart_item_func is None:
            from app.modules.commerce.cart.service import update_cart_item as update_cart_item_func
        self._update_cart_item = update_cart_item_func

    async def run(self, context: ToolContext, input_model: UpdateCartItemInput) -> ToolResult:
        cart = await self._update_cart_item(
            base_url=context.base_url,
            user_id=str(context.authenticated_user_id),
            item_id=input_model.item_id,
            quantity=input_model.quantity,
        )
        return ToolResult(data=cart, summary=f"total_quantity={cart.total_quantity}")


class DeleteCartItemTool(BaseTool[DeleteCartItemInput]):
    name = "delete_cart_item"
    description = "Delete a cart item for the authenticated user."
    input_model = DeleteCartItemInput

    def __init__(self, *, delete_cart_item_func=None) -> None:
        if delete_cart_item_func is None:
            from app.modules.commerce.cart.service import delete_cart_item as delete_cart_item_func
        self._delete_cart_item = delete_cart_item_func

    async def run(self, context: ToolContext, input_model: DeleteCartItemInput) -> ToolResult:
        cart = await self._delete_cart_item(
            base_url=context.base_url,
            user_id=str(context.authenticated_user_id),
            item_id=input_model.item_id,
        )
        return ToolResult(data=cart, summary=f"total_quantity={cart.total_quantity}")
