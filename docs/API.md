# API

Base URL during local development:

```text
http://127.0.0.1:8000
```

## Chat Stream

```http
POST /api/chat/stream
Accept: text/event-stream
Content-Type: application/json
```

Request:

```json
{
  "message": "我想要一个好用的手机",
  "session_id": null,
  "user_id": "local-dev-user",
  "location_city": "北京",
  "location_lat": 39.9,
  "location_lng": 116.4,
  "client_timezone": "Asia/Shanghai",
  "clarification_answer": null,
  "attachments": [
    {
      "id": "img-1",
      "type": "image",
      "url": "https://example.test/chat-attachments/img-1.jpg",
      "mime_type": "image/jpeg",
      "width": 1200,
      "height": 900,
      "source": "upload"
    }
  ]
}
```

`attachments` is optional and backward compatible. Image attachments are used as multimodal recall inputs only; product facts still come from PostgreSQL, RAG evidence, or business APIs. Android uploads local images through `/api/chat/attachments` first and sends the returned backend URL to `/api/chat/stream`. Product cards are sent through the structured `cards` SSE event, not inline XML/HTML tags.

For shopping recommendations, the server may emit `cards` as soon as verified product results are available, then emit the final `message` text after LLM explanation generation finishes. Clients should treat `cards` and `message` as independent SSE v2 events and render whichever arrives first.

The unified LangGraph chat pipeline emits `start` and optional `trace_ref` before cloud session reads/writes. This improves perceived latency without changing the SSE v2 envelope or event names. Guest clients such as Android local sessions skip cloud chat history writes; logged-in users still use cloud `chat_sessions/chat_messages`.

## Chat Attachments

```http
POST /api/chat/attachments?filename=coat.jpg&user_id=<user_id>
Content-Type: image/jpeg
```

The request body is the raw image bytes. The response is a `ChatAttachment`:

```json
{
  "id": "<attachment_id>",
  "type": "image",
  "url": "http://127.0.0.1:8000/api/chat/attachments/<attachment_id>?user_id=<user_id>",
  "mime_type": "image/jpeg",
  "width": null,
  "height": null,
  "source": "upload"
}
```

SSE v2 rule: the `event:` name must match `data.type`.

```text
event: status
data: {"type":"status","data":{"stage":"analyze","text":"正在理解你的需求..."}}
```

Supported events:

`start/status/message/cards/clarification/compare_table/cart_update/trace_ref/done/error`

Important status stages:

`checkpoint_load/resume_received/analyze/image_understand/search_rewrite/visual_category_infer/memory_load/context_load/human_clarify/interrupt_waiting/route/guard/tool/rerank/memory_write/compose/exit`

Static and out-of-scope turns may go directly from planning to `compose/exit`; normal shopping turns only enter `memory_write` when the memory tool is explicitly selected.
With the fast LangGraph pipeline enabled, text shopping turns may skip the legacy `search_rewrite`, `parallel_prep`, `route`, and `conditional_route` trace steps because their dispatch decisions are produced by `unified_planning_node`. Image shopping turns still run `image_understand` and `visual_category_infer` before guarded search.
Planning uses a Hybrid Intent Router. Trace records may include `route_decision.route` (`rule_direct`, `rule_assisted_llm`, `llm_primary`, `rule_timeout_fallback`, or `deterministic_fallback`), `rule_score_breakdown`, `rule_result`, `conflict_logs`, `llm_called`, `llm_timeout`, and `hybrid_router_timing`. LLM-assisted routes preserve explicit rule-extracted hard constraints such as price, excluded terms, brand, core product type, and non-relaxable constraints.

### Choice Clarification

Ambiguous requests can interrupt the LangGraph thread and return a native choice card:

```text
event: clarification
data: {"type":"clarification","data":{"question":"我需要先确认预算和要求，帮你推荐更合适的手机。","options":["2000以内","2000-4000","追求性能","追求美观"],"groups":[{"id":"budget","title":"预算","options":[{"id":"under_2000","label":"2000以内","value":"预算2000以内"},{"id":"2000_4000","label":"2000-4000","value":"预算2000到4000"},{"id":"custom","label":"自定义","custom":true}]},{"id":"priority","title":"要求","options":[{"id":"performance","label":"追求性能","value":"更看重性能"},{"id":"appearance","label":"追求美观","value":"更看重外观和手感"},{"id":"custom","label":"自定义","custom":true}]}],"allow_custom":true}}
```

Resume the same `session_id` with:

```json
{
  "message": "我想要一个好用的手机",
  "session_id": "<same-session-id>",
  "user_id": "<same-user-id>",
  "clarification_answer": {
    "answers": [
      {"group_id": "budget", "value": "预算2000以内"},
      {"group_id": "priority", "value": "更看重性能"}
    ]
  }
}
```

## Auth And Profile

```http
POST /api/auth/login
POST /api/auth/register
GET /api/users/me
PATCH /api/users/me
```

Login request:

```json
{"account":"buyer01","password":"secret123"}
```

Register request:

```json
{"account":"buyer01","password":"secret123","nickname":"买家"}
```

Auth and profile responses return:

```json
{"user":{"id":"<user_id>","account":"buyer01","nickname":"买家"}}
```

`PATCH /api/users/me` only accepts:

```json
{"nickname":"新昵称"}
```

`account` is the login credential and is not editable through the profile API.

## Products

```http
GET /api/products?page=1&page_size=20
GET /api/products/{id}
GET /api/products/{id}/image
GET /api/products/{id}/reviews
PUT /api/products/{id}/reviews/me
```

Product facts must come from database records or RAG evidence.

Product list/detail/card responses include rating fields when available:

```json
{
  "average_rating": 4.6,
  "review_count": 12,
  "my_rating": 5
}
```

Product detail responses also include scalar FAQ and review display data:

```json
{
  "faqs": [
    {"id": "<faq_id>", "product_id": "p1", "question": "怎么使用？", "answer": "晚间使用。"}
  ],
  "reviews": [
    {
      "id": "<review_id>",
      "user_id": null,
      "product_id": "p1",
      "nickname": "李小米",
      "rating": 2,
      "content": "保湿一般。",
      "created_at": "2026-06-03T10:00:00Z",
      "updated_at": "2026-06-03T10:00:00Z"
    }
  ]
}
```

`product_knowledge_chunks` is still used for RAG search. Product detail UI should read top-level `faqs/reviews`, not `attributes.rag_knowledge`.

## RAG Search

```http
GET /api/rag/search?query=适合油皮的洗面奶&top_k=5
```

HTTP parameters include `category`, `subcategory`, `min_price`, `max_price`, repeated `excluded_terms`, repeated `query_expansion_terms`, repeated `image_refs`, optional `image_intent`, and repeated `visual_terms`.

The Agent `search_products` tool uses the wider internal search payload: `query`, `recall_terms`, `query_expansion_terms`, `boost_terms`, `ranking_hints`, `retrieval_focus`, `question_type`, `category`, `subcategory`, `brand`, `min_price`, `max_price`, `excluded_terms`, `attributes`, `visual_soft_attributes`, `hard_constraints`, `soft_constraints`, `negative_constraints`, `image_refs`, `image_intent`, `visual_terms`, `visual_attributes`, taxonomy fields, and `limit`.

Chat recommendation uses the same product source rules. For text and image-text shopping turns, `SearchRequestBuilder` derives `search_products` arguments from validated `UnifiedPlanningDecision.search_plan` plus image-derived visual hints; the backend only performs taxonomy normalization, term cleanup, hard/soft/negative constraint splitting, validation, type conversion, runtime defaults, and safety filtering. Memory/weather/context are not merged into search unless planning explicitly routes through those nodes.

For clear text shopping requests, the Agent may use `rule_direct` planning and skip the LLM. Medium-confidence requests use `rule_assisted_llm`, where the LLM may add retrieval focus or expansion terms but must not remove explicit hard constraints. Low-confidence, contextual, image, compare, cart, or subjective requests use `llm_primary`.

When a RAG/pgvector search returns no products, the backend tries the configured degradation order, defaulting to `strict -> drop_soft -> expansion -> same_category_catalog -> drop_subcategory`. `search_stage="strict"` means the first stage starts strict, not that later fallback is disabled. Price is hard by default; `relax_price` only runs when `search_policy.allow_price_relaxation=true`. The backend does not perform `family_fallback` or broad category expansion by default.

Agent-generated `query_expansion_terms` are low-weight expansion terms, not hard filters. The Agent keeps them separate from `query`, `recall_terms`, and `boost_terms`. RAG runs dense primary recall, visual-text recall, image-vector recall, keyword/catalog recall, exact title/tag recall, attribute recall, low-weight expansion recall, and same-category catalog fallback, then fuses and reranks. Backend rule code does not add family terms such as `T恤/短袖` for `衬衫` or `面霜/眼霜` for `洁面`; those terms must be produced by planning if they are truly intended. Trace metadata can show `executed_query`, `executed_category`, `executed_subcategory`, `embedding_query`, `visual_embedding_query`, `query_expansion_terms`, `recall_terms`, `boost_terms`, `effective_search_terms`, `question_type`, `retrieval_focus`, `recall_channels`, `catalog_query_mode`, `catalog_filters`, `catalog_rank_terms`, `chunk_weight_profile`, `chunk_type_counts`, `metadata_filters`, `structured_sku_filters`, `hybrid_score_breakdown`, `fusion_score_breakdown`, `sql_filters`, `fallback_stage`, `candidate_count`, `final_product_count`, `relaxed_fields`, `stage_attempts`, and per-stage hit counts.

`image_refs` are optional multimodal recall inputs. Unified planning only runs image understanding for image-shopping requests. Public `http(s)` or `data:image` refs can first pass through optional image understanding (`ENABLE_IMAGE_UNDERSTANDING=true`) to produce recall-only `visual_terms` and `visual_attributes`; local attachment URLs are converted to `data:image` before remote vision calls, and loopback URLs are not sent to model providers. RAG then uses three recall paths: text query against `product_knowledge_chunks.embedding`, image-only embedding against `product_images.embedding`, and visual terms against `product_knowledge_chunks.embedding`. Results merge by `product_id` and expose `text_rag_hits`, `visual_text_rag_hits`, `image_rag_hits`, `merged_vector_hits`, `image_embedding_strategy`, and `fusion_score_breakdown`.

For `image_intent=same_product`, visual category inference may add normalized `category`, `subcategory`, `core_product_type`, `taxonomy_path`, visual `boost_terms`, visual `query_expansion_terms`, and `visual_soft_attributes` before search. Visual packaging signals such as color, bottle shape, pump/cap/lid, material, pattern, and style are soft/ranking hints rather than hard `attributes`. The main `embedding_query` includes visual terms, same-product search disables cross-category catalog fallback, and rerank/compose reject candidates without visual or same-category visual evidence. Metadata exposes `image_vector_recall_enabled`, `image_vector_recall_used`, `image_vector_recall_error`, `image_embedding_dimension`, `product_image_embedding_coverage`, `image_recall_raw_hits`, `image_recall_valid_hits`, `visual_text_recall_raw_hits`, and `visual_text_recall_valid_hits`.

## Cart

```http
GET /api/cart/items
POST /api/cart/items
PATCH /api/cart/items/{item_id}
DELETE /api/cart/items/{item_id}
Authorization: Bearer <access_token>
```

Cart writes require login. Cart responses include `total_quantity` and `total_amount`.

## Addresses And Orders

```http
GET /api/address-regions?parent_code=<region_code>
GET /api/users/me/addresses
POST /api/users/me/addresses
PUT /api/users/me/addresses/{address_id}
DELETE /api/users/me/addresses/{address_id}
POST /api/orders
GET /api/orders
GET /api/orders/{order_id}
Authorization: Bearer <access_token>
```

`GET /api/address-regions` is public. Omit `parent_code` to list provinces; pass a selected region code to list its active children. Address creation requires a complete Mainland China province/city/district/street path.

Region response:

```json
{
  "items": [
    {"code": "310000", "parent_code": null, "level": "province", "name": "上海市"}
  ]
}
```

Address create/update request:

```json
{
  "receiver_name": "张三",
  "phone": "13800000000",
  "province_code": "310000",
  "city_code": "310100",
  "district_code": "310101",
  "street_code": "310101001000",
  "detail": "人民路 1 号",
  "is_default": true
}
```

The backend validates Mainland China phone numbers with `^1[3-9][0-9]{9}$`, verifies the four region codes are active and parent-linked, and fills region names from `address_regions`. Clients must not submit region names.

`POST /api/orders` creates a `pending_payment` order from the current cart and address snapshot. It writes product name, image, unit price, quantity, and line amount snapshots. Real payment is not implemented in this version.

## Chat Sessions

Logged-in users use cloud chat history:

```http
GET /api/chat/sessions
GET /api/chat/sessions/{session_id}
DELETE /api/chat/sessions/{session_id}
Authorization: Bearer <access_token>
```

Guests keep history in Android local JSON.

## User Preferences

```http
GET /api/users/me/preferences
PUT /api/users/me/preferences/{key}
DELETE /api/users/me/preferences/{key}
Authorization: Bearer <access_token>
```

Example:

```json
{
  "value": {"type": "exclude_term", "term": "酒精"},
  "confidence": 1.0,
  "source": "user"
}
```

Preferences are isolated by `user_id`.

During chat recommendation, preferences and recent episodic memory can be converted into search signals:

- `exclude_term` preferences become hard filters passed to `search_products.excluded_terms`.
- `skin_type` and similar preferences become query boost terms.
- `budget_range` is used as the default price range only when the current request does not provide an explicit budget.
- Recent feedback such as "太贵" or "嫌贵" becomes a ranking hint and explanation signal.

Client context fields on `/api/chat/stream` are also recommendation signals. `location_city`, `location_lat`, `location_lng`, and `client_timezone` can influence query boosts and response explanations. Weather or external context failures do not block recommendation.

## Debug Trace

```http
GET /api/debug/traces/{trace_id}
```

Trace API is available only when:

```env
ENABLE_DEBUG_TRACE_API=true
```

When enabled, chat requests write trace steps to `agent_traces`, emit `trace_ref`, and Android can open the timeline from the clickable `trace:<suffix>` text under each assistant message. Trace shows explainable execution timeline data, not raw model chain-of-thought.

Timeline steps may include `input_summary`, `decision`, `next_route`, `signals`, `search_constraints`, `search_metadata`, `hit_count`, latency, and error summaries. Search metadata may include `user_query`, `rewrite_query`, `effective_search_terms`, `embedding_query`, `sql_filters`, `fallback_stage`, `candidate_count`, and `relaxed_fields`. Sensitive fields such as tokens and API keys are redacted.
