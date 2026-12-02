"""Detect underspecified product/price questions and ask follow-ups."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass
class ClarificationResult:
    needs_clarification: bool
    questions: list[str]
    reason: str = ""


def check_clarification(message: str) -> ClarificationResult:
    text = message.lower().strip()

    # Electronics / phones — ask model + region ("side") when vague
    if _is_phone_query(text):
        missing: list[str] = []
        if not _has_phone_variant(text):
            missing.append(
                "Which model/variant? (e.g. iPhone 17, 17 Plus, 17 Pro, 17 Pro Max)"
            )
        if not _has_storage(text):
            missing.append("Which storage? (e.g. 128GB, 256GB, 512GB, 1TB)")
        if not _has_region(text):
            missing.append(
                "Which country/region (side)? (e.g. India, USA, UAE) — prices differ by market"
            )
        if missing:
            return ClarificationResult(
                needs_clarification=True,
                questions=missing,
                reason="phone_price_ambiguous",
            )

    # Laptop / MacBook
    if any(k in text for k in ("macbook", "laptop", "ipad")) and "price" in text:
        qs = []
        if not _has_storage(text) and "macbook" in text:
            qs.append("Which exact model and config? (e.g. MacBook Air M3 8GB/256GB)")
        if not _has_region(text):
            qs.append("Which country/region? (India / USA / other)")
        if qs:
            return ClarificationResult(True, qs, "laptop_price_ambiguous")

    # Gold without karat — offer choice (still searchable, but clarify improves accuracy)
    if ("gold" in text or "sona" in text) and any(
        k in text for k in ("rate", "price", "bhav")
    ):
        if not _has_karat(text):
            return ClarificationResult(
                needs_clarification=True,
                questions=[
                    "22K or 24K gold?",
                    "Which city? (e.g. Mumbai, Delhi) — default Mumbai if you skip",
                ],
                reason="gold_karat_missing",
            )

    # Generic "price of X" for big brands without region
    if re.search(r"\b(samsung|oneplus|pixel|airpods|ps5|xbox)\b", text) and "price" in text:
        if not _has_region(text) or not _has_storage(text):
            return ClarificationResult(
                needs_clarification=True,
                questions=[
                    "Which exact model/variant?",
                    "Which country/region?",
                    "Any storage/config preference?",
                ],
                reason="gadget_price_ambiguous",
            )

    return ClarificationResult(False, [], "")


def format_clarification_answer(questions: list[str], original: str) -> str:
    lines = [
        "I can get a more accurate price if you clarify a few details:",
        "",
    ]
    for i, q in enumerate(questions, start=1):
        lines.append(f"{i}. {q}")
    lines.extend(
        [
            "",
            f'Your question: "{original}"',
            "Reply with the missing details (e.g. \"iPhone 17 Pro 256GB India\").",
        ]
    )
    return "\n".join(lines)


def _is_phone_query(text: str) -> bool:
    phone_keys = ("iphone", "android phone", "mobile phone", "smartphone")
    return any(k in text for k in phone_keys) and any(
        k in text for k in ("price", "cost", "kitna", "rate")
    )


def _has_phone_variant(text: str) -> bool:
    # "iphone 17" alone is still ambiguous (base vs Pro). Require Plus/Pro/Max OR "base"/"standard"
    if re.search(r"iphone\s*\d+\s*(pro\s*max|pro|plus|air|mini|base|standard)", text):
        return True
    # Explicit "model" details
    if "pro max" in text or "pro" in text or "plus" in text:
        return True
    return False


def _has_storage(text: str) -> bool:
    return bool(re.search(r"\b\d+\s*(gb|tb)\b", text))


def _has_region(text: str) -> bool:
    regions = (
        "india",
        "usa",
        "us",
        "uae",
        "uk",
        "dubai",
        "inr",
        "usd",
        "amazon.in",
        "flipkart",
        "mumbai",
        "delhi",
        "chennai",
        "bangalore",
        "bengaluru",
        "hyderabad",
        "side",  # user may say "india side"
    )
    return any(r in text for r in regions)


def _has_karat(text: str) -> bool:
    return bool(
        re.search(r"\b(22|24)\s*(k|kt|karat|carat|caret)\b", text)
        or "22k" in text
        or "24k" in text
    )
