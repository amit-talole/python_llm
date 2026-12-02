from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.api.schemas import (
    DeleteResponse,
    IngestResponse,
    MemorySearchResponse,
    MemoryStatsResponse,
    NoteCreateRequest,
)
from app.application.pipelines.ingest import IngestPipeline
from app.core.container import Container, get_container
from app.domain.ports import VectorStorePort
from app.infrastructure.loaders.document_loader import SUPPORTED_EXTENSIONS

router = APIRouter()


def get_ingest(container: Container = Depends(get_container)) -> IngestPipeline:
    return container.ingest_pipeline


def get_store(container: Container = Depends(get_container)) -> VectorStorePort:
    return container.vector_store


def get_upload_dir(container: Container = Depends(get_container)) -> str:
    return container.settings.upload_dir


def get_collection_name(container: Container = Depends(get_container)) -> str:
    return container.settings.collection_name


@router.post(
    "/notes",
    response_model=IngestResponse,
    summary="Save a text note",
    description="Chunk, embed, and store a text note in ChromaDB.",
)
def create_note(
    body: NoteCreateRequest,
    ingest: IngestPipeline = Depends(get_ingest),
) -> IngestResponse:
    ids = ingest.ingest_text(
        body.content,
        title=body.title or "Untitled note",
        tags=body.tags,
        source="note",
    )
    return IngestResponse(
        ids=ids,
        chunks=len(ids),
        message=f"Stored note in {len(ids)} chunk(s).",
    )


@router.post(
    "/upload",
    response_model=IngestResponse,
    summary="Upload a document",
    description="Upload `.txt`, `.md`, or `.pdf`, then chunk/embed into ChromaDB.",
)
async def upload_document(
    file: UploadFile = File(..., description="Document file (.txt, .md, .pdf)"),
    title: str = Form("", description="Optional title"),
    tags: str = Form("", description="Optional comma-separated tags"),
    ingest: IngestPipeline = Depends(get_ingest),
    upload_dir: str = Depends(get_upload_dir),
) -> IngestResponse:
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {sorted(SUPPORTED_EXTENSIONS)}",
        )

    dest = Path(upload_dir) / f"{uuid4().hex}_{file.filename}"
    content = await file.read()
    dest.write_bytes(content)

    try:
        ids = ingest.ingest_file(
            dest, title=title or Path(file.filename or "").stem, tags=tags
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return IngestResponse(
        ids=ids,
        chunks=len(ids),
        message=f"Uploaded and indexed {file.filename} into {len(ids)} chunk(s).",
    )


@router.get(
    "/search",
    response_model=MemorySearchResponse,
    summary="Semantic search",
    description="Direct vector search over personal memory (debug/UI).",
)
def search_memory(
    q: str = Query(..., min_length=1, description="Search query", examples=["python notes"]),
    k: int = Query(4, ge=1, le=20, description="Number of results"),
    doc_type: str | None = Query(
        None,
        description="Optional metadata filter: note | conversation | document",
        examples=["note"],
    ),
    store: VectorStorePort = Depends(get_store),
) -> MemorySearchResponse:
    where = {"doc_type": doc_type} if doc_type else None
    chunks = store.similarity_search(q, k=k, where=where)
    return MemorySearchResponse(
        query=q,
        results=[
            {
                "id": c.id,
                "content": c.content,
                "score": c.score,
                "metadata": c.metadata,
            }
            for c in chunks
        ],
    )


@router.get(
    "/stats",
    response_model=MemoryStatsResponse,
    summary="Memory stats",
    description="Return Chroma collection name and document count.",
)
def memory_stats(
    store: VectorStorePort = Depends(get_store),
    collection: str = Depends(get_collection_name),
) -> MemoryStatsResponse:
    return MemoryStatsResponse(collection=collection, count=store.count())


@router.delete(
    "/{memory_id}",
    response_model=DeleteResponse,
    summary="Delete memory chunk",
    description="Delete a single chunk from Chroma by id.",
)
def delete_memory(
    memory_id: str,
    store: VectorStorePort = Depends(get_store),
) -> DeleteResponse:
    store.delete([memory_id])
    return DeleteResponse(deleted=True, id=memory_id)
