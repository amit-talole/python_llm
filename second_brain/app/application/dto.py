from typing import Any, Optional

from pydantic import BaseModel, Field

from app.domain.models import Intent, Source


class ChatRequestDTO(BaseModel):
    message: str
    session_id: Optional[str] = None
    save_to_memory: bool = True


class ChatResponseDTO(BaseModel):
    answer: str
    intent: Intent
    sources: list[Source] = Field(default_factory=list)
    memory_used: bool = False
    session_id: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class NoteCreateDTO(BaseModel):
    content: str
    title: str = ""
    tags: str = ""


class IngestResultDTO(BaseModel):
    ids: list[str]
    chunks: int
    message: str
