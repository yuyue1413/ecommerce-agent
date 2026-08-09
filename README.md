# Ecommerce Agent

RAG-based ecommerce shopping Agent with an Android native client, FastAPI backend, PostgreSQL/pgvector product knowledge base, LangGraph orchestration, SSE streaming chat, product cards, compare tables, cart tools, user memory, and debug trace timeline.

本项目是一个电商智能导购 Agent。它可以理解用户的自然语言购物需求，检索真实商品数据，展示 Android 原生商品卡，支持对比、加购、长期偏好记忆、多模态图片检索和可解释 Trace 调试。

## Table Of Contents

- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Environment Setup](#environment-setup)
- [Database Setup](#database-setup)
- [Run The Project](#run-the-project)
- [Verification](#verification)
- [API And Debugging](#api-and-debugging)
- [Documentation](#documentation)
- [Safety Rules](#safety-rules)

## Features

- **Android Native UI**: Kotlin + Jetpack Compose. Chat bubbles, product cards, compare table, and cart UI are rendered natively, not through WebView.
- **SSE v2 Streaming Chat**: `/api/chat/stream` emits `start/status/message/cards/clarification/compare_table/cart_update/trace_ref/done/error`.
- **LangGraph Agent Flow**: `session_id` is used as LangGraph `thread_id`; planning, clarification, tools, rerank, compose, and exit are orchestrated through graph nodes.
- **Hybrid Intent Planning**: `UnifiedPlanningNode` runs a rule-first Hybrid Intent Router before LLM planning. Clear shopping requests can go straight to validated search planning; ambiguous, contextual, image, compare, cart, or subjective requests use LLM-assisted or LLM-primary planning.
- **RAG Product Search**: PostgreSQL + pgvector product chunks and product image vectors power retrieval. Normal text search uses the validated `UnifiedPlanning.search_plan` directly; backend code no longer adds family/category expansion terms or broad cross-category fallback.
- **Verified Product Cards**: Product IDs, names, prices, images, ratings, SKU data, and attributes come from PostgreSQL, RAG evidence, or business APIs.
- **Clarification UI**: Ambiguous shopping requests can return grouped native choices, such as budget and priority.
- **Context References**: Follow-up requests like `第1个`, `第二款`, `这个`, and `刚才那款` resolve against visible product cards.
- **Product Compare**: The Agent can compare selected items and emit a native `compare_table`.
- **Cart Tools**: Logged-in users can add, view, update, or delete cart items through registered backend tools.
- **User Memory**: Long-term preferences are stored by `user_id` in cloud tables and used as soft recommendation signals.
- **Multimodal Search**: Image attachments can be used for same-product or similar-style search with optional visual understanding.
- **Trace Timeline**: When enabled, chat requests emit `trace_ref` and write explainable Agent steps to `agent_traces`.

## Tech Stack

| Layer | Technology |
| --- | --- |
| Android | Kotlin, Jetpack Compose, MVVM/MVI |
| Backend | FastAPI, Pydantic, asyncpg, httpx |
| Agent | LangGraph, registered tools, structured planning |
| Database | Cloud PostgreSQL, pgvector |
| Retrieval | Product knowledge chunks, image vectors, catalog fallback |
| Streaming | SSE v2 envelope |
| Auth And Commerce | JWT, cart, address, order modules |

## Architecture

Backend layers follow:

```text
api -> services -> agent -> repositories
```

Agent orchestration lives in:

```text
backend/app/agent/graph/
```

Registered tools live in:

```text
backend/app/agent/tools/
```

All Agent tools inherit `BaseTool` and are called through `ToolRegistry`. Tools call service-layer functions only; they should not bypass services to write raw SQL.

`SearchRequestBuilder` is the common recommendation bridge between planning and retrieval for both text and image-text shopping. It normalizes taxonomy, cleans terms, splits hard/soft/negative constraints, records a source map, validates `SearchProductsInput`, and then lets `GuardNode` validate the prebuilt request. RAG recall is multi-channel: dense vector, visual-text vector, product image vector, keyword/catalog, exact title/tag, attribute, low-weight expansion, same-category catalog fallback, fusion, and rerank.

Default chat flow:

```text
UnifiedPlanning -> dispatch
  static/out_of_scope -> Compose -> Exit
  general_assistant -> Compose -> Exit
  shopping_text -> SearchRequestBuilder -> Guard -> SearchTool -> Rerank -> Compose -> Exit
  shopping_text with explicit memory preference -> MemoryLoad -> Context/SearchRequestBuilder -> ...
  shopping_image -> ImageUnderstand -> VisualCategoryInfer -> ConstraintMerge -> SearchRequestBuilder -> Guard -> SearchTool -> Rerank -> Compose -> Exit
  cart/compare/memory -> Guard -> Tool -> Compose/optional MemoryWrite -> Exit
```

The planning output is validated by Pydantic before graph dispatch. The Hybrid Intent Router records `route_decision`, `rule_score_breakdown`, conflict logs, and timing metadata. When validation, timeout, or LLM invocation fails, the system can fall back to a usable rule result or deterministic fallback; fallback rules do not default to shopping, and image understanding is enabled only when an image attachment exists.

## Project Structure

```text
.
├── android/             Android native client
├── backend/             FastAPI backend
│   ├── app/
│   │   ├── api/         Top-level router aggregation
│   │   ├── agent/       LangGraph nodes, tools, services, trace logic
│   │   ├── core/        Config, database pool, common errors
│   │   └── modules/     Business modules
│   ├── scripts/         Utility scripts
│   ├── tests/           Backend tests
│   ├── .env.example     Environment variable template
│   └── requirements.txt Python dependencies
├── database/            SQL migrations
├── docs/                API, database, demo, development docs
├── AGENTS.md            Development guardrails
└── README.md
```

Main backend modules:

| Module | Responsibility |
| --- | --- |
| `catalog` | Products, SKUs, images, reviews, ratings |
| `search` | RAG orchestration, recall, fusion scoring, response grouping, embeddings, product chunks, image vectors |
| `chat` | Chat API, SSE events, session state, history |
| `users` | Auth, JWT, profile |
| `memory` | User preferences and Agent memories |
| `commerce` | Cart, addresses, orders |
| `ops` | Health and debug trace APIs |
| `agent/services` | Unified planning, deterministic fallback rules, clarification, compose helpers, trace timeline |

RAG search is split by responsibility:

- `rag_service.py`: search orchestration and degradation stages.
- `rag_recall.py`: text, visual-text, and image recall branches.
- `rag_fusion.py`: hybrid/fusion scoring and metadata matching.
- `rag_response_builder.py`: grouped cards and rating summaries.
- `rag_repository.py` / `rag_chunk_repository.py`: PostgreSQL search and chunk embedding writes.

Normal shopping search is planning-driven. `search_products` arguments are built from `UnifiedPlanningDecision.search_plan` plus runtime defaults such as display limit. `category` is the major catalog category such as `美妆护肤`, `服饰运动`, `数码电子`, or `食品生活`; `subcategory` carries fine categories such as `衬衫`, `洁面`, `手机`, `面霜`, or `防晒`. Image-text requests use the same builder path: visual taxonomy is normalized against catalog config, while colors, bottle shapes, pump/cap/package hints, and other visual packaging attributes remain soft recall/ranking hints instead of hard SKU filters.

## Prerequisites

- Windows PowerShell, macOS shell, or Linux shell
- Python 3.11
- Android Studio for the Android client
- Cloud PostgreSQL with pgvector enabled
- Embedding provider credentials
- OpenAI-compatible LLM provider credentials

The project currently uses cloud PostgreSQL as the source of truth. Do not add local database dependencies for runtime data.

## Environment Setup

### 1. Create Python Environment

Recommended local setup:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If you already use a Conda environment named `py311`:

```powershell
conda activate py311
cd backend
pip install -r requirements.txt
```

### 2. Create `.env`

Copy the template:

```powershell
cd backend
Copy-Item .env.example .env
```

Only edit `backend/.env` for local secrets. Do not commit real `.env`, API keys, tokens, certificates, database dumps, keystores, IDE caches, or build outputs.

### 3. Configure Required Variables

Minimum required configuration:

```env
# Application
APP_ENV=cloud
API_PREFIX=/api

# Cloud PostgreSQL
POSTGRES_HOST=<cloud-postgres-host>
POSTGRES_PORT=5432
POSTGRES_DB=ecommerce_agent
POSTGRES_USER=ecommerce
POSTGRES_PASSWORD=<cloud-postgres-password>

# Auth
JWT_SECRET_KEY=<replace-with-random-secret>

# Embedding
EMBEDDING_PROVIDER=ark
EMBEDDING_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
EMBEDDING_API_KEY=<embedding-api-key>
EMBEDDING_MODEL=doubao-embedding-vision-251215
EMBEDDING_DIMENSIONS=2048

# LLM
LLM_PROVIDER=custom
LLM_BASE_URL=<llm-base-url>
LLM_API_KEY=<llm-api-key>
LLM_MODEL=<llm-model>
LLM_TIMEOUT_SECONDS=60
```

Common optional values:

```env
# Trace
ENABLE_DEBUG_TRACE_API=true

# LangGraph
LANGGRAPH_CHECKPOINT_ENABLED=true
LANGGRAPH_CHECKPOINT_BACKEND=memory
AGENT_UNIFIED_PLANNING_TIMEOUT_SECONDS=8

# Retrieval
RAG_PARALLEL_RECALL_ENABLED=true
RAG_STAGE_TIMEOUT_SECONDS=1.2

# Image understanding
ENABLE_IMAGE_UNDERSTANDING=false
VISION_LLM_BASE_URL=<vision-llm-base-url>
VISION_LLM_API_KEY=<vision-llm-api-key>
VISION_LLM_MODEL=<vision-llm-model>
VISION_LLM_TIMEOUT_SECONDS=8

# External context
EXTERNAL_CONTEXT_PROVIDER=disabled
TAVILY_API_KEY=
TAVILY_BASE_URL=https://api.tavily.com
```

Use `LANGGRAPH_CHECKPOINT_BACKEND=postgres` only after the checkpoint migration has been applied to cloud PostgreSQL.

## Database Setup

Run database migrations manually on the cloud PostgreSQL database. The backend does not auto-migrate production schema on startup.

Important migrations for current Agent features:

```text
database/migrations/006_user_memory.sql
database/migrations/007_langgraph_checkpoint.sql
database/migrations/008_reviews_addresses_orders.sql
database/migrations/009_users_account_nickname.sql
database/migrations/010_address_regions.sql
database/migrations/011_product_faqs_reviews.sql
database/migrations/012_multimodal_product_chunks.sql
database/migrations/013_product_images_vector_index.sql
database/migrations/014_product_chunk_retrieval_facets.sql
```

After applying `010_address_regions.sql`, seed Mainland China address regions once:

```powershell
cd backend
python scripts/seed_address_regions.py --replace
```

`--replace` truncates `address_regions` and cascades to address data, so use it only during migration or intentional reseeding.

## Run The Project

### Run Backend

```powershell
cd backend
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

With Conda `py311`:

```powershell
cd backend
D:\envir\anaconda3\envs\py311\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Health checks:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod "http://127.0.0.1:8000/api/products?page=1&page_size=5"
```

### Run Android

Open `android/` in Android Studio.

For emulator debugging, the app can call:

```text
http://127.0.0.1:8000/
```

If needed, forward the emulator port:

```powershell
adb reverse tcp:8000 tcp:8000
```

You can override the API base URL in `android/local.properties`:

```properties
apiBaseUrl=http://127.0.0.1:8000/
```

Android Gradle verification can be skipped when Windows Gradle wrapper file locks cause `AccessDeniedException`.

## Verification

Backend tests:

```powershell
cd backend
python -m pytest tests -q
```

Targeted Agent tests:

```powershell
cd backend
python -m pytest tests/test_intent_benchmark.py tests/test_agent_merged_planning.py -q
python -m pytest tests/test_unified_planning.py tests/test_agent_graph_runner.py -q
```

LLM availability check:

```powershell
python scripts/check_llm_availability.py
```

Android compile check, when Gradle is not locked:

```powershell
cd android
.\gradlew.bat --no-daemon :app:compileDebugKotlin
```

## API And Debugging

### Chat Stream

```http
POST /api/chat/stream
Accept: text/event-stream
Content-Type: application/json
```

SSE v2 rule:

```json
{"type":"event_name","data":{}}
```

Allowed events:

```text
start/status/message/cards/clarification/compare_table/cart_update/trace_ref/done/error
```

Rules:

- `event:` must equal `data.type`.
- Streaming text uses `message` with `data.content` and `data.mode="delta"`.
- Product cards use `cards`; do not reintroduce legacy `product_cards`.
- Clarification can include both legacy `options` and grouped `groups`.

### Debug Trace

Enable:

```env
ENABLE_DEBUG_TRACE_API=true
```

Query:

```powershell
curl.exe http://127.0.0.1:8000/api/debug/traces/<trace_id>
```

Trace shows Agent timeline steps such as unified planning, guard/tool execution, search constraints, hit counts, latency, and error summaries. It does not expose raw chain-of-thought.

## Documentation

- [API](docs/API.md)
- [Database](docs/DATABASE.md)
- [Development](docs/DEVELOPMENT.md)
- [Demo](docs/DEMO.md)
- [Agent Demo Guide](AGENT_DEMO_GUIDE.md)
- [RAG Retrieval](docs/RAG_RETRIEVAL.md)
- [v1.1 LangGraph Memory Handoff](docs/FEATURE_V1_1_LANGGRAPH_MEMORY.md)

## Safety Rules

- PostgreSQL cloud database is the source of truth.
- Product facts must come from PostgreSQL, RAG evidence, or business APIs.
- LLMs may classify intent, extract parameters, plan, and explain results.
- LLMs may not invent product IDs, names, prices, images, stock, ratings, ingredients, or attributes.
- Cart writes require authenticated user ownership checks.
- Missing fields must be shown as `未提供` or `不确定`.
- Important node/tool steps should write `agent_traces` with explainable summaries, not raw chain-of-thought.
- API/SSE/DB/runtime changes should update this README and relevant files in `docs/`.
