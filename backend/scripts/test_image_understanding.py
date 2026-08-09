from __future__ import annotations

import argparse
import asyncio
import base64
import json
import mimetypes
import sys
import traceback
from pathlib import Path
from time import perf_counter
from typing import Any


# 让脚本可以从 backend/scripts 目录正确 import app.*
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


try:
    from dotenv import load_dotenv

    load_dotenv(PROJECT_ROOT / ".env")
except Exception:
    pass


from app.agent.services.image_understanding_service import understand_product_images  # noqa: E402


def image_path_to_data_url(image_path: str) -> str:
    """
    将本地图片压缩成较小 JPEG 后转成 data URL。
    避免原图太大导致视觉模型 ReadTimeout。
    """
    import base64
    from io import BytesIO
    from pathlib import Path

    from PIL import Image

    path = Path(image_path).expanduser().resolve()
    if not path.exists():
        raise FileNotFoundError(f"图片不存在: {path}")

    image = Image.open(path).convert("RGB")

    max_side = 1024
    width, height = image.size
    scale = min(max_side / max(width, height), 1.0)

    if scale < 1.0:
        new_size = (int(width * scale), int(height * scale))
        image = image.resize(new_size)

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=80, optimize=True)

    encoded = base64.b64encode(buffer.getvalue()).decode("utf-8")
    data_url = f"data:image/jpeg;base64,{encoded}"

    print(f"[DEBUG] 原图尺寸: {width}x{height}")
    print(f"[DEBUG] 压缩后尺寸: {image.size[0]}x{image.size[1]}")
    print(f"[DEBUG] 压缩后大小: {len(buffer.getvalue()) / 1024:.1f} KB")
    print(f"[DEBUG] data_url prefix: {data_url[:40]}...")

    return data_url


async def check_url_reachable(url: str) -> None:
    """
    先检查图片 URL 在当前运行环境里能不能访问。
    注意：这里只能证明“当前脚本所在进程”能访问 URL。
    如果视觉模型是远程服务，远程服务仍然可能访问不了 127.0.0.1。
    """
    try:
        import httpx
    except ImportError:
        print("[WARN] 未安装 httpx，跳过 URL 可访问性检查。可执行: pip install httpx")
        return

    print("\n[1] 检查图片 URL 可访问性...")
    try:
        async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
            resp = await client.get(url)
            content_type = resp.headers.get("content-type", "")
            print(f"    status_code: {resp.status_code}")
            print(f"    content_type: {content_type}")
            print(f"    content_length: {len(resp.content)} bytes")

            if resp.status_code >= 400:
                print("    [FAIL] 图片 URL 返回错误状态码。")
            elif not content_type.startswith("image/"):
                print("    [WARN] content-type 不是 image/*，请确认接口是否返回真实图片。")
            else:
                print("    [OK] 当前脚本环境可以访问该图片 URL。")
    except Exception as exc:
        print(f"    [FAIL] 当前脚本环境访问图片 URL 失败: {type(exc).__name__}: {exc}")


def print_result(result: dict[str, Any], latency_ms: int) -> None:
    print("\n[3] 视觉理解返回结果:")
    print(json.dumps(result, ensure_ascii=False, indent=2))

    print("\n[4] 关键字段检查:")
    print(f"    latency_ms: {latency_ms}")
    print(f"    enabled: {result.get('enabled')}")
    print(f"    used: {result.get('used')}")
    print(f"    reason: {result.get('reason')}")
    print(f"    error_code: {result.get('error_code')}")
    print(f"    visual_terms: {result.get('visual_terms')}")
    print(f"    visual_attributes: {result.get('visual_attributes')}")
    print(f"    style_summary: {result.get('style_summary')}")
    print(f"    image_intent: {result.get('image_intent')}")
    print(f"    same_product_likelihood: {result.get('same_product_likelihood')}")

    used = bool(result.get("used"))
    visual_terms = result.get("visual_terms") or []
    reason = result.get("reason")
    error_code = result.get("error_code")

    print("\n[5] 测试结论:")
    if used and visual_terms:
        print("    [PASS] 视觉大模型工作正常，并成功提取 visual_terms。")
    elif used and not visual_terms:
        print("    [WARN] 视觉大模型被调用了，但没有提取到 visual_terms。请检查 prompt 或解析逻辑。")
    elif reason == "vision_llm_failed":
        print("    [FAIL] 视觉大模型调用失败。")
        print(f"           error_code={error_code}")
        print("           重点检查 API Key、Base URL、代理、网络连通性、图片 URL 是否可被模型服务访问。")
    else:
        print("    [FAIL] 视觉理解没有真正执行。")
        print("           请检查 enabled 配置、image_refs、服务内部条件判断。")


async def main() -> None:
    parser = argparse.ArgumentParser(description="测试视觉大模型 image_understanding_service 是否可用")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--image-url", help="图片 URL，例如 http://127.0.0.1:8000/api/chat/attachments/xxx")
    group.add_argument("--image-path", help="本地图片路径，会转成 data URL 传入 vision service")

    parser.add_argument(
        "--message",
        default="找一找图片中的商品",
        help="模拟用户消息",
    )
    parser.add_argument(
        "--skip-url-check",
        action="store_true",
        help="跳过 URL 可访问性检查",
    )

    args = parser.parse_args()

    if args.image_url:
        image_ref = args.image_url
        if not args.skip_url_check:
            await check_url_reachable(image_ref)
    else:
        image_ref = image_path_to_data_url(args.image_path)
        print("[1] 已将本地图片转换为 data URL。")
        print("    注意：如果你的 image_understanding_service 不支持 data URL，请改用 --image-url。")

    print("\n[2] 开始调用 understand_product_images...")
    started = perf_counter()

    try:
        result = await understand_product_images(
            user_message=args.message,
            image_refs=[image_ref],
        )
    except Exception as exc:
        latency_ms = round((perf_counter() - started) * 1000)
        print("\n[FAIL] understand_product_images 抛出未捕获异常:")
        print(f"    latency_ms: {latency_ms}")
        print(f"    exception: {type(exc).__name__}: {exc}")
        print("\nTraceback:")
        traceback.print_exc()
        raise SystemExit(1)

    latency_ms = round((perf_counter() - started) * 1000)
    print_result(result, latency_ms)

    if not result.get("used") or result.get("reason") == "vision_llm_failed":
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())