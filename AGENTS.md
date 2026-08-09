# AGENTS.md

## Project

RAG-based ecommerce shopping Agent.

- Android Native: Kotlin, Compose, MVVM/MVI. Do not replace native UI with WebView/H5.
- Backend: FastAPI + PostgreSQL + pgvector.
- Chat: `/api/chat/stream` uses SSE v2 envelope.
- Database: cloud PostgreSQL is the source of truth. Do not add local DB dependencies.

## Architecture

- Backend layers: `api -> services -> agent -> repositories`.
- `chat_service.py` is the thin SSE/session/trace entrypoint.
- Agent orchestration lives in `backend/app/agent/graph/` and must use LangGraph as the primary runner.
- Registered tools live in `backend/app/agent/tools/`; all tools inherit `BaseTool` and are called through `ToolRegistry`.
- Tools call service-layer functions only. Do not bypass services to write raw SQL from tools.

## SSE v2

Every chat event must use:

```json
{"type":"event_name","data":{}}
```

Allowed events:

`start/status/message/cards/clarification/compare_table/cart_update/trace_ref/done/error`

Rules:

- `event:` must equal `data.type`.
- Streaming text uses `message` with `data.content` and `data.mode="delta"`.
- Product cards use `cards`; do not reintroduce legacy `product_cards`.
- Clarification can include both legacy `options` and grouped `groups` for Android native choice UI.

## Agent Guardrails

- Product IDs, names, prices, images, stock, and attributes must come from PostgreSQL, RAG evidence, or business APIs.
- LLMs may classify intent, extract parameters, plan, and explain results. They may not invent product facts or execute unregistered tools.
- Tool inputs must pass Pydantic validation.
- Cart writes require authenticated user ownership checks.
- Missing fields must be shown as `未提供` or `不确定`; never guess.
- Every important node/tool step should write `agent_traces`; traces show explainable summaries, not raw chain-of-thought.

## Memory

- Logged-in chat history is stored in cloud `chat_sessions/chat_messages`.
- Guest chat history stays in Android local JSON.
- Long-term user memory uses `user_preferences/agent_memories` and must be isolated by `user_id`.
- Short-term graph state uses LangGraph `thread_id=session_id`.

## Maintenance

- API/SSE/DB/runtime changes must update `README.md` and the relevant `docs/` file.
- New env vars must update `backend/.env.example`; never edit only local `.env`.
- Do not commit `.env`, keys, tokens, certificates, DB dumps, keystores, IDE caches, or build outputs.
- After key changes, run backend tests and check `git status --short`.
