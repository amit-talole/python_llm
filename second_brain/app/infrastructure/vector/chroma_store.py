from typing import Any, Optional
from uuid import uuid4

from langchain_chroma import Chroma

from app.domain.models import MemoryItem, RetrievedChunk
from app.domain.ports import EmbedderPort, VectorStorePort


class ChromaVectorStore(VectorStorePort):
    def __init__(
        self,
        persist_directory: str,
        collection_name: str,
        embedder: EmbedderPort,
    ):
        self._store = Chroma(
            collection_name=collection_name,
            persist_directory=persist_directory,
            embedding_function=embedder.as_langchain(),
        )

    def add_texts(
        self,
        texts: list[str],
        metadatas: list[dict[str, Any]],
        ids: Optional[list[str]] = None,
    ) -> list[str]:
        doc_ids = ids or [str(uuid4()) for _ in texts]
        self._store.add_texts(texts=texts, metadatas=metadatas, ids=doc_ids)
        return doc_ids

    def add_memory_items(self, items: list[MemoryItem]) -> list[str]:
        texts = [item.content for item in items]
        metadatas = [item.to_metadata() for item in items]
        ids = [item.id for item in items]
        return self.add_texts(texts=texts, metadatas=metadatas, ids=ids)

    def similarity_search(
        self,
        query: str,
        k: int = 4,
        where: Optional[dict[str, Any]] = None,
    ) -> list[RetrievedChunk]:
        kwargs: dict[str, Any] = {"k": k}
        if where:
            kwargs["filter"] = where

        docs_with_scores = self._store.similarity_search_with_score(query, **kwargs)
        chunks: list[RetrievedChunk] = []
        for doc, score in docs_with_scores:
            chunks.append(
                RetrievedChunk(
                    id=str(doc.metadata.get("id") or ""),
                    content=doc.page_content,
                    metadata=dict(doc.metadata or {}),
                    score=float(score),
                )
            )
        return chunks

    def delete(self, ids: list[str]) -> None:
        if ids:
            self._store.delete(ids=ids)

    def count(self) -> int:
        return int(self._store._collection.count())  # noqa: SLF001
