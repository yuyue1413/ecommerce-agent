from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class UnifiedIntent(str, Enum):
    STATIC_RESPONSE = "static_response"
    SHOPPING = "shopping"
    CART = "cart"
    COMPARE = "compare"
    GENERAL_ASSISTANT = "general_assistant"
    OUT_OF_SCOPE = "out_of_scope"
    UNKNOWN = "unknown"
    MEMORY = "memory"


class UnifiedShoppingIntent(str, Enum):
    RECOMMEND = "recommend"
    SAME_PRODUCT = "same_product"
    DETAIL = "detail"
    COMPARE = "compare"
    CART_ACTION = "cart_action"
    NONE = "none"
    MEMORY_ACTION = "memory_action"


class UnifiedStaticType(str, Enum):
    IDENTITY = "identity"
    HELP = "help"
    NONE = "none"


class UnifiedSearchTool(str, Enum):
    SEARCH_PRODUCTS = "search_products"
    NONE = "none"


class UnifiedMemoryMode(str, Enum):
    SKIP = "skip"
    NON_BLOCKING = "non_blocking"
    BLOCKING = "blocking"


class UnifiedImageIntent(str, Enum):
    SAME_PRODUCT = "same_product"
    SIMILAR_STYLE = "similar_style"
    VISUAL_ATTRIBUTE = "visual_attribute"
    NONE = "none"


class UnifiedNextRoute(str, Enum):
    STATIC = "static"
    GENERAL = "general"
    OUT_OF_SCOPE = "out_of_scope"
    SHOPPING_TEXT = "shopping_text"
    SHOPPING_IMAGE = "shopping_image"
    CART = "cart"
    COMPARE = "compare"
    CLARIFY = "clarify"
    COMPOSE = "compose"
    BLOCKED = "blocked"
    MEMORY = "memory"


class UnifiedSearchPlan(BaseModel):
    model_config = ConfigDict(extra="ignore")

    query: str = ""
    raw_category: str | None = None
    category: str | None = None
    subcategory: str | None = None
    brand: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    preferences: list[str] = Field(default_factory=list)
    excluded_terms: list[str] = Field(default_factory=list)
    boost_terms: list[str] = Field(default_factory=list)
    query_expansion_terms: list[str] = Field(default_factory=list)
    recall_terms: list[str] = Field(default_factory=list)
    retrieval_focus: list[str] = Field(default_factory=list)
    question_type: str | None = None
    core_product_type: str | None = None
    core_product_aliases: list[str] = Field(default_factory=list)
    must_match_product_type: bool = False
    taxonomy_path: list[str] = Field(default_factory=list)
    blocked_product_types: list[str] = Field(default_factory=list)
    allowed_product_type_aliases: list[str] = Field(default_factory=list)
    attributes: dict[str, Any] = Field(default_factory=dict)
    hard_constraints: list[str] = Field(default_factory=list)
    soft_constraints: list[str] = Field(default_factory=list)
    negative_constraints: list[str] = Field(default_factory=list)
    inferred_constraints: list[str] = Field(default_factory=list)
    relaxable_constraints: list[str] = Field(default_factory=list)
    non_relaxable_constraints: list[str] = Field(default_factory=list)
    recommendation_limit: int = Field(default=3, ge=1, le=10)


class UnifiedExecutionPlan(BaseModel):
    model_config = ConfigDict(extra="ignore")

    need_search: bool = False
    search_tool: UnifiedSearchTool = UnifiedSearchTool.NONE
    need_memory_load: bool = False
    memory_mode: UnifiedMemoryMode = UnifiedMemoryMode.SKIP
    need_image_understand: bool = False
    image_intent: UnifiedImageIntent = UnifiedImageIntent.NONE
    need_clarification: bool = False
    clarification_question: str | None = None
    next_route: UnifiedNextRoute = UnifiedNextRoute.COMPOSE


class UnifiedPlanningDecision(BaseModel):
    model_config = ConfigDict(extra="ignore")

    intent: UnifiedIntent
    shopping_intent: UnifiedShoppingIntent = UnifiedShoppingIntent.NONE
    static_type: UnifiedStaticType = UnifiedStaticType.NONE
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    normalized_user_need: str = ""
    search_plan: UnifiedSearchPlan = Field(default_factory=UnifiedSearchPlan)
    execution_plan: UnifiedExecutionPlan = Field(default_factory=UnifiedExecutionPlan)


class IntentType(str, Enum):
    """Compatibility alias for older tests and integrations.

    New code should use RouteIntent for graph routing and UnifiedIntent for planning.
    """

    IDENTITY = "static_response"
    HELP = "static_response"
    CHITCHAT = "static_response"
    SHOPPING_INTENT = "shopping"
    COMPARE = "compare"
    CART_ACTION = "cart"
    MEMORY_ACTION = "memory"
    OUT_OF_SCOPE = "out_of_scope"


class RouteIntent(str, Enum):
    STATIC_RESPONSE = "static_response"
    SHOPPING = "shopping"
    COMPARE = "compare"
    CART = "cart"
    MEMORY = "memory"
    OUT_OF_SCOPE = "out_of_scope"


class StaticResponseType(str, Enum):
    IDENTITY = "identity"
    HELP = "help"
    CHITCHAT = "chitchat"


class ShoppingIntent(str, Enum):
    RECOMMEND = "recommend"
    SAME_PRODUCT = "same_product"
    DETAIL = "detail"
    FILTER = "filter"
    CLARIFY = "clarify"


class CartActionType(str, Enum):
    VIEW = "view"
    ADD = "add"
    REMOVE = "remove"
    UPDATE_QUANTITY = "update_quantity"
    CLEAR = "clear"
    CHECKOUT_RELATED = "checkout_related"
    UNKNOWN = "unknown"


class CompareType(str, Enum):
    SELECTED_ITEMS = "selected_items"
    NAMED_PRODUCTS = "named_products"
    CATEGORY_BRANDS = "category_brands"
    VAGUE = "vague"


class RouterSlots(BaseModel):
    category: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    recommendation_limit: int | None = Field(default=None, ge=1, le=10)
    skin_type: str | None = None
    preferences: list[str] = Field(default_factory=list)
    excluded_terms: list[str] = Field(default_factory=list)
    compare_refs: list[dict[str, Any]] = Field(default_factory=list)
    cart_refs: list[dict[str, Any]] = Field(default_factory=list)
    cart_item_refs: list[dict[str, Any]] = Field(default_factory=list)
    product_refs: list[str] = Field(default_factory=list)
    image_refs: list[str] = Field(default_factory=list)
    quantity: int | None = Field(default=None, ge=1, le=999)


class RouterDecision(BaseModel):
    intent: RouteIntent
    need_rag: bool
    need_tools: bool
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    normalized_query: str
    slots: RouterSlots = Field(default_factory=RouterSlots)
    static_type: StaticResponseType | None = None
    shopping_intent: ShoppingIntent | None = None
    cart_action: CartActionType | None = None
    compare_type: CompareType | None = None
    source: str = "llm"
    fallback_reason: str | None = None


class LLMClarificationOption(BaseModel):
    id: str
    label: str
    value: str | None = None
    custom: bool = False


class LLMClarificationGroup(BaseModel):
    id: str
    title: str
    options: list[LLMClarificationOption] = Field(default_factory=list)


class LLMAnalysisDecision(BaseModel):
    intent: str = "recommend"
    category: str | None = None
    query: str
    query_expansion_terms: list[str] = Field(default_factory=list)
    image_refs: list[str] = Field(default_factory=list)
    image_intent: str | None = None
    visual_terms: list[str] = Field(default_factory=list)
    visual_attributes: dict[str, Any] = Field(default_factory=dict)
    same_product_likelihood: float | None = Field(default=None, ge=0.0, le=1.0)
    style_summary: str | None = None
    min_price: float | None = None
    max_price: float | None = None
    recommendation_limit: int | None = Field(default=None, ge=1, le=10)
    preferences: list[str] = Field(default_factory=list)
    excluded_terms: list[str] = Field(default_factory=list)
    compare_refs: list[dict[str, Any]] = Field(default_factory=list)
    cart_refs: list[dict[str, Any]] = Field(default_factory=list)
    enough_to_recommend: bool = False
    missing_slots: list[str] = Field(default_factory=list)
    clarification_question: str | None = None
    clarification_groups: list[LLMClarificationGroup] = Field(default_factory=list)
    tool_intent: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
