from __future__ import annotations

from collections import OrderedDict
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
import re
import time
import unicodedata
from typing import Any


_COMMON_QUERY_WORDS = [
    "请帮我",
    "帮我",
    "给我",
    "可以",
    "麻烦",
    "推荐一下",
    "推荐几款",
    "推荐一款",
    "推荐",
    "找一下",
    "找一款",
    "找",
    "想买",
    "看看",
    "有没有",
    "需要",
    "一下",
]


@dataclass(slots=True)
class _CacheEntry:
    value: Any
    expires_at: float


class TTLCache:
    def __init__(self, *, max_size: int, default_ttl_seconds: float) -> None:
        self.max_size = max(1, int(max_size))
        self.default_ttl_seconds = max(0.1, float(default_ttl_seconds))
        self._items: OrderedDict[str, _CacheEntry] = OrderedDict()

    def get(self, key: str) -> Any | None:
        now = time.monotonic()
        entry = self._items.get(key)
        if entry is None:
            return None
        if entry.expires_at <= now:
            self._items.pop(key, None)
            return None
        self._items.move_to_end(key)
        return deepcopy(entry.value)

    def set(self, key: str, value: Any, *, ttl_seconds: float | None = None) -> None:
        ttl = self.default_ttl_seconds if ttl_seconds is None else max(0.1, float(ttl_seconds))
        self._items[key] = _CacheEntry(value=deepcopy(value), expires_at=time.monotonic() + ttl)
        self._items.move_to_end(key)
        while len(self._items) > self.max_size:
            self._items.popitem(last=False)

    def increment(self, key: str, *, ttl_seconds: float | None = None) -> int:
        current = self.get(key)
        value = int(current or 0) + 1
        self.set(key, value, ttl_seconds=ttl_seconds)
        return value

    def clear(self) -> None:
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)


def normalize_query_text(value: str) -> str:
    text = unicodedata.normalize("NFKC", str(value or "")).strip().lower()
    for word in _COMMON_QUERY_WORDS:
        text = text.replace(word, " ")
    text = re.sub(r"[\s，。！？、,.!?;；:：\"'“”‘’（）()\[\]{}<>《》]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def fingerprint_payload(payload: Any, *, version: str = "v1") -> str:
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(f"{version}:{raw}".encode("utf-8")).hexdigest()
