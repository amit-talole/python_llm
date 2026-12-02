"""
Stream-capable LangChain Runnables for chat SSE.

- invoke() → PipelineResult (same as non-stream path)
- stream() → yields {type: sources|token|result} events
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any, Callable, Optional

from langchain_core.runnables import Runnable, RunnableBranch, RunnableConfig

from app.application.pipelines.hybrid import HybridPipeline
from app.application.pipelines.ingest import IngestPipeline
from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.domain.models import Intent, PipelineResult


def _words(text: str) -> Iterator[str]:
    parts = text.split(" ")
    for i, part in enumerate(parts):
        yield part + (" " if i < len(parts) - 1 else "")


class WebStreamRunnable(Runnable[dict[str, Any], PipelineResult]):
    """Runnable wrapper around WebSearchPipeline with token streaming."""

    def __init__(self, web: WebSearchPipeline):
        self._web = web

    def invoke(
        self,
        input: dict[str, Any],
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> PipelineResult:
        return self._web.run(input["query"])

    def stream(
        self,
        input: dict[str, Any],
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> Iterator[dict[str, Any]]:
        answer_parts: list[str] = []
        sources: list[dict[str, Any]] = []
        for event in self._web.stream(input["query"]):
            yield event
            if event.get("type") == "sources":
                sources = event.get("sources") or []
            elif event.get("type") == "token":
                answer_parts.append(event.get("content") or "")

        result = PipelineResult(
            answer="".join(answer_parts).strip(),
            intent=Intent.WEB_SEARCH,
            sources=[],
            memory_used=False,
            metadata={"web_results": len(sources), "stream_runnable": "web"},
        )
        yield {"type": "result", "result": result, "sources": sources}


class InvokeThenWordStreamRunnable(Runnable[dict[str, Any], PipelineResult]):
    """
    invoke() runs the pipeline once.
    stream() runs invoke, then yields word tokens + final result event.
    """

    def __init__(
        self,
        fn: Callable[[dict[str, Any]], PipelineResult],
        *,
        name: str = "pipeline_stream",
    ):
        self._fn = fn
        self._name = name

    def invoke(
        self,
        input: dict[str, Any],
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> PipelineResult:
        return self._fn(input)

    def stream(
        self,
        input: dict[str, Any],
        config: Optional[RunnableConfig] = None,
        **kwargs: Any,
    ) -> Iterator[dict[str, Any]]:
        result = self._fn(input)
        for token in _words(result.answer):
            yield {"type": "token", "content": token}
        yield {
            "type": "result",
            "result": result,
            "sources": [s.model_dump() for s in result.sources],
        }


def build_intent_stream_branch(
    web: WebSearchPipeline,
    rag: RagQaPipeline,
    ingest: IngestPipeline,
    hybrid: HybridPipeline,
) -> Runnable[dict[str, Any], PipelineResult]:
    """
    Stream-aware LCEL RunnableBranch:

        classify state
          | RunnableBranch.stream(...)
              web_search        → WebStreamRunnable (token stream)
              personal_memory   → invoke + word stream
              ingest            → invoke + word stream
              hybrid            → invoke + word stream
    """

    web_runnable = WebStreamRunnable(web)

    rag_runnable = InvokeThenWordStreamRunnable(
        lambda s: rag.run(s["query"], filters=s.get("filters") or None),
        name="personal_memory_stream",
    )
    ingest_runnable = InvokeThenWordStreamRunnable(
        lambda s: ingest.run(
            s.get("content_to_store") or s["message"],
            session_id=s.get("session_id") or "",
        ),
        name="ingest_stream",
    )
    hybrid_runnable = InvokeThenWordStreamRunnable(
        lambda s: hybrid.run(s["query"], filters=s.get("filters") or None),
        name="hybrid_stream",
    )

    return RunnableBranch(
        (
            lambda s: s.get("intent") == Intent.WEB_SEARCH.value,
            web_runnable,
        ),
        (
            lambda s: s.get("intent") == Intent.PERSONAL_MEMORY.value,
            rag_runnable,
        ),
        (
            lambda s: s.get("intent") == Intent.INGEST.value,
            ingest_runnable,
        ),
        hybrid_runnable,
    ).with_config({"run_name": "intent_stream_runnable_branch"})
