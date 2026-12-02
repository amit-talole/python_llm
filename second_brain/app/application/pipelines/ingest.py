from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.domain.models import DocType, Intent, MemoryItem, PipelineResult, Source
from app.domain.ports import VectorStorePort
from app.infrastructure.loaders.document_loader import DocumentLoaderService


class IngestPipeline:
    def __init__(
        self,
        vector_store: VectorStorePort,
        loader: DocumentLoaderService,
    ):
        self._vector_store = vector_store
        self._loader = loader

    def ingest_text(
        self,
        content: str,
        *,
        title: str = "",
        tags: str = "",
        source: str = "note",
        doc_type: DocType = DocType.NOTE,
        session_id: str = "",
    ) -> list[str]:
        chunks = self._loader.split_text(content)
        created_at = datetime.now(timezone.utc).isoformat()
        items = [
            MemoryItem(
                id=str(uuid4()),
                content=chunk,
                source=source,
                doc_type=doc_type,
                title=title or source,
                tags=tags,
                created_at=created_at,
                session_id=session_id,
            )
            for chunk in chunks
            if chunk.strip()
        ]
        if not items:
            return []
        return self._vector_store.add_memory_items(items)

    def ingest_file(
        self,
        path: str | Path,
        *,
        title: str = "",
        tags: str = "",
        session_id: str = "",
    ) -> list[str]:
        file_path = Path(path)
        docs = self._loader.load_and_split(file_path)
        created_at = datetime.now(timezone.utc).isoformat()
        items = [
            MemoryItem(
                id=str(uuid4()),
                content=doc.page_content,
                source=file_path.name,
                doc_type=DocType.DOCUMENT,
                title=title or file_path.stem,
                tags=tags,
                created_at=created_at,
                session_id=session_id,
            )
            for doc in docs
            if doc.page_content.strip()
        ]
        if not items:
            return []
        return self._vector_store.add_memory_items(items)

    def run(
        self,
        content: str,
        *,
        title: str = "",
        tags: str = "",
        session_id: str = "",
    ) -> PipelineResult:
        ids = self.ingest_text(
            content,
            title=title or "Saved note",
            tags=tags,
            source="chat_ingest",
            doc_type=DocType.NOTE,
            session_id=session_id,
        )
        return PipelineResult(
            answer=f"Saved {len(ids)} chunk(s) to your personal memory.",
            intent=Intent.INGEST,
            sources=[
                Source(
                    title=title or "Saved note",
                    snippet=content[:200],
                    metadata={"ids": ids},
                )
            ],
            memory_used=True,
            metadata={"ids": ids, "chunks": len(ids)},
        )
