from __future__ import annotations

import argparse
import asyncio
import base64
from dataclasses import dataclass
from io import BytesIO
import json
import sys
from pathlib import Path
from time import perf_counter
from typing import Any


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


try:
    from dotenv import load_dotenv

    load_dotenv(BACKEND_ROOT / ".env")
except Exception:
    pass


import httpx  # noqa: E402
from PIL import Image  # noqa: E402

from app.agent.services.image_understanding_service import (  # noqa: E402
    _chat_completions_endpoint,
    _extract_json_object,
)
from app.core.config import get_settings  # noqa: E402


@dataclass(frozen=True)
class PayloadVariant:
    name: str
    include_system: bool
    include_response_format: bool
    content_shape: str
    image_detail: str | None = None


VARIANTS = [
    PayloadVariant(
        name="project_payload_json_mode",
        include_system=True,
        include_response_format=True,
        content_shape="openai_parts",
    ),
    PayloadVariant(
        name="project_payload_no_json_mode",
        include_system=True,
        include_response_format=False,
        content_shape="openai_parts",
    ),
    PayloadVariant(
        name="minimal_parts_json_mode",
        include_system=False,
        include_response_format=True,
        content_shape="openai_parts",
    ),
    PayloadVariant(
        name="minimal_parts_no_json_mode",
        include_system=False,
        include_response_format=False,
        content_shape="openai_parts",
    ),
    PayloadVariant(
        name="minimal_parts_low_detail_no_json_mode",
        include_system=False,
        include_response_format=False,
        content_shape="openai_parts",
        image_detail="low",
    ),
    PayloadVariant(
        name="string_content_with_markdown_image",
        include_system=False,
        include_response_format=False,
        content_shape="markdown_image",
    ),
]


def _ensure_utf8_stdout() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass


def _mask_secret(value: str) -> str:
    if not value:
        return "<missing>"
    if len(value) <= 8:
        return "***"
    return f"{value[:4]}...{value[-4:]}"


def _safe_text(value: str, *, limit: int = 1200) -> str:
    text = str(value or "")
    return text[:limit]


def _image_path_to_data_url(
    path: Path,
    *,
    max_side: int,
    quality: int,
    reencode: bool,
) -> tuple[str, dict[str, Any]]:
    if not reencode:
        raw = path.read_bytes()
        data_url = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
        with Image.open(path) as image:
            original_size = image.size
            image_format = image.format
        return data_url, {
            "path": str(path),
            "encoding": "raw_file_bytes",
            "original_size": {"width": original_size[0], "height": original_size[1]},
            "encoded_size": {"width": original_size[0], "height": original_size[1]},
            "image_format": image_format,
            "jpeg_bytes": len(raw),
            "data_url_chars": len(data_url),
        }

    with Image.open(path) as image:
        original_size = image.size
        image = image.convert("RGB")
        image.thumbnail((max_side, max_side))
        output = BytesIO()
        image.save(output, format="JPEG", quality=quality, optimize=True)
    raw = output.getvalue()
    data_url = "data:image/jpeg;base64," + base64.b64encode(raw).decode("ascii")
    return data_url, {
        "path": str(path),
        "encoding": "pil_reencoded_jpeg",
        "original_size": {"width": original_size[0], "height": original_size[1]},
        "encoded_size": {"width": image.size[0], "height": image.size[1]},
        "jpeg_bytes": len(raw),
        "data_url_chars": len(data_url),
    }


def _build_messages(*, variant: PayloadVariant, image_url: str, message: str) -> list[dict[str, Any]]:
    system_message = {
        "role": "system",
        "content": (
            "You extract visual retrieval hints for an ecommerce shopping RAG system. "
            "Return JSON only. The JSON must include visual_terms and intent."
        ),
    }
    project_text = json.dumps(
        {
            "user_message": message,
            "task": "Extract recall-only visual signals from the attached product/style images.",
            "schema": {
                "visual_terms": ["short Chinese visual recall words"],
                "intent": "same_product|similar_style|visual_attribute|none",
                "image_intent": "same_product|similar_style|visual_attribute|null",
                "same_product_likelihood": "0..1",
                "style_summary": "short Chinese summary",
            },
        },
        ensure_ascii=False,
    )
    minimal_text = 'Return only JSON: {"visual_terms":["商品"],"intent":"same_product"}.'

    if variant.content_shape == "markdown_image":
        user_content: str | list[dict[str, Any]] = f"{minimal_text}\n\n![image]({image_url})"
    else:
        image_part: dict[str, Any] = {"type": "image_url", "image_url": {"url": image_url}}
        if variant.image_detail:
            image_part["image_url"]["detail"] = variant.image_detail
        user_content = [
            {"type": "text", "text": project_text if variant.include_system else minimal_text},
            image_part,
        ]

    messages = []
    if variant.include_system:
        messages.append(system_message)
    messages.append({"role": "user", "content": user_content})
    return messages


def _build_payload(*, variant: PayloadVariant, image_url: str, message: str, max_tokens: int) -> dict[str, Any]:
    settings = get_settings()
    payload: dict[str, Any] = {
        "model": settings.vision_llm_model,
        "messages": _build_messages(variant=variant, image_url=image_url, message=message),
        "temperature": 0,
        "stream": False,
        "max_tokens": max_tokens,
    }
    if variant.include_response_format:
        payload["response_format"] = {"type": "json_object"}
    return payload


def _parse_response(payload: dict[str, Any]) -> dict[str, Any]:
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        return {"parse_ok": False, "parse_error": "missing choices"}
    message = choices[0].get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        return {"parse_ok": False, "parse_error": "missing message.content", "message_keys": sorted(message.keys())}
    try:
        extracted = _extract_json_object(content)
        parsed_json = json.loads(extracted)
    except Exception as exc:
        return {
            "parse_ok": False,
            "parse_error": f"{type(exc).__name__}: {str(exc)[:200]}",
            "content_preview": _safe_text(content, limit=500),
        }
    return {
        "parse_ok": True,
        "content_preview": _safe_text(content, limit=500),
        "parsed_json": parsed_json,
        "message_keys": sorted(message.keys()),
    }


async def _post_variant(
    *,
    client: httpx.AsyncClient,
    endpoint: str,
    headers: dict[str, str],
    variant: PayloadVariant,
    image_url: str,
    message: str,
    max_tokens: int,
) -> dict[str, Any]:
    payload = _build_payload(variant=variant, image_url=image_url, message=message, max_tokens=max_tokens)
    started = perf_counter()
    try:
        response = await client.post(endpoint, headers=headers, json=payload)
        latency_ms = round((perf_counter() - started) * 1000)
    except Exception as exc:  # noqa: BLE001 - diagnostic script should show the real failure.
        return {
            "variant": variant.name,
            "ok": False,
            "latency_ms": round((perf_counter() - started) * 1000),
            "exception": type(exc).__name__,
            "error": _safe_text(str(exc), limit=500),
            "request": _request_summary(payload),
        }

    body = response.text
    result: dict[str, Any] = {
        "variant": variant.name,
        "ok": response.status_code < 400,
        "status_code": response.status_code,
        "latency_ms": latency_ms,
        "request": _request_summary(payload),
        "response_preview": _safe_text(body),
    }
    if response.status_code < 400:
        try:
            result["response_json"] = _parse_response(response.json())
        except Exception as exc:  # noqa: BLE001
            result["response_json"] = {
                "parse_ok": False,
                "parse_error": f"{type(exc).__name__}: {str(exc)[:200]}",
            }
    return result


def _request_summary(payload: dict[str, Any]) -> dict[str, Any]:
    messages = payload.get("messages") or []
    user = messages[-1] if messages else {}
    content = user.get("content")
    if isinstance(content, list):
        content_shape = [part.get("type") for part in content if isinstance(part, dict)]
    else:
        content_shape = type(content).__name__
    return {
        "has_system": bool(messages and messages[0].get("role") == "system"),
        "has_response_format": "response_format" in payload,
        "content_shape": content_shape,
        "max_tokens": payload.get("max_tokens"),
    }


def _summarize_root_cause(results: list[dict[str, Any]]) -> list[str]:
    lines: list[str] = []
    json_mode_failures = [
        item
        for item in results
        if item.get("request", {}).get("has_response_format") and not item.get("ok")
    ]
    json_mode_successes = [
        item
        for item in results
        if item.get("request", {}).get("has_response_format") and item.get("ok")
    ]
    no_json_successes = [
        item
        for item in results
        if not item.get("request", {}).get("has_response_format") and item.get("ok")
    ]
    status_400 = [item for item in results if item.get("status_code") == 400]
    timeouts = [item for item in results if item.get("exception") in {"ReadTimeout", "TimeoutError"}]
    slow_successes = [item for item in results if item.get("ok") and int(item.get("latency_ms") or 0) > 8000]

    if status_400:
        lines.append(
            "存在 400 Bad Request，错误体为 messages illegal / Unexpected item type in content；"
            "同类 payload 又有成功样本，说明当前供应商/模型的多模态网关对 image_url content 存在间歇性或条件敏感校验失败。"
        )
    if json_mode_failures and json_mode_successes:
        lines.append(
            "response_format=json_object 不是必然失败，但会参与失败组合；生产代码应在任意多模态 400 后去掉 response_format 重试，"
            "不能只匹配 response_format not supported 这类错误文案。"
        )
    elif json_mode_failures and no_json_successes:
        lines.append(
            "不带 response_format 有成功样本而带 JSON mode 有失败样本；该模型/供应商对多模态 JSON mode 兼容性不稳定。"
        )
    if timeouts:
        lines.append(
            "存在 ReadTimeout/TimeoutError；说明该模型首 token 或整次响应慢，脚本/节点的短超时会把它记为 vision_llm_timeout。"
        )
    if slow_successes:
        slow_values = [int(item.get("latency_ms") or 0) for item in slow_successes]
        lines.append(
            f"成功请求耗时范围约 {min(slow_values)}-{max(slow_values)} ms，明显高于 debug_search_chain 的 8 秒 ImageUnderstandNode 超时。"
        )
    if not no_json_successes:
        lines.append(
            "未发现不带 response_format 的成功多模态请求；需要检查模型是否支持 image_url 多模态输入或图片格式是否被供应商接受。"
        )

    parse_failures = [
        item
        for item in results
        if item.get("ok") and not item.get("response_json", {}).get("parse_ok")
    ]
    if parse_failures:
        lines.append(
            "部分 200 响应无法直接解析为 JSON；去掉 JSON mode 后必须依赖 prompt 和 _extract_json_object 容错解析。"
        )
    if not lines:
        lines.append("本轮矩阵没有复现明显失败，请提高 --timeout 或增加 --repeat 继续观察。")
    return lines


def _write_markdown(path: Path, report: dict[str, Any]) -> None:
    lines = [
        "# Vision LLM Payload Diagnosis",
        "",
        "## Config",
        "```json",
        json.dumps(report["config"], ensure_ascii=False, indent=2),
        "```",
        "",
        "## Image Inputs",
        "```json",
        json.dumps(report["images"], ensure_ascii=False, indent=2),
        "```",
        "",
        "## Root Cause Summary",
    ]
    lines.extend(f"- {line}" for line in report["root_cause_summary"])
    lines.extend(["", "## Matrix Results", ""])

    for item in report["results"]:
        lines.append(f"### {item.get('image_name')} / {item.get('variant')}")
        lines.append("```json")
        lines.append(json.dumps(item, ensure_ascii=False, indent=2))
        lines.append("```")
        lines.append("")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines), encoding="utf-8")


async def main() -> None:
    _ensure_utf8_stdout()
    parser = argparse.ArgumentParser(description="Diagnose configured vision LLM multimodal payload compatibility.")
    parser.add_argument(
        "--image-path",
        action="append",
        default=[],
        help="Local image path. Repeat to test multiple images. Defaults to backend/var/1.jpg,2.jpg,3.jpg when present.",
    )
    parser.add_argument("--message", default="找一找图片中的同款商品", help="User message included in the vision prompt.")
    parser.add_argument("--timeout", type=float, default=35.0, help="Per-request HTTP timeout seconds.")
    parser.add_argument("--max-tokens", type=int, default=256, help="Max tokens for each probe request.")
    parser.add_argument("--max-side", type=int, default=768, help="Max image side before base64 encoding.")
    parser.add_argument("--jpeg-quality", type=int, default=78, help="JPEG quality for local image data URLs.")
    parser.add_argument("--repeat", type=int, default=1, help="Repeat the full matrix to expose transient failures.")
    parser.add_argument(
        "--raw",
        action="store_true",
        help="Use original image bytes in data URLs instead of PIL re-encoding/compressing first.",
    )
    parser.add_argument("--json-output", default=str(BACKEND_ROOT / "var" / "vision_llm_diagnosis.json"))
    parser.add_argument("--md-output", default=str(BACKEND_ROOT / "var" / "vision_llm_diagnosis.md"))
    args = parser.parse_args()

    settings = get_settings()
    image_paths = [Path(value).expanduser() for value in args.image_path]
    if not image_paths:
        image_paths = [BACKEND_ROOT / "var" / name for name in ("1.jpg", "2.jpg", "3.jpg")]
    image_paths = [path.resolve() for path in image_paths if path.expanduser().resolve().exists()]
    if not image_paths:
        raise SystemExit("No image files found. Provide --image-path.")

    endpoint = _chat_completions_endpoint(settings.vision_llm_base_url)
    headers = {
        "Authorization": f"Bearer {settings.vision_llm_api_key}",
        "Content-Type": "application/json",
    }
    image_data: list[dict[str, Any]] = []
    for path in image_paths:
        data_url, metadata = _image_path_to_data_url(
            path,
            max_side=args.max_side,
            quality=args.jpeg_quality,
            reencode=not args.raw,
        )
        image_data.append({"name": path.name, "data_url": data_url, "metadata": metadata})

    results: list[dict[str, Any]] = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(float(args.timeout))) as client:
        for round_index in range(max(1, args.repeat)):
            for image in image_data:
                for variant in VARIANTS:
                    item = await _post_variant(
                        client=client,
                        endpoint=endpoint,
                        headers=headers,
                        variant=variant,
                        image_url=image["data_url"],
                        message=args.message,
                        max_tokens=args.max_tokens,
                    )
                    item["round"] = round_index + 1
                    item["image_name"] = image["name"]
                    results.append(item)
                    status = item.get("status_code", item.get("exception", "unknown"))
                    parse_ok = item.get("response_json", {}).get("parse_ok")
                    print(
                        f"[{image['name']}][{variant.name}] "
                        f"ok={item.get('ok')} status={status} latency_ms={item.get('latency_ms')} parse_ok={parse_ok}"
                    )

    report = {
        "config": {
            "vision_llm_base_url": settings.vision_llm_base_url,
            "endpoint": endpoint,
            "vision_llm_model": settings.vision_llm_model,
            "vision_llm_timeout_seconds": settings.vision_llm_timeout_seconds,
            "enable_image_understanding": settings.enable_image_understanding,
            "vision_llm_api_key": _mask_secret(settings.vision_llm_api_key),
            "script_timeout_seconds": args.timeout,
            "max_tokens": args.max_tokens,
        },
        "images": [item["metadata"] for item in image_data],
        "results": results,
        "root_cause_summary": _summarize_root_cause(results),
    }

    json_path = Path(args.json_output)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_markdown(Path(args.md_output), report)

    print("\nRoot cause summary:")
    for line in report["root_cause_summary"]:
        print(f"- {line}")
    print(f"\nJSON report: {json_path.resolve()}")
    print(f"Markdown report: {Path(args.md_output).resolve()}")


if __name__ == "__main__":
    asyncio.run(main())
