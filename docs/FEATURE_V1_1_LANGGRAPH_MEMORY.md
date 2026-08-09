# v1.1 LangGraph Memory Handoff

v1.1 moves the Agent from a custom linear fallback runner to a LangGraph-primary flow with checkpoint-backed `thread_id=session_id`, choice-based `interrupt/resume`, user-scoped memory, and scene context tools.

## Cloud SQL

Run these migrations manually on the cloud PostgreSQL database:

```text
database/migrations/006_user_memory.sql
database/migrations/007_langgraph_checkpoint.sql
```

`006_user_memory.sql` creates:

- `user_preferences`: long-term semantic preferences keyed by `user_id + key`.
- `agent_memories`: episodic summaries, optionally scoped by `session_id`.

`007_langgraph_checkpoint.sql` creates the checkpoint tables used by `langgraph-checkpoint-postgres`.

## Agent Flow

```text
Analyze -> MemoryLoad -> Context -> Clarify -> Route -> Guard -> Tool -> MemoryWrite -> Compose -> Exit
```

- `Clarify` uses LangGraph `interrupt()`.
- Clarification follow-up requests use `Command(resume=...)` with the same `session_id`.
- Tools are still invoked through `ToolRegistry`.
- Long-term memory stays in business tables; checkpoint stores short-term thread state.

## Clarification Event

```json
{
  "type": "clarification",
  "data": {
    "question": "我需要先确认预算和要求，帮你推荐更合适的手机。",
    "options": ["2000以内", "2000-4000", "追求性能", "追求美观"],
    "groups": [
      {
        "id": "budget",
        "title": "预算",
        "options": [
          {"id": "under_2000", "label": "2000以内", "value": "预算2000以内"},
          {"id": "2000_4000", "label": "2000-4000", "value": "预算2000到4000"},
          {"id": "custom", "label": "自定义", "custom": true}
        ]
      },
      {
        "id": "priority",
        "title": "要求",
        "options": [
          {"id": "performance", "label": "追求性能", "value": "更看重性能"},
          {"id": "appearance", "label": "追求美观", "value": "更看重外观和手感"},
          {"id": "custom", "label": "自定义", "custom": true}
        ]
      }
    ],
    "allow_custom": true
  }
}
```

## Preference APIs

- `GET /api/users/me/preferences`
- `PUT /api/users/me/preferences/{key}`
- `DELETE /api/users/me/preferences/{key}`

All preference APIs require bearer auth and only access the current user.

## Verification

Backend:

```powershell
cd backend
D:\Environment\anaconda3\envs\py311\python.exe -m unittest discover -s tests
```

Android Gradle verification is skipped unless explicitly requested because Windows Gradle wrapper file locks have caused `AccessDeniedException`.
