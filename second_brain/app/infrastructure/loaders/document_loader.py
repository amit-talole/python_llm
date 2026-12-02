from pathlib import Path

from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


SUPPORTED_EXTENSIONS = {".txt", ".md", ".pdf"}


class DocumentLoaderService:
    def __init__(self, chunk_size: int = 800, chunk_overlap: int = 120):
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
        )

    def load_file(self, path: str | Path) -> list[Document]:
        file_path = Path(path)
        suffix = file_path.suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file type '{suffix}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        if suffix == ".pdf":
            loader = PyPDFLoader(str(file_path))
        else:
            loader = TextLoader(str(file_path), encoding="utf-8")

        return loader.load()

    def load_and_split(self, path: str | Path) -> list[Document]:
        docs = self.load_file(path)
        return self._splitter.split_documents(docs)

    def split_text(self, text: str) -> list[str]:
        return self._splitter.split_text(text)
