from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.api.routes import api_router
from app.core.config import get_settings
from app.core.container import get_container
from app.core.logging import get_logger, setup_logging

setup_logging()
logger = get_logger(__name__)

OPENAPI_TAGS = [
    {
        "name": "health",
        "description": "Liveness and service info",
    },
    {
        "name": "chat",
        "description": (
            "Orchestrated chat: classifies intent "
            "(`web_search` | `personal_memory` | `ingest` | `hybrid`) then routes."
        ),
    },
    {
        "name": "memory",
        "description": "Notes, document upload, semantic search, stats, and delete",
    },
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    logger.info("Starting %s v%s", settings.app_name, settings.app_version)
    get_container()
    logger.info("Container ready. Chroma path=%s", settings.chroma_path)
    yield
    logger.info("Shutting down %s", settings.app_name)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "## AI Second Brain – Personal Memory Assistant\n\n"
            "Remembers notes, conversations, ideas, and uploaded documents. "
            "Uses an **orchestrator** to route each request:\n\n"
            "- **web_search** – live facts (scores, weather, news) via DuckDuckGo\n"
            "- **personal_memory** – RAG over ChromaDB\n"
            "- **ingest** – save text into memory\n"
            "- **hybrid** – memory + web\n\n"
            "### Docs\n"
            "- **Swagger UI**: `/docs`\n"
            "- **ReDoc**: `/redoc`\n"
            "- **OpenAPI JSON**: `/openapi.json`\n"
        ),
        lifespan=lifespan,
        openapi_tags=OPENAPI_TAGS,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        contact={"name": "AI Second Brain"},
        license_info={"name": "MIT"},
    )
    app.include_router(api_router)

    def custom_openapi():
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=app.description,
            routes=app.routes,
            tags=OPENAPI_TAGS,
        )
        schema["info"]["x-logo"] = {"altText": "AI Second Brain"}
        app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
