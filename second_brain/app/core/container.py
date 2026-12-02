from functools import lru_cache

from app.application.intents import IntentClassifier
from app.application.orchestrator import Orchestrator
from app.application.pipelines.hybrid import HybridPipeline
from app.application.pipelines.ingest import IngestPipeline
from app.application.pipelines.rag_qa import RagQaPipeline
from app.application.pipelines.web_search import WebSearchPipeline
from app.application.price_classifier import PriceQueryClassifier
from app.core.config import Settings, get_settings
from app.infrastructure.embeddings.hf_embeddings import HuggingFaceEmbedder
from app.infrastructure.loaders.document_loader import DocumentLoaderService
from app.infrastructure.llm.openai_llm import OpenAILLM
from app.infrastructure.search.duckduckgo import DuckDuckGoSearch
from app.infrastructure.vector.chroma_store import ChromaVectorStore


class Container:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.llm = OpenAILLM(
            api_key=settings.openai_api_key,
            model=settings.llm_model,
        )
        self.embedder = HuggingFaceEmbedder(settings.embedding_model)
        self.vector_store = ChromaVectorStore(
            persist_directory=settings.chroma_path,
            collection_name=settings.collection_name,
            embedder=self.embedder,
        )
        self.search = DuckDuckGoSearch()
        self.loader = DocumentLoaderService(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
        )
        self.price_classifier = PriceQueryClassifier(self.llm)
        self.ingest_pipeline = IngestPipeline(self.vector_store, self.loader)
        self.rag_pipeline = RagQaPipeline(
            self.llm, self.vector_store, retrieval_k=settings.retrieval_k
        )
        self.web_pipeline = WebSearchPipeline(
            self.llm,
            self.search,
            price_classifier=self.price_classifier,
        )
        self.hybrid_pipeline = HybridPipeline(
            self.llm, self.rag_pipeline, self.web_pipeline
        )
        self.classifier = IntentClassifier(
            self.llm, price_classifier=self.price_classifier
        )
        self.orchestrator = Orchestrator(
            classifier=self.classifier,
            web_pipeline=self.web_pipeline,
            rag_pipeline=self.rag_pipeline,
            ingest_pipeline=self.ingest_pipeline,
            hybrid_pipeline=self.hybrid_pipeline,
            vector_store=self.vector_store,
        )


@lru_cache
def get_container() -> Container:
    return Container(get_settings())
