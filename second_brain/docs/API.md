# API

Base URL (local): `http://127.0.0.1:8000`

## Swagger / OpenAPI

| UI | URL |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| OpenAPI JSON | http://127.0.0.1:8000/openapi.json |

FastAPI generates OpenAPI automatically. Schemas include examples and tag descriptions.

## Postman

Import these files into Postman:

1. [`postman/AI_Second_Brain.postman_collection.json`](../postman/AI_Second_Brain.postman_collection.json)
2. [`postman/AI_Second_Brain.postman_environment.json`](../postman/AI_Second_Brain.postman_environment.json)

Then select environment **AI Second Brain - Local** (`baseUrl=http://127.0.0.1:8000`).

Suggested order: **Health** → **Create Note** → **Chat - Personal Memory** → **Chat - Web Search**.

## GET `/health`

Liveness check.

```bash
curl http://127.0.0.1:8000/health
```

```json
{"status":"ok","app":"AI Second Brain","version":"0.1.0"}
```

## POST `/chat`

Orchestrated Q&A. Classifies intent then routes to web / memory / ingest / hybrid / **clarify**.

If the question is vague (e.g. `iphone 17 price`), response `intent` is `clarify` with follow-up questions (model, storage, country/region).

## POST `/chat/stream`

Same as `/chat`, but **Server-Sent Events** (word/token streaming).

```bash
curl -N -X POST http://127.0.0.1:8000/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message":"22 karat gold rate today mumbai"}'
```

Event types: `meta` → `sources` (optional) → `token`* → `done`.

**Body**

| Field | Type | Default | Description |
|---|---|---|---|
| `message` | string | required | User query |
| `session_id` | string \| null | null | Reuse to group turns |
| `save_to_memory` | bool | true | Persist conversation chunks |

```bash
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Find my old Python notes","save_to_memory":true}'
```

**Response**

```json
{
  "answer": "...",
  "intent": "personal_memory",
  "sources": [{"title":"...","snippet":"...","uri":null,"metadata":{}}],
  "memory_used": true,
  "session_id": "...",
  "metadata": {"confidence": 0.9, "query_rewrite": "..."}
}
```

## POST `/memory/notes`

Save a text note into Chroma.

```bash
curl -X POST http://127.0.0.1:8000/memory/notes \
  -H 'Content-Type: application/json' \
  -d '{"content":"Database design: users, notes, embeddings","title":"DB design","tags":"db"}'
```

## POST `/memory/upload`

Upload `.txt` / `.md` / `.pdf` (multipart form).

```bash
curl -X POST http://127.0.0.1:8000/memory/upload \
  -F 'file=@./notes.pdf' \
  -F 'title=Course notes' \
  -F 'tags=study'
```

## GET `/memory/search`

Direct semantic search (debug / UI).

```bash
curl 'http://127.0.0.1:8000/memory/search?q=python%20notes&k=4&doc_type=note'
```

## GET `/memory/stats`

```bash
curl http://127.0.0.1:8000/memory/stats
```

```json
{"collection":"second_brain","count":12}
```

## DELETE `/memory/{id}`

```bash
curl -X DELETE http://127.0.0.1:8000/memory/<chunk-id>
```
