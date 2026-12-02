from typing import Any

from langchain_huggingface import HuggingFaceEmbeddings

from app.domain.ports import EmbedderPort


class HuggingFaceEmbedder(EmbedderPort):
    def __init__(self, model_name: str):
        self._embeddings = HuggingFaceEmbeddings(model_name=model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embeddings.embed_documents(texts)

    def embed_query(self, text: str) -> list[float]:
        return self._embeddings.embed_query(text)

    def as_langchain(self) -> Any:
        return self._embeddings
