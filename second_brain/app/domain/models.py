from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


class Intent(str, Enum):
    WEB_SEARCH = "web_search"
    PERSONAL_MEMORY = "personal_memory"
    INGEST = "ingest"
    HYBRID = "hybrid"
    CLARIFY = "clarify"


class DocType(str, Enum):
    NOTE = "note"
    CONVERSATION = "conversation"
    DOCUMENT = "document"


class ChatRole(str, Enum):
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"


class ChatMessage(BaseModel):
    role: ChatRole
    content: str
    session_id: Optional[str] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class Source(BaseModel):
    title: str
    snippet: str
    uri: Optional[str] = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class MemoryItem(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid4()))
    content: str
    source: str = "note"
    doc_type: DocType = DocType.NOTE
    title: str = ""
    tags: str = ""
    created_at: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    session_id: str = ""

    def to_metadata(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "doc_type": self.doc_type.value,
            "title": self.title or "",
            "tags": self.tags or "",
            "created_at": self.created_at,
            "session_id": self.session_id or "",
        }


class IntentClassification(BaseModel):
    intent: Intent
    confidence: float = 0.0
    query_rewrite: str = ""
    filters: dict[str, Any] = Field(default_factory=dict)
    content_to_store: Optional[str] = None


class PriceCategory(str, Enum):
    METAL = "metal"
    FUEL = "fuel"
    GROCERY = "grocery"
    ELECTRONICS = "electronics"
    FX = "fx"
    OTHER_PRODUCT = "other_product"
    NOT_PRICE = "not_price"


class PriceQueryClassification(BaseModel):
    """LLM classifier output for any live price / product cost question."""

    is_price_query: bool = False
    category: PriceCategory = PriceCategory.NOT_PRICE
    product: str = ""
    city: str = ""
    region: str = "India"
    unit: str = ""
    attributes: dict[str, Any] = Field(
        default_factory=dict,
        description="Extra specs: karat, pack_size, storage, variant, brand, etc.",
    )
    primary_search_query: str = ""
    search_variants: list[str] = Field(default_factory=list)
    confidence: float = 0.0


class RetrievedChunk(BaseModel):
    id: str
    content: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    score: Optional[float] = None


class PipelineResult(BaseModel):
    answer: str
    intent: Intent
    sources: list[Source] = Field(default_factory=list)
    memory_used: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
