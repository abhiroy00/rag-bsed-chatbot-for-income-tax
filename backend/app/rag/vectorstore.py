"""ChromaDB wrapper (cosine space). Chunk metadata is stored for filtering; the DB remains source of truth."""
import chromadb
from ..config import get_settings
from .embeddings import EmbeddingProvider, get_embedder


class VectorStore:
    def __init__(self, path: str | None = None, embedder: EmbeddingProvider | None = None, name="tax_chunks"):
        self.client = chromadb.PersistentClient(path=path or get_settings().chroma_path) if path != ":memory:" \
            else chromadb.EphemeralClient()
        self.col = self.client.get_or_create_collection(name, metadata={"hnsw:space": "cosine"})
        self._embedder = embedder

    @property
    def embedder(self):
        return self._embedder or get_embedder()

    def add(self, ids: list[str], texts: list[str], metas: list[dict]):
        clean = [{k: v for k, v in m.items() if v is not None} for m in metas]
        for i in range(0, len(ids), 64):
            sl = slice(i, i + 64)
            self.col.upsert(ids=ids[sl], documents=texts[sl], metadatas=clean[sl],
                            embeddings=self.embedder.embed(texts[sl]))

    def delete_version(self, version_id: str):
        self.col.delete(where={"version_id": version_id})

    def query(self, text: str, k: int, ids: set[str] | None = None) -> list[tuple[str, float]]:
        """Returns [(chunk_id, cosine_similarity)]. `ids` restricts to an allowed set (visibility filtering)."""
        n = self.col.count()
        if n == 0:
            return []
        res = self.col.query(query_embeddings=self.embedder.embed([text]), n_results=min(max(k * 4, k), n))
        out = [(i, 1.0 - d) for i, d in zip(res["ids"][0], res["distances"][0])]
        if ids is not None:
            out = [o for o in out if o[0] in ids]
        return out[:k]
