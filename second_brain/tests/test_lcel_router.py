from typing import Any, Optional, Type
from uuid import uuid4

from app.application.chains.intent_router import (
    build_intent_branch,
    build_intent_router_chain,
    classify_only,
)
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


class FakeLLM(LLMPort):
    def __init__(self, classification: IntentClassification):
        self.classification = classification
        self.last_prompt = ""

    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        self.last_prompt = prompt
        if "Memory context" in prompt or "memory" in (system or "").lower():
            return "From memory: FastAPI notes."
        if "Web search" in prompt or "LIVE" in (system or ""):
            return "Live answer stub."
        return "Combined."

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
        from app.domain.models import RetrievedChunk

        return [
            RetrievedChunk(
                id="1",
                content="My Python notes: use FastAPI + Chroma for RAG",
                metadata={"title": "Python notes", "doc_type": "note"},
                score=0.1,
            )
        ]

    def delete(self, ids):
        pass

    def count(self):
        return len(self.items)


class FakeSearch(WebSearchPort):
    def search(self, query: str, max_results: int = 5):
        return [{"title": "t", "snippet": "s", "url": "https://example.com"}]


def _pipes(intent: Intent):
    classification = IntentClassification(
        intent=intent,
        confidence=0.91,
        query_rewrite="Find Python notes"
        if intent == Intent.PERSONAL_MEMORY
        else "India score today",
        content_to_store="remember clean architecture"
        if intent == Intent.INGEST
        else None,
    )
    llm = FakeLLM(classification)
    store = FakeStore()
    loader = DocumentLoaderService(chunk_size=200, chunk_overlap=20)
    ingest = IngestPipeline(store, loader)
    rag = RagQaPipeline(llm, store)
    web = WebSearchPipeline(llm, FakeSearch())
    hybrid = HybridPipeline(llm, rag, web)
    classifier = IntentClassifier(llm)
    return classifier, web, rag, ingest, hybrid, store, llm


def test_lcel_classify_then_branch_personal_memory():
    classifier, web, rag, ingest, hybrid, store, _ = _pipes(Intent.PERSONAL_MEMORY)
    classify = classify_only(classifier)
    branch = build_intent_branch(web, rag, ingest, hybrid)

    state = classify.invoke({"message": "Find my old Python notes", "session_id": "s1"})
    assert state["intent"] == Intent.PERSONAL_MEMORY.value

    result = branch.invoke(state)
    assert result.intent == Intent.PERSONAL_MEMORY
    assert result.memory_used is True


def test_lcel_full_router_chain_web():
    classifier, web, rag, ingest, hybrid, _, _ = _pipes(Intent.WEB_SEARCH)
    chain = build_intent_router_chain(classifier, web, rag, ingest, hybrid)
    result = chain.invoke({"message": "match score today", "session_id": "s1"})
    assert result.intent == Intent.WEB_SEARCH


def test_orchestrator_reports_lcel_routing():
    classifier, web, rag, ingest, hybrid, store, _ = _pipes(Intent.PERSONAL_MEMORY)
    orch = Orchestrator(classifier, web, rag, ingest, hybrid, store)
    out = orch.handle_chat(
        ChatRequestDTO(message="Find my old Python notes", save_to_memory=False)
    )
    assert out.metadata.get("routing") == "langchain_lcel_runnable_branch"
    assert out.intent == Intent.PERSONAL_MEMORY


def test_stream_chat_uses_stream_runnable_branch():
    import json

    from app.application.chains.stream_runnables import build_intent_stream_branch

    classifier, web, rag, ingest, hybrid, store, _ = _pipes(Intent.PERSONAL_MEMORY)
    stream_branch = build_intent_stream_branch(web, rag, ingest, hybrid)
    classified = classify_only(classifier).invoke(
        {"message": "Find my old Python notes", "session_id": "s1"}
    )
    events = list(stream_branch.stream(classified))
    assert any(e.get("type") == "token" for e in events)
    assert any(e.get("type") == "result" for e in events)

    orch = Orchestrator(classifier, web, rag, ingest, hybrid, store)
    chunks = list(
        orch.stream_chat(
            ChatRequestDTO(message="Find my old Python notes", save_to_memory=False)
        )
    )
    assert any("langchain_lcel_stream_runnable_branch" in c for c in chunks)
    types = []
    for c in chunks:
        if c.startswith("data: "):
            types.append(json.loads(c[len("data: ") :]).get("type"))
    assert "meta" in types
    assert "token" in types
    assert "done" in types


def test_web_stream_runnable():
    from app.application.chains.stream_runnables import WebStreamRunnable

    _, web, _, _, _, _, _ = _pipes(Intent.WEB_SEARCH)
    runnable = WebStreamRunnable(web)
    events = list(runnable.stream({"query": "India score today", "intent": "web_search"}))
    assert any(e.get("type") == "sources" for e in events)
    assert any(e.get("type") == "token" for e in events)
    assert any(e.get("type") == "result" for e in events)
