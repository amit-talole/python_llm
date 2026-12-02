"""
LCEL intent router:

  classify → RunnableBranch → web | memory | ingest | hybrid

Uses LangChain RunnablePassthrough / RunnableLambda / RunnableBranch
while still calling our clean-architecture pipelines under the hood.
"""

from __future__ import annotations

from typing import Any, Optional, TypedDict

from langchain_core.runnables import Runnable, RunnableBranch, RunnableLambda

from app.application.intents import IntentClassifier
from app.application.pipelines.hybrid import HybridPipeline
from app.application.pipelines.ingest import IngestPipeline
from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.domain.models import Intent, IntentClassification, PipelineResult


class RouterState(TypedDict, total=False):
    message: str
    session_id: str
    classification: IntentClassification
    intent: str
    query: str
    filters: dict[str, Any]
    content_to_store: Optional[str]
    confidence: float
    result: PipelineResult


def classify_only(classifier: IntentClassifier) -> Runnable[dict[str, Any], dict[str, Any]]:
    """LCEL step: {message} → enriched classification state."""

    def _classify(state: dict[str, Any]) -> dict[str, Any]:
        classification = classifier.classify(state["message"])
        return {
            **state,
            "classification": classification,
            "intent": classification.intent.value,
            "query": classification.query_rewrite or state["message"],
            "filters": classification.filters or {},
            "content_to_store": classification.content_to_store,
            "confidence": classification.confidence,
        }

    return RunnableLambda(_classify, name="classify_intent")


def build_intent_branch(
    web: WebSearchPipeline,
    rag: RagQaPipeline,
    ingest: IngestPipeline,
    hybrid: HybridPipeline,
) -> Runnable[dict[str, Any], PipelineResult]:
    """
    LCEL RunnableBranch on already-classified state:

        intent == web_search        → WebSearchPipeline
        intent == personal_memory   → RagQaPipeline
        intent == ingest            → IngestPipeline
        default                     → HybridPipeline
    """

    def _run_web(state: dict[str, Any]) -> PipelineResult:
        return web.run(state["query"])

    def _run_rag(state: dict[str, Any]) -> PipelineResult:
        return rag.run(state["query"], filters=state.get("filters") or None)

    def _run_ingest(state: dict[str, Any]) -> PipelineResult:
        content = state.get("content_to_store") or state["message"]
        return ingest.run(content, session_id=state.get("session_id") or "")

    def _run_hybrid(state: dict[str, Any]) -> PipelineResult:
        return hybrid.run(state["query"], filters=state.get("filters") or None)

    return RunnableBranch(
        (
            lambda s: s.get("intent") == Intent.WEB_SEARCH.value,
            RunnableLambda(_run_web, name="web_search"),
        ),
        (
            lambda s: s.get("intent") == Intent.PERSONAL_MEMORY.value,
            RunnableLambda(_run_rag, name="personal_memory"),
        ),
        (
            lambda s: s.get("intent") == Intent.INGEST.value,
            RunnableLambda(_run_ingest, name="ingest"),
        ),
        RunnableLambda(_run_hybrid, name="hybrid"),
    ).with_config({"run_name": "intent_runnable_branch"})


def build_intent_router_chain(
    classifier: IntentClassifier,
    web: WebSearchPipeline,
    rag: RagQaPipeline,
    ingest: IngestPipeline,
    hybrid: HybridPipeline,
) -> Runnable[dict[str, Any], PipelineResult]:
    """
    Full LCEL chain:

        input{message, session_id}
          | classify_intent
          | RunnableBranch → pipeline
          → PipelineResult
    """
    return (
        classify_only(classifier) | build_intent_branch(web, rag, ingest, hybrid)
    ).with_config({"run_name": "intent_router_chain"})
