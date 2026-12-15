"""Lazily-created singletons; tests override these via app.dependency_overrides."""
from functools import lru_cache
from .llm.apisfreellm import get_llm as _get_llm
from .rag.engine import RagEngine
from .rag.retriever import Retriever
from .rag.vectorstore import VectorStore


@lru_cache
def get_store() -> VectorStore:
    return VectorStore()


@lru_cache
def get_retriever() -> Retriever:
    return Retriever(get_store())


def get_engine() -> RagEngine:
    return RagEngine(get_retriever(), _get_llm())
