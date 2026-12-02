# Features

## Overview

AI Second Brain is a personal memory assistant that:

1. Stores notes, conversations, and uploaded documents in a vector database
2. Answers questions about your personal history via RAG
3. Answers live/current questions via web search
4. Routes each request through an **intent orchestrator**

## Intent routing

| Intent | When | Behavior |
|---|---|---|
| `web_search` | Live scores, weather, news, “today” facts | DuckDuckGo search → LLM summary |
| `personal_memory` | Notes, past chats, uploaded docs | Chroma semantic search + metadata filters → grounded answer |
| `ingest` | “Remember this…”, “save this note” | Chunk + embed + store |
| `hybrid` | Needs both, or unclear | Memory first + web enrichment |

Classifier supports **Hindi and English** (e.g. “kal main kya search kiya”).

## Conversation memory

`POST /chat` with `save_to_memory=true` (default) stores:

- User message (`doc_type=conversation`)
- Assistant reply (`doc_type=conversation`)

So later you can ask: “What did I ask yesterday?” / “Kal main kya poocha?”

## Notes & uploads

- **Text notes**: `POST /memory/notes`
- **Files**: `POST /memory/upload` (`.txt`, `.md`, `.pdf`)
- Chunked with `RecursiveCharacterTextSplitter`
- Embedded with HuggingFace `sentence-transformers`
- Stored in Chroma with filterable metadata

## Semantic search

- Direct debug/search: `GET /memory/search?q=...&doc_type=note`
- Chat path uses the same retrieval inside the RAG pipeline

## Example flows

### Personal note recall

1. Save: `POST /memory/notes` with Python notes
2. Ask: `POST /chat` → `"Find my old Python notes."`
3. Intent → `personal_memory` → answer from Chroma

### Live match score

1. Ask: `POST /chat` → `"What is today India vs SA match score?"`
2. Intent → `web_search` → DuckDuckGo → answer with sources

### Explicit remember

1. Ask: `POST /chat` → `"Remember this: use clean architecture for Second Brain"`
2. Intent → `ingest` → stored as note chunks
