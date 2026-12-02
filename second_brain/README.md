# AI Second Brain

Personal memory assistant with **intent orchestration** + **RAG** (FastAPI, LangChain, ChromaDB).

See [PLAN.md](PLAN.md) for the full design and [docs/](docs/) for feature / DB / API / architecture notes.

## Quick start

```bash
cd second_brain
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-second-brain.txt

cp .env.example .env
# edit .env and set OPENAI_API_KEY

uvicorn app.main:app --reload --port 8000
```

### Swagger / OpenAPI

| UI | URL |
|---|---|
| Swagger UI | http://127.0.0.1:8000/docs |
| ReDoc | http://127.0.0.1:8000/redoc |
| OpenAPI JSON | http://127.0.0.1:8000/openapi.json |

### Postman

Import:

- `postman/AI_Second_Brain.postman_collection.json`
- `postman/AI_Second_Brain.postman_environment.json`

Select env **AI Second Brain - Local**.

## Example curl

```bash
# Health
curl http://127.0.0.1:8000/health

# Save a note
curl -X POST http://127.0.0.1:8000/memory/notes \
  -H 'Content-Type: application/json' \
  -d '{"content":"My Python notes: use FastAPI + Chroma for RAG","title":"Python notes","tags":"python,rag"}'

# Ask personal memory
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"Find my old Python notes"}'

# Live web question
curl -X POST http://127.0.0.1:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"message":"What is today India vs SA match score?"}'

# Search memory
curl 'http://127.0.0.1:8000/memory/search?q=python%20notes&k=4'

# Stats
curl http://127.0.0.1:8000/memory/stats
```

## Tests

```bash
cd second_brain
python -m pytest tests/ -q
```
