import json
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from langchain_core.runnables import Runnable

from app.application.chains.intent_router import (
    build_intent_branch,
    classify_only,
)
from app.application.chains.stream_runnables import build_intent_stream_branch
from app.application.clarification import (
    check_clarification,
    format_clarification_answer,
)
from app.application.dto import ChatRequestDTO, ChatResponseDTO
from app.application.intents import IntentClassifier
from app.application.pipelines.hybrid import HybridPipeline
from app.application.pipelines.ingest import IngestPipeline
from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.domain.models import DocType, Intent, MemoryItem, PipelineResult
from app.domain.ports import VectorStorePort


class Orchestrator:
    """
    Orchestrator uses LangChain LCEL:

        classify_only | RunnableBranch(web | rag | ingest | hybrid)

    Streaming:

        classify_only.invoke → stream_branch.stream (Runnables)
    """

    def __init__(
        self,
        classifier: IntentClassifier,
        web_pipeline: WebSearchPipeline,
        rag_pipeline: RagQaPipeline,
        ingest_pipeline: IngestPipeline,
        hybrid_pipeline: HybridPipeline,
        vector_store: VectorStorePort,
    ):
        self._classifier = classifier
        self._web = web_pipeline
        self._rag = rag_pipeline
        self._ingest = ingest_pipeline
        self._hybrid = hybrid_pipeline
        self._vector_store = vector_store

        self._classify_chain: Runnable = classify_only(classifier)
        self._branch_chain: Runnable = build_intent_branch(
            web=web_pipeline,
            rag=rag_pipeline,
            ingest=ingest_pipeline,
            hybrid=hybrid_pipeline,
        )
        self._stream_branch: Runnable = build_intent_stream_branch(
            web=web_pipeline,
            rag=rag_pipeline,
            ingest=ingest_pipeline,
            hybrid=hybrid_pipeline,
        )
        self._router_chain: Runnable = self._classify_chain | self._branch_chain

    def handle_chat(self, request: ChatRequestDTO) -> ChatResponseDTO:
        session_id = request.session_id or str(uuid4())

        clarify = check_clarification(request.message)
        if clarify.needs_clarification:
            answer = format_clarification_answer(clarify.questions, request.message)
            return ChatResponseDTO(
                answer=answer,
                intent=Intent.CLARIFY,
                sources=[],
                memory_used=False,
                session_id=session_id,
                metadata={
                    "clarifying_questions": clarify.questions,
                    "reason": clarify.reason,
                    "confidence": 0.95,
                    "routing": "pre_chain_clarify",
                },
            )

        classified = self._classify_chain.invoke(
            {"message": request.message, "session_id": session_id}
        )
        result: PipelineResult = self._branch_chain.invoke(classified)

        intent = Intent(classified["intent"])
        query = classified["query"]
        confidence = float(classified.get("confidence") or 0.0)

        if request.save_to_memory and intent != Intent.INGEST:
            self._save_conversation(
                user_message=request.message,
                assistant_message=result.answer,
                session_id=session_id,
                intent=result.intent.value,
            )

        return ChatResponseDTO(
            answer=result.answer,
            intent=result.intent,
            sources=result.sources,
            memory_used=result.memory_used,
            session_id=session_id,
            metadata={
                **result.metadata,
                "confidence": confidence,
                "query_rewrite": query,
                "routing": "langchain_lcel_runnable_branch",
            },
        )

    def stream_chat(self, request: ChatRequestDTO) -> Iterator[str]:
        """
        SSE via LCEL Runnables:

            classify_only.invoke(state)
              → stream_branch.stream(state)   # RunnableBranch.stream
                  yields sources | token | result
        """
        session_id = request.session_id or str(uuid4())

        clarify = check_clarification(request.message)
        if clarify.needs_clarification:
            answer = format_clarification_answer(clarify.questions, request.message)
            yield self._sse(
                {
                    "type": "meta",
                    "intent": Intent.CLARIFY.value,
                    "session_id": session_id,
                    "clarifying_questions": clarify.questions,
                    "routing": "pre_chain_clarify",
                }
            )
            for token in self._words(answer):
                yield self._sse({"type": "token", "content": token})
            yield self._sse(
                {
                    "type": "done",
                    "answer": answer,
                    "intent": Intent.CLARIFY.value,
                    "sources": [],
                    "memory_used": False,
                    "session_id": session_id,
                    "metadata": {
                        "clarifying_questions": clarify.questions,
                        "reason": clarify.reason,
                    },
                }
            )
            return

        # 1) LCEL classify
        classified = self._classify_chain.invoke(
            {"message": request.message, "session_id": session_id}
        )
        intent = Intent(classified["intent"])
        query = classified["query"]
        confidence = float(classified.get("confidence") or 0.0)

        yield self._sse(
            {
                "type": "meta",
                "intent": intent.value,
                "session_id": session_id,
                "query_rewrite": query,
                "confidence": confidence,
                "routing": "langchain_lcel_stream_runnable_branch",
            }
        )

        # 2) LCEL stream branch (Runnable.stream)
        result: PipelineResult | None = None
        done_sources: list[dict[str, Any]] = []

        for event in self._stream_branch.stream(classified):
            etype = event.get("type")
            if etype == "sources":
                done_sources = event.get("sources") or []
                yield self._sse({"type": "sources", "sources": done_sources})
            elif etype == "token":
                yield self._sse({"type": "token", "content": event.get("content") or ""})
            elif etype == "result":
                result = event["result"]
                if event.get("sources") is not None:
                    done_sources = event["sources"]

        if result is None:
            # Fallback if a branch only supports invoke
            result = self._stream_branch.invoke(classified)
            for token in self._words(result.answer):
                yield self._sse({"type": "token", "content": token})
            done_sources = [s.model_dump() for s in result.sources]

        if request.save_to_memory and intent != Intent.INGEST:
            self._save_conversation(
                user_message=request.message,
                assistant_message=result.answer,
                session_id=session_id,
                intent=result.intent.value,
            )

        yield self._sse(
            {
                "type": "done",
                "answer": result.answer,
                "intent": result.intent.value,
                "sources": done_sources,
                "memory_used": result.memory_used,
                "session_id": session_id,
                "metadata": {
                    **result.metadata,
                    "confidence": confidence,
                    "query_rewrite": query,
                    "routing": "langchain_lcel_stream_runnable_branch",
                },
            }
        )

    def _save_conversation(
        self,
        *,
        user_message: str,
        assistant_message: str,
        session_id: str,
        intent: str,
    ) -> None:
        created_at = datetime.now(timezone.utc).isoformat()
        items = [
            MemoryItem(
                content=f"User: {user_message}",
                source="chat",
                doc_type=DocType.CONVERSATION,
                title="Chat user message",
                tags=f"conversation,{intent}",
                created_at=created_at,
                session_id=session_id,
            ),
            MemoryItem(
                content=f"Assistant: {assistant_message}",
                source="chat",
                doc_type=DocType.CONVERSATION,
                title="Chat assistant message",
                tags=f"conversation,{intent}",
                created_at=created_at,
                session_id=session_id,
            ),
        ]
        self._vector_store.add_memory_items(items)

    @staticmethod
    def _sse(payload: dict[str, Any]) -> str:
        return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    @staticmethod
    def _words(text: str) -> Iterator[str]:
        parts = text.split(" ")
        for i, part in enumerate(parts):
            yield part + (" " if i < len(parts) - 1 else "")
