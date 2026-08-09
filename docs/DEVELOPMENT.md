# Development Notes

## LangGraph Agent

The chat agent is orchestrated by LangGraph. `session_id` is used as the LangGraph `thread_id`.

The chat pipeline keeps LangGraph as the primary runner and uses `UnifiedPlanningNode` as the only planning dispatch point:

```text
static/out_of_scope:
unified_planning -> compose -> exit

shopping_text:
unified_planning -> search_request_builder -> guard -> search_tool -> rerank -> compose -> exit

shopping_image:
unified_planning -> image_understand -> visual_category_infer -> constraint_merge -> search_request_builder -> guard -> search_tool -> rerank -> compose -> exit

cart/compare/memory:
unified_planning -> guard -> tool -> compose/optional memory_write -> exit
```

`UnifiedPlanningNode` is rule-first hybrid planning. It runs `HybridIntentRouter` to parse deterministic slots, score rule confidence, and choose `rule_direct`, `rule_assisted_llm`, or `llm_primary`. High-confidence ordinary shopping requests can emit a validated `UnifiedPlanningDecision` without calling the LLM. Assisted and primary LLM routes still return the same JSON shape with intent, shopping intent, normalized need, search plan, clarification decision, memory-load decision, image-understand decision, and `execution_plan.next_route`.

Fallback rules must not default to shopping. Only clear product/category/shopping wording routes to `shopping`; ordinary non-commerce questions route to `general_assistant`; clearly unsupported requests route to `out_of_scope`; and uncertain messages route to `unknown`/compose. By default, planning skips long-term memory load and memory write. `need_memory_load=true` is reserved for explicit references such as "按我的偏好" or "根据之前的要求". Image understanding runs only when an image attachment exists and planning sets `need_image_understand=true`; no-image requests must keep `image_intent=none`. LLM-assisted planning must not remove rule-extracted hard constraints such as price, excluded terms, brand, core product type, or non-relaxable constraints.

Static, general-assistant, and out-of-scope requests are short-circuited after `unified_planning` and go directly to `compose -> exit`, skipping rewrite, guard, tools, and memory writes. Image same-product planning routes to `shopping_image`, runs image understanding plus deterministic visual category inference before search, and still flows through `SearchRequestBuilder` so text and image-text requests share one `search_products` parameter contract. If vision LLM fails or times out, the graph preserves image refs and continues with image-vector and visual-text fallback recall when possible.

`AGENT_UNIFIED_PLANNING_TIMEOUT_SECONDS` remains the outer planning timeout and defaults to `8`. Hybrid routing thresholds and LLM timeout defaults are `AGENT_HYBRID_RULE_DIRECT_THRESHOLD=0.86`, `AGENT_HYBRID_RULE_ASSIST_THRESHOLD=0.65`, `AGENT_HYBRID_LLM_TIMEOUT_SECONDS=2.5`, and `AGENT_HYBRID_LLM_HARD_TIMEOUT_SECONDS=5.0`. Vision understanding is optional and should use a short `VISION_LLM_TIMEOUT_SECONDS` such as `8`; timeout or failure is a recall degradation signal, not a final answer blocker. `RAG_PARALLEL_RECALL_ENABLED=false` keeps per-stage recall sequential.

For normal shopping/search paths, memory writes are explicit only: recommendation, compare, cart, and no-tool compose paths now end at `compose` unless the dispatch selects `memory_tool`.

Normal text shopping search is planning-driven. `SearchRequestBuilder` converts `UnifiedPlanningDecision.search_plan` into validated `search_products` arguments, performs only taxonomy normalization, term cleanup, hard/soft/negative constraint splitting, and source-map recording. It does not run family expansion, feature applicability rewriting, memory/context boost merging, or hidden backend category expansion. `query`, `recall_terms`, `query_expansion_terms`, `boost_terms`, `retrieval_focus`, and negative terms must come from planning or image understanding; runtime defaults are recorded in `search_arg_source_map`. Image-derived visual packaging attributes such as color, shape, pump/cap/bottle/package hints are written to `visual_terms`, `visual_soft_attributes`, `boost_terms`, and `ranking_hints`, not hard `attributes`.

`Clarify` uses LangGraph `interrupt()` for choice-based clarification. The follow-up request must reuse the same `session_id` and send `clarification_answer`; the backend resumes the same thread with `Command(resume=...)`.

## Backend Modules

Backend code is organized by vertical business modules instead of flat `services/repositories/schemas` directories:

```text
app/api/routes.py             Top-level router aggregation
app/modules/catalog/          Products, SKUs, image proxy, reviews
app/modules/search/           RAG orchestration, recall, fusion scoring, embeddings, product knowledge chunks
app/modules/chat/             Chat API, SSE events, chat history/session persistence
app/modules/users/            Auth, JWT, user profile
app/modules/memory/           User preferences and Agent memory CRUD
app/modules/commerce/         Cart, addresses, orders
app/modules/ops/              Health and debug trace APIs
app/agent/                    LangGraph runner, nodes, tools, Agent-specific services
app/core/                     Config, database pool, shared errors
```

Development rules:

- Keep public API paths stable; modules own routers, `app/api/routes.py` only aggregates them.
- Put business CRUD in the relevant `app/modules/*` package.
- Put Agent interpretation and orchestration logic in `app/agent/services`.
- Keep `app/modules/search/rag_service.py` as the thin RAG orchestration entrypoint. Put recall fan-out in `rag_recall.py`, scoring/fusion in `rag_fusion.py`, response card grouping in `rag_response_builder.py`, and SQL/vector helpers in repository helper modules.
- Memory storage belongs to `app/modules/memory`; applying memory to Agent analysis belongs to `app/agent/services/memory_apply_service.py`.
- Do not reintroduce `app.services`, `app.repositories`, or `app.schemas` compatibility shims.

## Cloud SQL

Run these manually on cloud PostgreSQL:

```text
database/migrations/006_user_memory.sql
database/migrations/007_langgraph_checkpoint.sql
database/migrations/008_reviews_addresses_orders.sql
database/migrations/009_users_account_nickname.sql
database/migrations/010_address_regions.sql
database/migrations/011_product_faqs_reviews.sql
```

After `010_address_regions.sql`, seed address regions once:

```powershell
cd backend
python scripts/seed_address_regions.py --replace
```

Do not add a local DB profile unless the team explicitly reintroduces local database support.

## Config

Copy and edit:

```powershell
cd backend
Copy-Item .env.example .env
```

Keep real secrets in `.env` only.

Useful LangGraph values:

```env
LANGGRAPH_CHECKPOINT_ENABLED=true
LANGGRAPH_CHECKPOINT_BACKEND=memory
AGENT_UNIFIED_PLANNING_TIMEOUT_SECONDS=8
EXTERNAL_CONTEXT_PROVIDER=disabled
TAVILY_API_KEY=
TAVILY_BASE_URL=https://api.tavily.com
TAVILY_TIMEOUT_SECONDS=5
```

Use `postgres` only after `007_langgraph_checkpoint.sql` has been applied.

## Recommendation Signals

`MemoryLoadNode` and `ContextNode` now write `recommendation_signals` into graph state and `chat_sessions.current_state`.

- Memory signals can provide hard filters such as disliked ingredients, soft boosts such as skin type terms, default budget ranges when the turn has no explicit price, and ranking hints such as avoiding high-price products after recent "too expensive" feedback.
- Context signals come from time, client location, weather, and optional `external_context`. They are soft query/explanation boosts only.
- `external_context` is registered through `ToolRegistry` and is disabled unless `EXTERNAL_CONTEXT_PROVIDER=tavily` and `TAVILY_API_KEY` are configured. It must never be used as a product fact source.
- `SearchRequestBuilder` validates and forwards planning-derived `search_products` arguments for ordinary text recommendations. `GuardNode` remains for cart, compare, memory, and image/tool safety paths. Memory/context signals are only allowed when planning explicitly routes through those nodes; they must not silently rewrite normal text search terms.

## Trace Timeline

Trace steps should explain what happened without exposing chain-of-thought. Prefer structured `tool_args` fields:

```json
{
  "input_summary": "读取用户长期偏好和近期记忆",
  "decision": {"requests": 1},
  "next_route": "shopping",
  "signals": {"memory": {"query_boost_terms": ["控油"]}},
  "search_constraints": {"query": "推荐洗面奶 控油", "excluded_terms": ["酒精"]},
  "hit_count": 3
}
```

Planning traces include Hybrid Router fields when available: `route_decision`, `rule_score_breakdown`, `rule_result`, `conflict_logs`, `llm_called`, `llm_timeout`, and `hybrid_router_timing`.

## Verification

Backend:

```powershell
cd backend
D:\Environment\anaconda3\envs\py311\python.exe -m unittest discover -s tests
```

Android Gradle verification is currently skipped unless explicitly requested, because Windows file locks have previously caused Gradle wrapper `AccessDeniedException`.

## Maintenance

- API/SSE changes update `docs/API.md`.
- DB schema changes update `docs/DATABASE.md`.
- Env changes update `backend/.env.example` and `README.md`.
- Do not commit `.env`, tokens, database dumps, keystores, build outputs, or local Gradle caches.
