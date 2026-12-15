import httpx
from app.ingestion.pipeline import ingest_file, set_status
from app.ingestion.recheck import recheck_sources
from app.models import VerificationStatus
from app.rag.engine import RagEngine
from app.rag.query import ACT_1961, ACT_2025
from eval.run_eval import retrieval_metrics, run
from tests.conftest import FakeLLM, register, SYNTH_ACT_2025


def test_recheck_creates_pending_version_only_when_changed(db, store, tmp_path):
    src = tmp_path / "a.txt"; src.write_text(SYNTH_ACT_2025)
    v = ingest_file(db, store, src, title="T", category="act", source_url="https://www.incometax.gov.in/a.html")
    set_status(db, v.id, VerificationStatus.APPROVED)
    body = {"x": SYNTH_ACT_2025.replace("\n", "<br>")}

    def handler(req):
        if req.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /")
        return httpx.Response(200, content=("<html><body>" + body["x"] + "</body></html>").encode(),
                              headers={"content-type": "text/html"})
    client = httpx.Client(transport=httpx.MockTransport(handler))
    r1 = recheck_sources(db, store, client)           # first fetch differs from stored .txt -> new pending version
    assert r1["new_versions"] == 1 and not r1["errors"]
    r2 = recheck_sources(db, store, client)           # latest version is pending now -> skipped
    assert r2["checked"] == 0
    from app.models import DocumentVersion
    vs = db.query(DocumentVersion).filter_by(document_id=v.document_id).order_by(DocumentVersion.version).all()
    assert [x.status for x in vs] == [VerificationStatus.APPROVED, VerificationStatus.PENDING]


def test_recheck_respects_robots(db, store, tmp_path):
    src = tmp_path / "a.txt"; src.write_text(SYNTH_ACT_2025)
    v = ingest_file(db, store, src, title="T", category="act", source_url="https://www.incometax.gov.in/a.html")
    set_status(db, v.id, VerificationStatus.APPROVED)
    client = httpx.Client(transport=httpx.MockTransport(
        lambda r: httpx.Response(200, text="User-agent: *\nDisallow: /") if r.url.path == "/robots.txt" else httpx.Response(200)))
    r = recheck_sources(db, store, client)
    assert r["new_versions"] == 0 and "robots" in r["errors"][0]


def test_non_official_host_rejected(db, store, tmp_path):
    from app.ingestion.fetcher import download, FetchError
    import pytest
    with pytest.raises(FetchError):
        download("https://evil.example.com/a.pdf", tmp_path)


def test_eval_metrics_and_runner(db, seed, retriever):
    p, r, rr = retrieval_metrics([{"act": ACT_2025, "section": "2"}], [(ACT_2025, "2"), (ACT_2025, "3")])
    assert (p, r, rr) == (0.5, 1.0, 1.0)
    rows = [{"id": "a", "question": "widget tax quokka holder section 2", "tax_year": "2026-27",
             "expected": [{"act": ACT_2025, "section": "2"}], "must_contain": ["Charged"]},
            {"id": "b", "question": "zzzz qqqq xyzzy", "tax_year": "2026-27", "unanswerable": True}]
    s, _ = run(rows, RagEngine(retriever, FakeLLM("Charged under section 2 [S1].")), db, use_llm=True)
    assert s["retrieval_recall"] == 1.0 and s["refusal_accuracy"] == 1.0
    assert s["citation_correctness"] == 1.0 and s["unsupported_claim_rate"] == 0.0 and s["keyword_faithfulness"] == 1.0


def _mk(client, h, text, act, title):
    r = client.post("/api/documents/upload", headers=h, files={"file": ("a.txt", text.encode(), "text/plain")},
                    data={"title": title, "category": "act", "act_name": act})
    client.post(f"/api/documents/versions/{r.json()['version_id']}/approve", headers=h)


def test_explorer_compare_mapping_notifications_settings(client):
    admin, _ = register(client, "root@example.com")
    from tests.conftest import SYNTH_ACT_1961
    _mk(client, admin, SYNTH_ACT_2025, ACT_2025, "new"); _mk(client, admin, SYNTH_ACT_1961, ACT_1961, "old")
    assert {a["act"]: a["sections"] for a in client.get("/api/acts", headers=admin).json()}[ACT_2025] >= 3
    tree = client.get("/api/acts/tree", params={"act": ACT_2025}, headers=admin).json()
    assert any(s["section"] == "2" for c in tree for s in c["sections"])
    assert client.get("/api/acts/section", params={"act": ACT_2025, "number": "3"}, headers=admin).json()["heading"].startswith("Exempt")
    assert client.get("/api/acts/section", params={"act": ACT_2025, "number": "999"}, headers=admin).status_code == 404
    # same number in both Acts is NOT treated as a mapping
    c = client.get("/api/compare", params={"old": "2", "new": "2"}, headers=admin).json()
    assert c["old"]["text"] and c["new"]["text"] and c["warning"]
    client.post("/api/mappings", json={"old_section": "2", "new_section": "3", "source_reference": "SYNTHETIC"}, headers=admin)
    assert client.post("/api/mappings", json={"old_section": "2", "new_section": "3"}, headers=admin).status_code == 409
    client.post("/api/mappings", json={"old_section": "9", "new_section": "9", "verified": True}, headers=admin)  # no source
    c = client.get("/api/compare", params={"old": "2"}, headers=admin).json()
    assert c["new"]["section"] == "3" and c["warning"]  # unverified mapping still warns
    assert client.get("/api/notifications", headers=admin).status_code == 200
    s = client.get("/api/admin/settings", headers=admin).json()
    assert "api_key" not in str(s).lower().replace("api_key_set", "") and s["llm"]["model"] == "free-ai"


def test_mapping_requires_staff(client):
    register(client, "root@example.com")
    h, _ = register(client, "u@example.com")
    assert client.post("/api/mappings", json={"old_section": "1", "new_section": "1"}, headers=h).status_code == 403
