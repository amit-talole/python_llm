from typing import Any, Optional, Type

from app.application.price_classifier import PriceQueryClassifier
from app.domain.models import PriceCategory, PriceQueryClassification
from app.domain.ports import LLMPort


class FakeLLM(LLMPort):
    def __init__(self, result: PriceQueryClassification | None = None, fail: bool = False):
        self.result = result
        self.fail = fail

    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        return "ok"

    def complete_structured(
        self, prompt: str, schema: Type, system: Optional[str] = None
    ) -> Any:
        if self.fail:
            raise RuntimeError("down")
        return self.result


def test_non_price_skipped_without_llm():
    clf = PriceQueryClassifier(FakeLLM(fail=True))
    result = clf.classify("Find my old Python notes")
    assert result.is_price_query is False
    assert result.category == PriceCategory.NOT_PRICE


def test_llm_price_classification_any_product():
    expected = PriceQueryClassification(
        is_price_query=True,
        category=PriceCategory.GROCERY,
        product="cement",
        city="Pune",
        region="India",
        unit="per bag",
        primary_search_query="today cement price Pune India per bag INR",
        search_variants=[
            "cement rate today Pune",
            "live cement bag price Maharashtra",
        ],
        confidence=0.9,
    )
    clf = PriceQueryClassifier(FakeLLM(expected))
    result = clf.classify("cement price today in pune")
    assert result.is_price_query is True
    assert result.product == "cement"
    queries = clf.search_queries("cement price today in pune")
    assert queries[0].startswith("today cement")


def test_fallback_without_product_list():
    clf = PriceQueryClassifier(FakeLLM(fail=True))
    result = clf.classify("organic avocado price today mumbai")
    assert result.is_price_query is True
    assert "avocado" in result.primary_search_query.lower() or "price" in result.primary_search_query.lower()
