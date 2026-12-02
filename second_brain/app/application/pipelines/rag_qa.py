from typing import Any, Optional

from app.application.chains.answer_chains import build_rag_answer_chain
from app.domain.models import Intent, PipelineResult, Source
from app.domain.ports import LLMPort, VectorStorePort


class RagQaPipeline:
    def __init__(
        self,
        llm: LLMPort,
        vector_store: VectorStorePort,
        retrieval_k: int = 4,
    ):
        self._llm = llm
        self._vector_store = vector_store
        self._retrieval_k = retrieval_k
        # LCEL: ChatPromptTemplate | RunnableLambda(LLMPort)
        self._answer_chain = build_rag_answer_chain(llm)

    def _build_where(self, filters: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
        if not filters:
            return None
        where: dict[str, Any] = {}
        if filters.get("doc_type"):
            where["doc_type"] = filters["doc_type"]
        if filters.get("session_id"):
            where["session_id"] = filters["session_id"]
        if filters.get("source"):
            where["source"] = filters["source"]
        return where or None

    def run(
        self,
        query: str,
        *,
        filters: Optional[dict[str, Any]] = None,
    ) -> PipelineResult:
        where = self._build_where(filters)
        chunks = self._vector_store.similarity_search(
            query, k=self._retrieval_k, where=where
        )

        if not chunks:
            return PipelineResult(
                answer="I could not find anything relevant in your personal memory.",
                intent=Intent.PERSONAL_MEMORY,
                sources=[],
                memory_used=False,
            )

        context_blocks = []
        sources: list[Source] = []
        for i, chunk in enumerate(chunks, start=1):
            title = chunk.metadata.get("title") or chunk.metadata.get("source") or f"Memory {i}"
            context_blocks.append(f"[{i}] ({title})\n{chunk.content}")
            sources.append(
                Source(
                    title=str(title),
                    snippet=chunk.content[:240],
                    uri=chunk.metadata.get("source"),
                    metadata=chunk.metadata,
                )
            )

        context = "\n\n---\n\n".join(context_blocks)
        answer = self._answer_chain.invoke({"question": query, "context": context})
        return PipelineResult(
            answer=answer,
            intent=Intent.PERSONAL_MEMORY,
            sources=sources,
            memory_used=True,
            metadata={"retrieved": len(chunks), "answer_chain": "rag_lcel"},
        )
