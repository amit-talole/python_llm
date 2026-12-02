from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field

from app.domain.models import Intent, Source


class HealthResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "status": "ok",
                "app": "AI Second Brain",
                "version": "0.1.0",
            }
        }
    )

    status: str
    app: str
    version: str


class ChatRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "message": "Find my old Python notes",
                    "session_id": None,
                    "save_to_memory": True,
                },
                {
                    "message": "What is today India vs SA match score?",
                    "session_id": None,
                    "save_to_memory": True,
                },
                {
                    "message": "Remember this: use clean architecture for Second Brain",
                    "session_id": "demo-session-1",
                    "save_to_memory": True,
                },
            ]
        }
    )

    message: str = Field(
        ...,
        min_length=1,
        description="User question or command (Hindi/English supported)",
        examples=["Find my old Python notes"],
    )
    session_id: Optional[str] = Field(
        default=None,
        description="Optional session id to group conversation turns",
        examples=["demo-session-1"],
    )
    save_to_memory: bool = Field(
        default=True,
        description="If true, store user+assistant turn in Chroma as conversation",
    )


class ChatResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "answer": "Your Python notes mention FastAPI + Chroma for RAG.",
                "intent": "personal_memory",
                "sources": [
                    {
                        "title": "Python notes",
                        "snippet": "use FastAPI + Chroma for RAG",
                        "uri": "note",
                        "metadata": {"doc_type": "note"},
                    }
                ],
                "memory_used": True,
                "session_id": "demo-session-1",
                "metadata": {"confidence": 0.92, "query_rewrite": "Find Python notes"},
            }
        }
    )

    answer: str
    intent: Intent
    sources: list[Source] = Field(default_factory=list)
    memory_used: bool = False
    session_id: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NoteCreateRequest(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "content": "Database design: users, notes, embeddings tables",
                "title": "DB design",
                "tags": "db,rag",
            }
        }
    )

    content: str = Field(..., min_length=1, description="Note body to embed and store")
    title: str = Field(default="", description="Short title for citations")
    tags: str = Field(default="", description="Comma-separated tags")


class IngestResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "ids": ["a1b2c3d4-e5f6-7890-abcd-ef1234567890"],
                "chunks": 1,
                "message": "Stored note in 1 chunk(s).",
            }
        }
    )

    ids: list[str]
    chunks: int
    message: str


class MemorySearchResponse(BaseModel):
    query: str
    results: list[dict[str, Any]]


class MemoryStatsResponse(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {"collection": "second_brain", "count": 12}
        }
    )

    collection: str
    count: int


class DeleteResponse(BaseModel):
    deleted: bool
    id: str
