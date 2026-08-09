from __future__ import annotations

import argparse
import asyncio
import json
import sys
import traceback
from pathlib import Path
from time import perf_counter
from typing import Any


# Allow running this script directly from the project root or backend/scripts.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_ROOT / ".env")
except Exception:
    pass


from app.agent.services.llm_service import LLMUnavailableError, get_llm_client  # noqa: E402
from app.agent.services.planning.service import plan_message_with_unified_llm  # noqa: E402
from app.core.config import get_settings  # noqa: E402


def _mask_secret(value: str) -> str:
    if not value:
        return "<missing>"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _client_config(client: Any) -> dict[str, Any]:
    settings = get_settings()
    api_key = str(getattr(client, "api_key", settings.llm_api_key) or "")
    return {
        "provider": getattr(client, "provider", settings.llm_provider),
        "base_url": getattr(client, "base_url", settings.llm_base_url) or "<missing>",
        "model": getattr(client, "model", settings.llm_model) or "<missing>",
        "api_key": _mask_secret(api_key),
        "timeout_seconds": getattr(client, "timeout_seconds", settings.llm_timeout_seconds),
    }


async def _check_complete_json() -> bool:
    client = get_llm_client()
    print("[1] LLM config:")
    print(json.dumps(_client_config(client), ensure_ascii=False, indent=2))

    messages = [
        {
            "role": "system",
            "content": "You are an availability checker. Return only a JSON object.",
        },
        {
            "role": "user",
            "content": 'Return exactly this JSON shape: {"ok": true, "service": "llm", "answer": 4}',
        },
    ]

    print("\n[2] Calling get_llm_client().complete_json(...)")
    started = perf_counter()
    try:
        payload = await client.complete_json(messages)
    except LLMUnavailableError as exc:
        print(f"[FAIL] LLMUnavailableError: {exc}")
        return False
    except Exception as exc:  # noqa: BLE001 - diagnostic script should show the real failure.
        print(f"[FAIL] Unexpected error: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return False

    latency_ms = round((perf_counter() - started) * 1000)
    print(f"[OK] complete_json returned in {latency_ms} ms:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return True


async def _check_unified_planning(message: str) -> bool:
    print("\n[3] Calling plan_message_with_unified_llm(...) used by UnifiedPlanningNode")
    print(f"    message: {message}")
    started = perf_counter()
    try:
        result = await plan_message_with_unified_llm(
            message=message,
            previous_state={},
            llm_complete_json=get_llm_client().complete_json,
        )
    except Exception as exc:  # noqa: BLE001 - diagnostic script should show the real failure.
        print(f"[FAIL] plan_message_with_llm raised: {type(exc).__name__}: {exc}")
        traceback.print_exc()
        return False

    latency_ms = round((perf_counter() - started) * 1000)
    payload = {
        "source": result.source,
        "fallback_reason": result.fallback_reason,
        "unified_planning": result.decision.model_dump(mode="json"),
        "router": result.router_decision.model_dump(mode="json"),
        "analysis_intent": result.analysis.get("intent"),
        "rewrite_source": result.search_rewrite.get("source"),
        "planning_error": result.search_rewrite.get("planning_error"),
    }
    print(f"[OK] plan_message_with_unified_llm returned in {latency_ms} ms:")
    print(json.dumps(payload, ensure_ascii=False, indent=2))

    if str(result.source).endswith("fallback"):
        print(
            "[WARN] Unified planning used deterministic fallback. Check the LLM warning logs above for the failure reason."
        )
        return False
    print("[OK] Unified planning source indicates LLM/hot-cache path instead of fallback.")
    return True


async def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check whether the configured LLM and UnifiedPlanningNode LLM path are available."
    )
    parser.add_argument(
        "--message",
        default="帮我推荐一件适合通勤的衬衫",
        help="Message used to exercise unified planning after the low-level LLM check.",
    )
    parser.add_argument(
        "--router-message",
        dest="message",
        help="Deprecated alias of --message.",
    )
    parser.add_argument(
        "--skip-planning",
        action="store_true",
        help="Skip plan_message_with_unified_llm, the chat planning check.",
    )
    args = parser.parse_args()

    llm_ok = await _check_complete_json()
    planning_ok = True if args.skip_planning else await _check_unified_planning(args.message)

    print("\n[4] Summary:")
    print(f"    llm_complete_json: {'PASS' if llm_ok else 'FAIL'}")
    if not args.skip_planning:
        print(f"    unified_planning_llm_path: {'PASS' if planning_ok else 'FAIL'}")

    raise SystemExit(0 if llm_ok and planning_ok else 1)


if __name__ == "__main__":
    asyncio.run(main())
