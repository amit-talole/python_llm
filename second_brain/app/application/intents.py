from typing import Optional

from app.application.price_classifier import PriceQueryClassifier
from app.application.query_rewrite import normalize_price_rewrite
from app.domain.models import Intent, IntentClassification
from app.domain.ports import LLMPort

CLASSIFIER_SYSTEM = """
You are an intent classifier for a personal AI Second Brain.

Choose exactly one intent:
- web_search: current events, live scores, weather, news, ANY product/commodity price
  or rate (gold, milk, Maggi, banana, iPhone, petrol, eggs, cement, ...), FX, anything needing internet NOW
- personal_memory: user's notes, past conversations, uploaded docs, "kal main kya...", previous designs/ideas
- ingest: user explicitly asks to remember/save/store something as a note
- hybrid: needs both personal memory AND live web, or intent is unclear

Rules:
- Hindi + English both supported.
- Any "price / rate / cost / bhav / MRP / kitna" question about a product -> web_search
  (do NOT require the product to be in a fixed list).
- "India vs SA match score today" -> web_search
- "Find my old Python notes" / "mere notes" -> personal_memory
- "Remember this: ..." -> ingest (put content in content_to_store)
- query_rewrite: clear English retrieval/search query; keep specs user gave
- Optional filters: doc_type, session_id, source
- confidence between 0 and 1
""".strip()


class IntentClassifier:
    def __init__(
        self,
        llm: LLMPort,
        price_classifier: Optional[PriceQueryClassifier] = None,
    ):
        self._llm = llm
        self._price_classifier = price_classifier

    def classify(self, message: str) -> IntentClassification:
        prompt = f"User message:\n{message}\n\nClassify the intent."
        try:
            result = self._llm.complete_structured(
                prompt,
                schema=IntentClassification,
                system=CLASSIFIER_SYSTEM,
            )
            if isinstance(result, IntentClassification):
                if not result.query_rewrite:
                    result.query_rewrite = message
                if self._price_classifier and self._price_classifier.looks_like_price_signal(
                    message
                ):
                    price = self._price_classifier.classify(message)
                    if price.is_price_query:
                        if result.intent in (Intent.HYBRID, Intent.PERSONAL_MEMORY):
                            result.intent = Intent.WEB_SEARCH
                        if price.primary_search_query:
                            result.query_rewrite = price.primary_search_query
                        else:
                            result.query_rewrite = normalize_price_rewrite(
                                message,
                                result.query_rewrite,
                                price_classifier=self._price_classifier,
                            )
                    else:
                        result.query_rewrite = normalize_price_rewrite(
                            message,
                            result.query_rewrite,
                            price_classifier=self._price_classifier,
                        )
                else:
                    result.query_rewrite = normalize_price_rewrite(
                        message,
                        result.query_rewrite,
                        price_classifier=self._price_classifier,
                    )
                return result
        except Exception:
            pass

        return self._heuristic(message)

    def _heuristic(self, message: str) -> IntentClassification:
        text = message.lower()
        ingest_markers = ("remember this", "save this", "store this", "yaad rakh", "save note")
        # Soft signals only — not a product inventory
        web_markers = (
            "today",
            "score",
            "match",
            "weather",
            "news",
            "current",
            "aaj",
            "live",
            "rate",
            "price",
            "bhav",
            "mrp",
            "cost",
            "kitna",
            "kitne",
        )
        memory_markers = (
            "my note",
            "my notes",
            "mere",
            "kal",
            "previous",
            "last month",
            "i discussed",
            "i searched",
            "python notes",
            "database design",
            "yaad",
        )

        if any(m in text for m in ingest_markers):
            content = message
            for marker in ingest_markers:
                if marker in text:
                    idx = text.find(marker)
                    content = message[idx + len(marker) :].lstrip(" :,-")
                    break
            return IntentClassification(
                intent=Intent.INGEST,
                confidence=0.6,
                query_rewrite=message,
                content_to_store=content or message,
            )

        price_hit = False
        rewrite = message
        if self._price_classifier and self._price_classifier.looks_like_price_signal(message):
            price = self._price_classifier.classify(message)
            price_hit = price.is_price_query
            if price_hit and price.primary_search_query:
                rewrite = price.primary_search_query
        else:
            price_hit = any(
                m in text for m in ("rate", "price", "bhav", "mrp", "cost", "kitna")
            )

        web_hit = any(m in text for m in web_markers)
        memory_hit = any(m in text for m in memory_markers)

        if price_hit:
            intent = Intent.WEB_SEARCH
        elif web_hit and memory_hit:
            intent = Intent.HYBRID
        elif web_hit:
            intent = Intent.WEB_SEARCH
        elif memory_hit:
            intent = Intent.PERSONAL_MEMORY
        else:
            intent = Intent.HYBRID

        if not price_hit:
            rewrite = normalize_price_rewrite(
                message, message, price_classifier=self._price_classifier
            )

        return IntentClassification(
            intent=intent,
            confidence=0.7 if price_hit else 0.45,
            query_rewrite=rewrite,
        )
