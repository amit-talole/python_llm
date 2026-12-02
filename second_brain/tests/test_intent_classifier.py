from typing import Any, Optional, Type

from app.application.intents import IntentClassifier
from app.domain.models import Intent, IntentClassification
from app.domain.ports import LLMPort


class FakeLLM(LLMPort):
    def __init__(self, classification: Optional[IntentClassification] = None, fail: bool = False):
        self.classification = classification
        self.fail = fail

    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        return "ok"

    def complete_structured(
        self, prompt: str, schema: Type, system: Optional[str] = None
    ) -> Any:
        if self.fail:
            raise RuntimeError("llm down")
        return self.classification


def test_classifier_uses_structured_llm_result():
    expected = IntentClassification(
        intent=Intent.WEB_SEARCH,
        confidence=0.95,
        query_rewrite="India vs South Africa cricket score today",
    )
    classifier = IntentClassifier(FakeLLM(expected))
    result = classifier.classify("What is today India vs SA match score?")
    assert result.intent == Intent.WEB_SEARCH
    assert "India" in result.query_rewrite


def test_heuristic_web_search_when_llm_fails():
    classifier = IntentClassifier(FakeLLM(fail=True))
    result = classifier.classify("What is today India vs SA match score?")
    assert result.intent == Intent.WEB_SEARCH


def test_heuristic_personal_memory():
    classifier = IntentClassifier(FakeLLM(fail=True))
    result = classifier.classify("Find my old Python notes")
    assert result.intent == Intent.PERSONAL_MEMORY


def test_heuristic_ingest():
    classifier = IntentClassifier(FakeLLM(fail=True))
    result = classifier.classify("Remember this: clean architecture for second brain")
    assert result.intent == Intent.INGEST
    assert "clean architecture" in (result.content_to_store or "").lower()


def test_heuristic_gold_rate_mumbai():
    classifier = IntentClassifier(FakeLLM(fail=True))
    result = classifier.classify("What is the gold rate today in mumbai")
    assert result.intent == Intent.WEB_SEARCH
    assert "gold" in result.query_rewrite.lower()
    assert "mumbai" in result.query_rewrite.lower()
