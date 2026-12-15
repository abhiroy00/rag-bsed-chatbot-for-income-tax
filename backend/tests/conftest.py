"""Test harness. NOTE: all legal text and tax numbers used in tests are SYNTHETIC fixtures, not real law."""
import hashlib
import os
import re
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ["CHROMA_PATH"] = f"{_tmp}/chroma"
os.environ["APP_ENV"] = "test"
os.environ["LLM_MAX_RETRIES"] = "3"
os.environ["MIN_RELEVANCE_SCORE"] = "0.25"   # tests use a weak hashing embedder; production default is 0.45

import pytest
from fastapi.testclient import TestClient

from app.db import Base, SessionLocal, engine
from app.llm.base import ChatMessage, LLMError, LLMProvider, LLMResponse
from app.rag.embeddings import EmbeddingProvider
from app.rag.engine import RagEngine
from app.rag.retriever import Retriever
from app.rag.vectorstore import VectorStore


class HashEmbedder(EmbeddingProvider):
    """TEST-ONLY bag-of-words hashing embedder (avoids downloading a model in unit tests)."""
    dim = 256

    def embed(self, texts):
        out = []
        for t in texts:
            v = [0.0] * self.dim
            for w in re.findall(r"[a-z0-9]+", t.lower()):
                v[int(hashlib.md5(w.encode()).hexdigest(), 16) % self.dim] += 1.0
            n = sum(x * x for x in v) ** 0.5 or 1.0
            out.append([x / n for x in v])
        return out


class FakeLLM(LLMProvider):
    name = "fake"

    def __init__(self, reply="Answer citing [S1].", fail=False):
        self.reply, self.fail, self.calls = reply, fail, []

    def chat(self, messages, **kw):
        self.calls.append(messages)
        if self.fail:
            raise LLMError("down")
        return LLMResponse(self.reply, "fake", 10, 5)

    def stream(self, messages, **kw):
        self.calls.append(messages)
        if self.fail:
            raise LLMError("down")
        for w in self.reply.split(" "):
            yield w + " "


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.close()


@pytest.fixture
def store():
    import uuid
    st = VectorStore(path=":memory:", embedder=HashEmbedder(), name=f"t{uuid.uuid4().hex}")
    return st


@pytest.fixture
def retriever(store):
    return Retriever(store)


@pytest.fixture
def llm():
    return FakeLLM()


@pytest.fixture
def client(store, retriever, llm):
    from app.main import app
    from app import deps
    app.dependency_overrides[deps.get_store] = lambda: store
    app.dependency_overrides[deps.get_retriever] = lambda: retriever
    app.dependency_overrides[deps.get_engine] = lambda: RagEngine(retriever, llm)
    from app.security import rate_limit, auth_rate_limit
    rate_limit.hits.clear(); auth_rate_limit.hits.clear()
    yield TestClient(app)
    app.dependency_overrides.clear()


def register(client, email, pw="a-long-password-1", name=""):
    r = client.post("/api/auth/register", json={"email": email, "password": pw, "full_name": name})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}, r.json()["user"]


SYNTH_ACT_2025 = """SYNTHETIC TEST DOCUMENT - NOT REAL LAW
CHAPTER I PRELIMINARY
1. Short title of the synthetic test act and commencement of the zebra provisions.
CHAPTER II BASIS OF CHARGE
2. Charge of widget tax. The widget tax shall be levied on every quokka holder at the notified rate.
Provided that no widget tax is charged on a quokka holder below the threshold.
3. Exempt llama income. Llama income shall not be included in the total income of a person.
"""

SYNTH_ACT_1961 = """SYNTHETIC TEST DOCUMENT - NOT REAL LAW
CHAPTER I PRELIMINARY
2. Charge of legacy gadget tax. The legacy gadget tax shall be levied on every platypus holder.
"""


@pytest.fixture
def seed(db, store, tmp_path):
    from app.ingestion.pipeline import ingest_file, set_status
    from app.models import VerificationStatus
    from app.rag.query import ACT_1961, ACT_2025
    out = {}
    for key, text, act in (("new", SYNTH_ACT_2025, ACT_2025), ("old", SYNTH_ACT_1961, ACT_1961)):
        p = tmp_path / f"{key}.txt"
        p.write_text(text, encoding="utf-8")
        v = ingest_file(db, store, p, title=f"Synthetic {key}", category="act", act_name=act,
                        source_url=f"https://www.incometaxindia.gov.in/synthetic-{key}")
        set_status(db, v.id, VerificationStatus.APPROVED)
        out[key] = v
    return out
