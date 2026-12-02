from app.application.clarification import check_clarification
from app.application.dto import ChatRequestDTO
from app.application.intents import IntentClassifier
from app.application.orchestrator import Orchestrator
from app.application.pipelines.hybrid import HybridPipeline
from app.application.pipelines.ingest import IngestPipeline
from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.domain.models import Intent, IntentClassification, MemoryItem
from app.domain.ports import LLMPort, VectorStorePort, WebSearchPort
from app.infrastructure.loaders.document_loader import DocumentLoaderService
from typing import Any, Optional, Type
from uuid import uuid4


def test_iphone_price_needs_clarification():
    result = check_clarification("iphone 17 price")
    assert result.needs_clarification is True
    assert any("storage" in q.lower() or "GB" in q for q in result.questions)
    assert any("country" in q.lower() or "region" in q.lower() for q in result.questions)


def test_iphone_detailed_no_clarification():
    result = check_clarification("iPhone 17 Pro 256GB India price")
    assert result.needs_clarification is False


def test_gold_without_karat_asks():
    result = check_clarification("gold rate today mumbai")
    assert result.needs_clarification is True


def test_22k_gold_no_clarification():
    result = check_clarification("22 karat gold rate today mumbai")
    assert result.needs_clarification is False


class FakeLLM(LLMPort):
    def __init__(self, classification: IntentClassification):
        self.classification = classification

    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        return "ok"

    def complete_structured(
        self, prompt: str, schema: Type, system: Optional[str] = None
    ) -> Any:
        return self.classification


class FakeStore(VectorStorePort):
    def __init__(self):
        self.items: dict[str, MemoryItem] = {}

    def add_texts(self, texts, metadatas, ids=None):
        return ids or [str(uuid4()) for _ in texts]

    def add_memory_items(self, items):
        for i in items:
            self.items[i.id] = i
        return [i.id for i in items]

    def similarity_search(self, query, k=4, where=None):
        return []

    def delete(self, ids):
        pass

    def count(self):
        return len(self.items)


class FakeSearch(WebSearchPort):
    def search(self, query: str, max_results: int = 5):
        return []


def test_orchestrator_clarify_intent():
    classification = IntentClassification(
        intent=Intent.WEB_SEARCH, confidence=0.9, query_rewrite="iphone"
    )
    llm = FakeLLM(classification)
    store = FakeStore()
    loader = DocumentLoaderService(chunk_size=200, chunk_overlap=20)
    ingest = IngestPipeline(store, loader)
    rag = RagQaPipeline(llm, store)
    web = WebSearchPipeline(llm, FakeSearch())
    hybrid = HybridPipeline(llm, rag, web)
    orch = Orchestrator(
        IntentClassifier(llm), web, rag, ingest, hybrid, store
    )
    result = orch.handle_chat(ChatRequestDTO(message="iphone 17 price", save_to_memory=False))
    assert result.intent == Intent.CLARIFY
    assert "clarifying_questions" in result.metadata
