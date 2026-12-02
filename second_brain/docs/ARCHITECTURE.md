# Architecture

## Style

Clean Architecture + **Orchestrator** pattern.

```text
API (FastAPI)
  → Application (use cases, orchestrator, pipelines)
    → Domain (models, ports)
  ← Infrastructure (adapters implement ports)
```

Dependency rule: outer layers depend inward. Orchestrator talks only to pipelines and ports — never to Chroma/DuckDuckGo/FastAPI directly.

## Request flow (LangChain LCEL)

```text
Client
  → POST /chat
    → Orchestrator.handle_chat
      → (optional) clarification pre-check
      → LCEL classify_only          # RunnableLambda
      → LCEL RunnableBranch         # intent → pipeline
            web_search        → WebSearchPipeline
            personal_memory   → RagQaPipeline
            ingest            → IngestPipeline
            hybrid            → HybridPipeline (default)
      → optional conversation write-back to VectorStorePort
    → ChatResponse
```

Conceptual LCEL:

```text
# Non-stream (/chat)
classify_only.invoke | RunnableBranch.invoke(
  web_search | personal_memory | ingest | hybrid
)

# Stream (/chat/stream)
classify_only.invoke | stream_branch.stream(
  WebStreamRunnable | InvokeThenWordStreamRunnable...
)
```

Answer generation also uses LCEL:

```text
ChatPromptTemplate | RunnableLambda(LLMPort.complete)
```

See `app/application/chains/intent_router.py`, `stream_runnables.py`, and `answer_chains.py`.

## Layers

| Layer | Responsibility | Key modules |
|---|---|---|
| `api/` | HTTP schemas & routes | `routes/chat.py`, `memory.py`, `health.py` |
| `application/` | Intent, orchestration, pipelines | `orchestrator.py`, `intents.py`, `pipelines/*` |
| `domain/` | Entities + port interfaces | `models.py`, `ports.py` |
| `infrastructure/` | OpenAI, HF embeddings, Chroma, DDG, loaders | `llm/`, `vector/`, `search/`, … |
| `core/` | Settings, logging, DI container | `config.py`, `container.py` |

## Ports

- `LLMPort` — complete / structured complete
- `EmbedderPort` — embed docs/queries
- `VectorStorePort` — add / search / delete / count
- `WebSearchPort` — live search results

## Pipelines

- **Ingest**: split → metadata → vector store
- **RAG QA**: retrieve → grounded LLM answer
- **Web search**: DDG → LLM synthesis
- **Hybrid**: memory + web → combined answer

## Wiring

`core/container.py` builds adapters once and exposes:

- `orchestrator`
- `ingest_pipeline`
- `vector_store`

FastAPI `Depends(get_container)` injects these into routes.
