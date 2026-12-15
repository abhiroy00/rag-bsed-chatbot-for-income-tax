"""Extensible embedding provider interface. Default: local sentence-transformers (all-MiniLM-L6-v2).
APIsFreeLLM exposes no documented embeddings endpoint, so embeddings are computed locally."""
from abc import ABC, abstractmethod
from functools import lru_cache
from ..config import get_settings


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class SentenceTransformerProvider(EmbeddingProvider):
    def __init__(self, model_name: str):
        from sentence_transformers import SentenceTransformer  # lazy: heavy import
        self.model = SentenceTransformer(model_name)

    def embed(self, texts):
        return self.model.encode(texts, normalize_embeddings=True, show_progress_bar=False).tolist()


@lru_cache
def get_embedder() -> EmbeddingProvider:
    return SentenceTransformerProvider(get_settings().embedding_model)
