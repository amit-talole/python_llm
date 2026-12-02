from typing import Any, Optional, Type
from uuid import uuid4

from app.application.dto import ChatRequestDTO
from app.application.intents import IntentClassifier
from app.application.orchestrator import Orchestrator
from app.application.pipelines.hybrid import HybridPipeline
from app.application.pipelines.ingest import IngestPipeline
from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.domain.models import Intent, IntentClassification, MemoryItem, RetrievedChunk
from app.domain.ports import LLMPort, VectorStorePort, WebSearchPort
from app.infrastructure.loaders.document_loader import DocumentLoaderService


class FakeLLM(LLMPort):
    def __init__(self, classification: IntentClassification):
        self.classification = classification
        self.last_prompt = ""

    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        self.last_prompt = prompt
        if "Memory context" in prompt:
            return "You previously noted FastAPI + Chroma for RAG."
        if "Web search results" in prompt:
            return "India vs SA: live score unavailable in stub."
        return "Combined answer."

    def complete_structured(
        self, prompt: str, schema: Type, system: Optional[str] = None
    ) -> Any:
        return self.classification


class FakeStore(VectorStorePort):
    def __init__(self):
        self.items: dict[str, MemoryItem] = {}

    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]],
        ids: Optional[list[str]] = None,
    ) -> list[str]:
        doc_ids = ids or [str(uuid4()) for _ in texts]
        for i, text in enumerate(texts):
            item = MemoryItem(id=doc_ids[i], content=text, **{
                k: metadatas[i].get(k, "")
                for k in ("source", "title", "tags", "created_at", "session_id")
            })
            # doc_type from metadata string
            from app.domain.models import DocType

            item.doc_type = DocType(metadatas[i].get("doc_type", "note"))
            self.items[doc_ids[i]] = item
        return doc_ids

    def add_memory_items(self, items: list[MemoryItem]) -> list[str]:
        for item in items:
            self.items[item.id] = item
        return [i.id for i in items]

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        where: Optional[dict[str, Any]] = None,
    ) -> list[RetrievedChunk]:
        results = []
        for item in self.items.values():
            if where and where.get("doc_type") and item.doc_type.value != where["doc_type"]:
                continue
            if "python" in query.lower() and "python" not in item.content.lower():
                continue
            results.append(
                RetrievedChunk(
                    id=item.id,
                    content=item.content,
                    metadata=item.to_metadata(),
                    score=0.1,
                )
            )
        return results[:k]

    def delete(self, ids: list[str]) -> None:
        for i in ids:
            self.items.pop(i, None)

    def count(self) -> int:
        return len(self.items)


class FakeSearch(WebSearchPort):
    def search(self, query: str, max_results: int = 5) -> list[dict[str, str]]:
        return [
            {
                "title": "Live score",
                "snippet": "India vs SA cricket match updates",
                "url": "https://example.com/score",
            }
        ]


def _build_orchestrator(intent: Intent) -> tuple[Orchestrator, FakeStore, FakeLLM]:
    classification = IntentClassification(
        intent=intent,
        confidence=0.9,
        query_rewrite="Find my old Python notes"
        if intent == Intent.PERSONAL_MEMORY
        else "India vs SA score today",
        content_to_store="use clean architecture" if intent == Intent.INGEST else None,
    )
    llm = FakeLLM(classification)
    store = FakeStore()
    # seed memory
    store.add_memory_items(
        [
            MemoryItem(
                content="My Python notes: use FastAPI + Chroma for RAG",
                source="note",
                title="Python notes",
                tags="python",
            )
        ]
    )
    loader = DocumentLoaderService(chunk_size=200, chunk_overlap=20)
    ingest = IngestPipeline(store, loader)
    rag = RagQaPipeline(llm, store, retrieval_k=3)
    web = WebSearchPipeline(llm, FakeSearch())
    hybrid = HybridPipeline(llm, rag, web)
    orch = Orchestrator(
        classifier=IntentClassifier(llm),
        web_pipeline=web,
        rag_pipeline=rag,
        ingest_pipeline=ingest,
        hybrid_pipeline=hybrid,
        vector_store=store,
    )
    return orch, store, llm


def test_rag_pipeline_answers_from_memory():
    orch, store, llm = _build_orchestrator(Intent.PERSONAL_MEMORY)
    result = orch.handle_chat(
        ChatRequestDTO(message="Find my old Python notes", save_to_memory=False)
    )
    assert result.intent == Intent.PERSONAL_MEMORY
    assert result.memory_used is True
    assert "FastAPI" in result.answer or "Chroma" in result.answer
    assert len(result.sources) >= 1


def test_web_pipeline_routes_for_live_query():
    orch, _, _ = _build_orchestrator(Intent.WEB_SEARCH)
    result = orch.handle_chat(
        ChatRequestDTO(message="What is today India vs SA match score?", save_to_memory=False)
    )
    assert result.intent == Intent.WEB_SEARCH
    assert result.memory_used is False
    assert len(result.sources) >= 1


def test_conversation_saved_when_enabled():
    orch, store, _ = _build_orchestrator(Intent.PERSONAL_MEMORY)
    before = store.count()
    orch.handle_chat(
        ChatRequestDTO(message="Find my old Python notes", save_to_memory=True)
    )
    assert store.count() == before + 2  # user + assistant
