# Database

## Store

- **Engine**: ChromaDB (persistent)
- **Path**: `CHROMA_PATH` (default `./chroma_db`)
- **Collection**: `COLLECTION_NAME` (default `second_brain`)

Uploads land in `UPLOAD_DIR` (default `./data/uploads`) before indexing; vector data lives only in Chroma.

## Collection schema

Each chunk is a document with:

| Field | Type | Description |
|---|---|---|
| `id` | string (UUID) | Document id (also used for DELETE) |
| `document` / content | string | Chunk text |
| `embedding` | float[] | HuggingFace embedding vector |
| `metadata` | object | Filterable fields below |

## Metadata

| Key | Values / format | Purpose |
|---|---|---|
| `source` | filename, `note`, `chat`, `chat_ingest` | Origin |
| `doc_type` | `note` \| `conversation` \| `document` | Type filter |
| `title` | string | Display / citation |
| `tags` | comma-separated string | Soft tagging |
| `created_at` | ISO-8601 UTC | Time ordering / filters |
| `session_id` | string | Group chat turns |

## Retrieval

- Semantic similarity via embedding distance
- Optional metadata `where` filters, e.g. `{ "doc_type": "note" }`
- Default `k` from settings (`retrieval_k`, default 4)

## Retention / delete

- `DELETE /memory/{id}` removes that chunk id from Chroma
- No automatic TTL in v1 — clear the `chroma_db` folder to reset

## Paths

```text
second_brain/
  chroma_db/    # Chroma persistence (./chroma_db)
  data/
    uploads/    # Raw uploaded files
```
