from typing import Any, Optional

from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.domain.models import Intent, PipelineResult
from app.domain.ports import LLMPort

HYBRID_SYSTEM = (
    "Combine personal memory and live web context to answer the user. "
    "Prefer personal memory for private/historical facts. Use web for current events. "
    "Clearly separate what came from memory vs the web when helpful."
)


class HybridPipeline:
    def __init__(
        self,
        llm: LLMPort,
        rag: RagQaPipeline,
        web: WebSearchPipeline,
    ):
        self._llm = llm
        self._rag = rag
        self._web = web

    def run(
        self,
        query: str,
        *,
        filters: Optional[dict[str, Any]] = None,
    ) -> PipelineResult:
        memory = self._rag.run(query, filters=filters)
        web = self._web.run(query)

        memory_text = memory.answer if memory.memory_used else "(no relevant memory)"
        web_text = web.answer

        prompt = (
            f"User question: {query}\n\n"
            f"Personal memory answer:\n{memory_text}\n\n"
            f"Live web answer:\n{web_text}\n\n"
            "Produce a single helpful answer:"
        )
        answer = self._llm.complete(prompt, system=HYBRID_SYSTEM)

        return PipelineResult(
            answer=answer,
            intent=Intent.HYBRID,
            sources=memory.sources + web.sources,
            memory_used=memory.memory_used,
            metadata={
                "memory_used": memory.memory_used,
                "web_results": web.metadata.get("web_results", 0),
            },
        )
