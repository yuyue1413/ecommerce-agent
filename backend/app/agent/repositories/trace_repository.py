import json

from app.core.database import get_database_pool
from app.core.errors import DatabaseUnavailableError
from app.agent.schemas.trace import AgentTraceStep


async def insert_agent_trace_step(step: AgentTraceStep) -> None:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        await connection.execute(
            """
            INSERT INTO agent_traces (
                trace_id, session_id, message_id, user_id, step_name, intent, status,
                tool_name, tool_args, observation_summary, prompt_tokens, completion_tokens,
                latency_ms, error_code, error_message
            )
            VALUES (
                $1, $2, $3, $4, $5, $6, $7,
                $8, $9::jsonb, $10, $11, $12,
                $13, $14, $15
            )
            """,
            step.trace_id,
            step.session_id,
            step.message_id,
            step.user_id,
            step.step_name,
            step.intent,
            step.status,
            step.tool_name,
            json.dumps(step.tool_args, ensure_ascii=False, default=str),
            step.observation_summary,
            step.prompt_tokens,
            step.completion_tokens,
            step.latency_ms,
            step.error_code,
            step.error_message,
        )


async def fetch_agent_trace_steps(trace_id: str) -> list[dict]:
    pool = await get_database_pool()
    if pool is None:
        raise DatabaseUnavailableError("Database is unavailable")

    async with pool.acquire() as connection:
        rows = await connection.fetch(
            """
            SELECT
                trace_id, session_id, message_id, user_id, step_name, intent, status,
                tool_name, tool_args, observation_summary, prompt_tokens, completion_tokens,
                latency_ms, error_code, error_message, created_at
            FROM agent_traces
            WHERE trace_id = $1
            ORDER BY created_at ASC, id ASC
            """,
            trace_id,
        )
    return [dict(row) for row in rows]
