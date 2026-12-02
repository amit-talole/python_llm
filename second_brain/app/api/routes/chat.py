import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from app.api.schemas import ChatRequest, ChatResponse
from app.application.dto import ChatRequestDTO
from app.application.orchestrator import Orchestrator
from app.core.container import Container, get_container

router = APIRouter()


def get_orchestrator(container: Container = Depends(get_container)) -> Orchestrator:
    return container.orchestrator


@router.post(
    "/chat",
    response_model=ChatResponse,
    summary="Orchestrated chat",
    description=(
        "Classifies intent and routes to web_search / personal_memory / ingest / hybrid. "
        "If the question is too vague (e.g. iPhone price without model/region), "
        "returns intent=`clarify` with follow-up questions. "
        "For word-by-word output use `POST /chat/stream`."
    ),
    responses={
        200: {"description": "Answer with intent, sources, and session id"},
    },
)
def chat(
    body: ChatRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator),
) -> ChatResponse:
    result = orchestrator.handle_chat(
        ChatRequestDTO(
            message=body.message,
            session_id=body.session_id,
            save_to_memory=body.save_to_memory,
        )
    )
    return ChatResponse(
        answer=result.answer,
        intent=result.intent,
        sources=result.sources,
        memory_used=result.memory_used,
        session_id=result.session_id,
        metadata=result.metadata,
    )


@router.post(
    "/chat/stream",
    summary="Streaming chat (SSE, word/token by token)",
    description=(
        "Same orchestration as `/chat`, but streams Server-Sent Events:\n"
        "- `meta` — intent, session_id, optional clarifying_questions\n"
        "- `sources` — web sources (when applicable)\n"
        "- `token` — text chunk (word/token)\n"
        "- `done` — full answer + metadata\n\n"
        "Example: `curl -N -X POST .../chat/stream -H 'Content-Type: application/json' "
        "-d '{\"message\":\"22 karat gold rate today mumbai\"}'`"
    ),
    responses={
        200: {
            "description": "text/event-stream",
            "content": {"text/event-stream": {}},
        }
    },
)
async def chat_stream(
    body: ChatRequest,
    orchestrator: Orchestrator = Depends(get_orchestrator),
) -> StreamingResponse:
    request = ChatRequestDTO(
        message=body.message,
        session_id=body.session_id,
        save_to_memory=body.save_to_memory,
    )

    async def event_gen() -> AsyncIterator[str]:
        # Run sync generator off the event loop in small steps
        loop = asyncio.get_running_loop()
        iterator = orchestrator.stream_chat(request)

        def _next():
            try:
                return next(iterator)
            except StopIteration:
                return None

        while True:
            chunk = await loop.run_in_executor(None, _next)
            if chunk is None:
                break
            yield chunk

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
