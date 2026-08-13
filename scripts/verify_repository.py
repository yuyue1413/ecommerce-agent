#!/usr/bin/env python3
"""Validate that the public repository is self-contained and safe to publish."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
MAX_TRACKED_FILE_BYTES = 5 * 1024 * 1024

FORBIDDEN_PREFIXES = (
    "backend/var/",
    "local-artifacts/",
    ".gradle/",
    ".idea/",
    ".vscode/",
)
FORBIDDEN_PARTS = {"__pycache__", ".pytest_cache", ".ruff_cache", "build"}
FORBIDDEN_SUFFIXES = {
    ".aab",
    ".apk",
    ".backup",
    ".dump",
    ".jks",
    ".keystore",
    ".p12",
    ".pem",
    ".sqlite",
    ".sqlite3",
}
ALLOWED_ENV_FILES = {".env.example"}

MARKDOWN_LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
HIGH_CONFIDENCE_SECRET_PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[opsu]_[A-Za-z0-9]{30,}\b"),
    "OpenAI-style key": re.compile(r"\bsk-[A-Za-z0-9_-]{32,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
}


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=ROOT,
        check=True,
        capture_output=True,
    )
    return [Path(item.decode("utf-8")) for item in result.stdout.split(b"\0") if item]


def validate_paths(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    for relative in paths:
        normalized = relative.as_posix()
        parts = set(relative.parts)
        name = relative.name.lower()
        suffix = relative.suffix.lower()

        if normalized.startswith(FORBIDDEN_PREFIXES) or parts & FORBIDDEN_PARTS:
            errors.append(f"禁止跟踪的生成/运行时路径：{normalized}")
        if suffix in FORBIDDEN_SUFFIXES:
            errors.append(f"禁止跟踪的二进制或数据文件：{normalized}")
        if name == "local.properties" or (name.startswith(".env") and name not in ALLOWED_ENV_FILES):
            errors.append(f"禁止跟踪的本机配置：{normalized}")

        absolute = ROOT / relative
        if absolute.is_file() and absolute.stat().st_size > MAX_TRACKED_FILE_BYTES:
            errors.append(f"跟踪文件超过 5 MiB：{normalized}")
    return errors


def validate_markdown_links(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    for relative in paths:
        if relative.suffix.lower() != ".md":
            continue
        absolute = ROOT / relative
        text = absolute.read_text(encoding="utf-8")
        for match in MARKDOWN_LINK.finditer(text):
            raw_target = match.group(1).strip().strip("<>")
            if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:")):
                continue
            file_target = unquote(raw_target.split("#", 1)[0])
            if not file_target:
                continue
            resolved = (absolute.parent / file_target).resolve()
            try:
                resolved.relative_to(ROOT)
            except ValueError:
                errors.append(f"Markdown 链接越出仓库：{relative.as_posix()} -> {raw_target}")
                continue
            if not resolved.exists():
                errors.append(f"Markdown 链接失效：{relative.as_posix()} -> {raw_target}")
    return errors


def validate_secrets(paths: list[Path]) -> list[str]:
    errors: list[str] = []
    text_suffixes = {".env", ".json", ".jsonl", ".kt", ".kts", ".md", ".properties", ".py", ".sql", ".toml", ".txt", ".yaml", ".yml"}
    for relative in paths:
        absolute = ROOT / relative
        if not absolute.is_file() or (relative.suffix.lower() not in text_suffixes and relative.name != ".env.example"):
            continue
        try:
            text = absolute.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for label, pattern in HIGH_CONFIDENCE_SECRET_PATTERNS.items():
            if pattern.search(text):
                errors.append(f"疑似 {label}：{relative.as_posix()}")
    return errors


def main() -> int:
    try:
        paths = tracked_files()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"无法读取 Git 文件列表：{exc}", file=sys.stderr)
        return 2

    errors = [
        *validate_paths(paths),
        *validate_markdown_links(paths),
        *validate_secrets(paths),
    ]
    if errors:
        print("仓库发布检查失败：", file=sys.stderr)
        for error in sorted(set(errors)):
            print(f"- {error}", file=sys.stderr)
        return 1

    print(f"仓库发布检查通过：已检查 {len(paths)} 个跟踪文件。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
