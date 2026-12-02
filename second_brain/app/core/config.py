from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chroma_path: str = str(BASE_DIR / "chroma_db")
    upload_dir: str = str(BASE_DIR / "data" / "uploads")
    collection_name: str = "second_brain"
    chunk_size: int = 800
    chunk_overlap: int = 120
    retrieval_k: int = 4
    app_name: str = "AI Second Brain"
    app_version: str = "0.1.0"


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    Path(settings.chroma_path).mkdir(parents=True, exist_ok=True)
    Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
    return settings
