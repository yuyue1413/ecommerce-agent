from __future__ import annotations

import re
from typing import Any

from app.agent.services.recommendation_domain_service import (
    DOMAIN_GENERAL,
    filter_terms_for_domain,
    infer_recommendation_domain,
)


GENERIC_NEED_TERMS = {"商品", "产品", "推荐", "好物", "东西", "用品", "穿搭", "护肤", "数码"}

NEED_STOP_WORDS = [
    "给我",
    "帮我",
    "请",
    "推荐",
    "介绍",
    "看看",
    "几款",
    "几件",
    "一个",
    "一款",
    "一些",
    "商品",
    "产品",
    "想买",
    "购买",
    "适合",
    "以内",
    "以下",
    "以上",
    "预算",
    "元",
]


def clean_need_text(text: str) -> str:
    cleaned = re.sub(r"[，。！？、,.!?;\n\r\t]", " ", text)
    for word in NEED_STOP_WORDS:
        cleaned = cleaned.replace(word, " ")
    cleaned = re.sub(r"\d+(?:\.\d+)?", " ", cleaned)
    parts = [part.strip() for part in cleaned.split() if part.strip()]
    return parts[0] if parts else cleaned.strip()


def is_useful_need_term(value: str) -> bool:
    if not value or len(value) < 2 or len(value) > 12:
        return False
    if value in GENERIC_NEED_TERMS:
        return False
    return any("\u4e00" <= char <= "\u9fff" for char in value)


def boost_is_related(query: str, term: str) -> bool:
    if not query or not term:
        return False
    domain = infer_recommendation_domain(query=query)
    if domain == DOMAIN_GENERAL:
        return False
    applied, _ = filter_terms_for_domain([term], domain)
    return bool(applied)


def terms_look_like_real_need(terms: list[Any]) -> bool:
    for term in terms:
        text = str(term or "").strip()
        if infer_recommendation_domain(query=text) != DOMAIN_GENERAL:
            return True
    return False
