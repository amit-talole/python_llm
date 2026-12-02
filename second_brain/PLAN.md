# AI Second Brain – Personal Memory Assistant

## Goal

Build a personal AI that remembers notes, conversations, ideas, and uploaded documents, and can also answer live/current questions via web search.

**Example queries**

- "What project idea did I discuss last month?"
- "What was my previous database design?"
- "Find my old Python notes."
- "What is today’s India vs SA match score?" → live web search
- "Kal main kya search kiya?" → personal memory from vector DB

**Core RAG concepts**

- Metadata filtering
- Semantic search
- Conversation memory
- Intent-based orchestration

---

## Tech Stack

| Layer | Technology |
|---|---|
| API | FastAPI + Uvicorn |
| LLM / RAG | LangChain + OpenAI |
| Vector DB | ChromaDB (persistent) |
| Embeddings | HuggingFace / sentence-transformers |
| Live search | DuckDuckGo |
| Config | pydantic-settings + `.env` |
| Architecture | Clean Architecture + Orchestrator pattern |

---

## Locked Defaults (v1)

- **Single-user** (no auth)
- **LLM**: OpenAI via `langchain-openai`
- **Live search**: DuckDuckGo (no Google API key required)
- **Vector store**: ChromaDB on disk under `./chroma_db/`
- **Embeddings**: local HuggingFace model
- **App root**: `second_brain/` (separate from learning demos)

**Out of scope for v1**

- Multi-user auth
- Frontend UI
- LangGraph
- Google Custom Search API
- Streaming SSE (can add later)

---

## Product Behavior (Intent Routing)

| User ask | Intent | Action |
|---|---|---|
| “India vs SA match score today?” | `web_search` | Search web → answer with sources |
| “Kal main kya search kiya?” / “Find my Python notes” | `personal_memory` | Semantic + metadata filter on Chroma → answer |
| “Remember this: …” / upload note/PDF | `ingest` | Chunk → embed → store with metadata |
| Mix / unclear | `hybrid` | Memory first; enrich/fallback with web if needed |

Every chat turn can optionally be written back to memory (`doc_type=conversation`) so questions like “what did I ask yesterday?” work.

---

## Architecture

### Flow

```text
Client (HTTP)
    → FastAPI (API layer)
        → Application use cases
            → Orchestrator (intent classify → route)
                → web_search pipeline
                → personal_memory (RAG) pipeline
                → ingest pipeline
                → hybrid pipeline
            → VectorStorePort → ChromaDB
            → WebSearchPort → DuckDuckGo
            → LLMPort → OpenAI
```

### Clean Architecture Rule

- **API** → **Application** → **Domain**
- **Infrastructure** implements domain ports
- Orchestrator never imports Chroma/DuckDuckGo/FastAPI directly — only ports

### Folder Layout

```text
second_brain/
  PLAN.md
  README.md
  .env.example
  requirements-second-brain.txt
  app/
    main.py
    api/
      schemas.py
      routes/
        chat.py
        memory.py
        health.py
    application/
      orchestrator.py
      intents.py
      dto.py
      pipelines/
        web_search.py
        rag_qa.py
        ingest.py
        hybrid.py
    domain/
      models.py
      ports.py
    infrastructure/
      llm/openai_llm.py
      vector/chroma_store.py
      search/duckduckgo.py
      embeddings/hf_embeddings.py
      loaders/document_loader.py
    core/
      config.py
      logging.py
  chroma_db/              # Chroma persistence (./chroma_db)
  data/
    uploads/
  docs/
    FEATURES.md
    DATABASE.md
    API.md
    ARCHITECTURE.md
  tests/
```

---

## Orchestrator Pattern

1. **Classify** intent with a structured LLM call:
   - `intent`
   - `confidence`
   - `query_rewrite`
   - optional `filters` (e.g. `doc_type`, date)
2. **Route** to one pipeline
3. **Respond** in a uniform shape:
   - `answer`
   - `intent`
   - `sources[]`
   - `memory_used`
4. **Side effect**: if `save_to_memory=true`, store user + assistant turn in Chroma

Classifier must handle Hindi + English examples:
- Current events / scores / weather → `web_search`
- “mere notes”, “previous design”, “kal kya” → `personal_memory`
- Explicit save/upload → `ingest`

---

## RAG Design

### Ingest

1. Load `.txt`, `.md`, `.pdf`
2. Split with `RecursiveCharacterTextSplitter`
3. Embed with HuggingFace embeddings
4. Store in Chroma with metadata

### Metadata (filterable)

| Field | Example |
|---|---|
| `source` | filename / `chat` / `note` |
| `doc_type` | `note` \| `conversation` \| `document` |
| `title` | short title |
| `tags` | comma-separated tags |
| `created_at` | ISO timestamp |
| `session_id` | chat session id |

### Retrieve + Generate

- Similarity search + optional metadata `where` filter
- Grounded prompt with retrieved chunks
- Cite sources in the answer

---

## API Surface (v1)

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness |
| `POST` | `/chat` | Orchestrated Q&A (`message`, optional `session_id`, `save_to_memory`) |
| `POST` | `/memory/notes` | Save a text note |
| `POST` | `/memory/upload` | Upload file → ingest |
| `GET` | `/memory/search` | Direct semantic search |
| `DELETE` | `/memory/{id}` | Delete by id |
| `GET` | `/memory/stats` | Collection counts |

---

## Config / Environment

`.env.example` keys:

```env
OPENAI_API_KEY=
LLM_MODEL=gpt-4o-mini
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
CHROMA_PATH=./chroma_db
UPLOAD_DIR=./data/uploads
COLLECTION_NAME=second_brain
```


Dependencies to add (besides existing LangChain/Chroma/DDG):

- `fastapi`
- `uvicorn[standard]`
- `python-multipart`
- `pydantic-settings`

---

## Documentation Deliverables

| File | Content |
|---|---|
| `docs/FEATURES.md` | Intents, RAG, conversation memory, upload flows, examples |
| `docs/DATABASE.md` | Chroma collections, metadata schema, paths |
| `docs/API.md` | Endpoints, payloads, sample curl |
| `docs/ARCHITECTURE.md` | Clean layers + orchestrator diagram |

---

## Implementation Order

1. Scaffold package + config + health endpoint
2. Domain ports + Chroma / OpenAI / DuckDuckGo adapters
3. Ingest + RAG QA + web search + hybrid pipelines
4. Intent classifier + Orchestrator + `POST /chat`
5. Memory CRUD / upload routes
6. Docs (`FEATURES`, `DATABASE`, `API`, `ARCHITECTURE`)
7. Smoke tests for intent routing + one RAG round-trip

---

## Success Criteria

- Asking a live question (match score / weather) routes to **web_search** and returns an answer with sources
- Asking about personal notes/history routes to **personal_memory** and retrieves from Chroma
- Uploading a note/PDF makes it searchable via semantic search
- Chat turns can be saved and recalled later
- Code follows clean architecture (API / application / domain / infrastructure)
- Feature, DB, and API docs exist under `docs/`
