"""Thin helpers around PriceQueryClassifier — no hardcoded product lists."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Optional

if TYPE_CHECKING:
    from app.application.price_classifier import PriceQueryClassifier

_SOFT_PRICE = re.compile(
    r"\b(price|rate|cost|bhav|mrp|kitna|kitne|aaj|today|current|live)\b",
    re.IGNORECASE,
)


def expand_web_queries(
    query: str,
    *,
    price_classifier: Optional["PriceQueryClassifier"] = None,
) -> list[str]:
    """Return ranked search variants for live web retrieval."""
    if price_classifier is not None:
        return price_classifier.search_queries(query)

    q = query.strip()
    return _dedupe([q, f"{q} India price today INR", f"live {q}"])


def is_live_price_query(
    text: str,
    *,
    price_classifier: Optional["PriceQueryClassifier"] = None,
) -> bool:
    if price_classifier is not None:
        if not price_classifier.looks_like_price_signal(text):
            return False
        return price_classifier.classify(text).is_price_query
    return bool(_SOFT_PRICE.search(text))


def normalize_price_rewrite(
    message: str,
    current_rewrite: str,
    *,
    price_classifier: Optional["PriceQueryClassifier"] = None,
) -> str:
    """Prefer classifier primary query when this is a price question."""
    base = current_rewrite or message
    if price_classifier is None:
        if not _SOFT_PRICE.search(message) and not _SOFT_PRICE.search(base):
            return base
        return expand_web_queries(base)[0]

    if not price_classifier.looks_like_price_signal(
        message
    ) and not price_classifier.looks_like_price_signal(base):
        return base

    result = price_classifier.classify(message)
    if result.is_price_query and result.primary_search_query:
        return result.primary_search_query
    return base


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        key = item.strip().lower()
        if not key or key in seen:
            continue
        seen.add(key)
        out.append(item.strip())
    return out
