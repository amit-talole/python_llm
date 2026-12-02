"""LLM-based price/product query classifier — no hardcoded product lists."""

from __future__ import annotations

import re

from app.domain.models import PriceCategory, PriceQueryClassification
from app.domain.ports import LLMPort

PRICE_CLASSIFIER_SYSTEM = """
You classify whether a user message is asking for a LIVE price / rate / cost
of ANY product, commodity, fuel, food, gadget, service, or currency.

Do NOT rely on a fixed product list — anything can be a price query
(gold, milk, Maggi, banana, iPhone, petrol, crypto, eggs, cement, ...).

Return:
- is_price_query: true if they want a current price/rate/cost/MRP
- category: metal | fuel | grocery | electronics | fx | other_product | not_price
- product: short product name extracted from the message
- city: city if mentioned, else ""
- region: country/market if mentioned, else "India"
- unit: e.g. "per 10 grams", "per litre", "per kg", "per pack", ""
- attributes: any extras (karat=22, pack_size=25g, storage=256GB, variant=Pro, brand=...)
- primary_search_query: ONE best English Google-style query for live price
- search_variants: 2-3 alternate search queries (different wording / sites angle)
- confidence: 0..1

Rules for primary_search_query:
- Include "today" when time-sensitive
- Include city/region and unit when relevant
- Keep product specs the user already gave (22K, 25g, 256GB, Pro, ...)
- Hindi/English both OK as input; output search queries in English

Examples:
- "22 karat gold rate today mumbai" -> metal, "today 22K gold rate Mumbai India per 10 grams INR"
- "maggie 25 gram packet price" -> grocery, "Maggi noodles 25g pack price India today INR"
- "banana price today" -> grocery, "today banana price India per kg"
- "iphone 17 pro 256GB India price" -> electronics, "iPhone 17 Pro 256GB India price INR"
- "Find my Python notes" -> not_price, is_price_query=false
""".strip()

# Soft gate only — NOT a product list. Decides whether to call the LLM classifier.
_PRICE_SIGNAL = re.compile(
    r"\b(price|rate|cost|bhav|mrp|kitna|kitne|aaj|today|current|live|charges?)\b",
    re.IGNORECASE,
)


class PriceQueryClassifier:
    def __init__(self, llm: LLMPort):
        self._llm = llm
        self._cache: dict[str, PriceQueryClassification] = {}

    def looks_like_price_signal(self, message: str) -> bool:
        return bool(_PRICE_SIGNAL.search(message))

    def classify(self, message: str) -> PriceQueryClassification:
        key = message.strip().lower()
        if key in self._cache:
            return self._cache[key]

        if not self.looks_like_price_signal(message):
            result = PriceQueryClassification(
                is_price_query=False,
                category=PriceCategory.NOT_PRICE,
                primary_search_query=message,
                search_variants=[message],
                confidence=0.9,
            )
            self._cache[key] = result
            return result

        prompt = f"User message:\n{message}\n\nClassify this price/product query."
        try:
            parsed = self._llm.complete_structured(
                prompt,
                schema=PriceQueryClassification,
                system=PRICE_CLASSIFIER_SYSTEM,
            )
            if isinstance(parsed, PriceQueryClassification):
                result = self._normalize(message, parsed)
                self._cache[key] = result
                return result
        except Exception:
            pass

        result = self._fallback(message)
        self._cache[key] = result
        return result

    def search_queries(self, message: str) -> list[str]:
        result = self.classify(message)
        if not result.is_price_query:
            return [message]
        queries = [result.primary_search_query, *result.search_variants]
        return _dedupe([q for q in queries if q.strip()] or [message])

    def _normalize(
        self, message: str, result: PriceQueryClassification
    ) -> PriceQueryClassification:
        if not result.primary_search_query:
            result.primary_search_query = message
        if not result.search_variants:
            result.search_variants = self._generic_variants(
                result.primary_search_query, result.category, result.city or "India"
            )
        result.search_variants = _dedupe(result.search_variants)[:4]
        return result

    def _fallback(self, message: str) -> PriceQueryClassification:
        """Minimal fallback when LLM is unavailable — still no product list."""
        text = message.lower()
        is_price = self.looks_like_price_signal(message)
        category = PriceCategory.OTHER_PRODUCT if is_price else PriceCategory.NOT_PRICE

        # Light category hints from structure, not inventory lists
        if re.search(r"\b(22|24)\s*(k|kt|karat|carat|caret)?\b", text) or "gold" in text or "silver" in text:
            category = PriceCategory.METAL if is_price else category
        elif re.search(r"\b(petrol|diesel|cng|lpg)\b", text):
            category = PriceCategory.FUEL if is_price else category
        elif re.search(r"\b(iphone|samsung|pixel|laptop|macbook|gb|tb)\b", text):
            category = PriceCategory.ELECTRONICS if is_price else category
        elif re.search(r"\b(usd|inr|dollar|euro|fx)\b", text):
            category = PriceCategory.FX if is_price else category
        elif is_price:
            category = PriceCategory.GROCERY  # food/daily items often land here; LLM is preferred

        primary = f"{message.strip()} India price today INR"
        return PriceQueryClassification(
            is_price_query=is_price,
            category=category if is_price else PriceCategory.NOT_PRICE,
            product="",
            primary_search_query=primary if is_price else message,
            search_variants=self._generic_variants(primary, category, "India")
            if is_price
            else [message],
            confidence=0.4,
        )

    def _generic_variants(
        self, primary: str, category: PriceCategory, place: str
    ) -> list[str]:
        return _dedupe(
            [
                primary,
                f"{primary} {place}",
                f"live {primary}",
            ]
        )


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
