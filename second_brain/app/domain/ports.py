from abc import ABC, abstractmethod
from collections.abc import Iterator
from typing import Any, Optional

from app.domain.models import MemoryItem, RetrievedChunk


class LLMPort(ABC):
    @abstractmethod
    def complete(self, prompt: str, system: Optional[str] = None) -> str:
        raise NotImplementedError

    @abstractmethod
    def complete_structured(
        self, prompt: str, schema: type, system: Optional[str] = None
    ) -> Any:
        raise NotImplementedError

    def stream(self, prompt: str, system: Optional[str] = None) -> Iterator[str]:
        """Yield text chunks (token/word-ish). Default: split complete() output."""
        text = self.complete(prompt, system=system)
        for word in text.split(" "):
            yield word + " "


class EmbedderPort(ABC):
    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError

    @abstractmethod
    def as_langchain(self) -> Any:
        """Return underlying LangChain embeddings object for vector store wiring."""
        raise NotImplementedError


class VectorStorePort(ABC):
    @abstractmethod
    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]],
        ids: Optional[list[str]] = None,
    ) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def add_memory_items(self, items: list[MemoryItem]) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def similarity_search(
        self,
        query: str,
        k: int = 4,
        where: Optional[dict[str, Any]] = None,
    ) -> list[RetrievedChunk]:
        raise NotImplementedError

    @abstractmethod
    def delete(self, ids: list[str]) -> None:
        raise NotImplementedError

    @abstractmethod
    def count(self) -> int:
        raise NotImplementedError


class WebSearchPort(ABC):
    @abstractmethod
    def search(self, query: str, max_results: int = 5) -> list[dict[str, str]]:
        """Return list of {title, snippet, url}."""
        raise NotImplementedError
