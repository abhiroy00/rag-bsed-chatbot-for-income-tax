from tests.conftest import register, FakeLLM, SYNTH_ACT_2025
from app.rag.query import ACT_2025


def upload(client, headers, private=False, content=SYNTH_ACT_2025, title="Synthetic"):
    return client.post("/api/documents/upload", headers=headers,
                       files={"file": ("a.txt", content.encode(), "text/plain")},
                       data={"title": title, "category": "act", "act_name": ACT_2025, "private": str(private).lower()})


def test_register_login_me(client):
    h, u = register(client, "a@example.com")
    assert u["role"] == "super_admin"  # bootstrap
    assert client.get("/api/auth/me", headers=h).json()["email"] == "a@example.com"
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "wrong-password-1"}).status_code == 401
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "a-long-password-1"}).status_code == 200


def test_weak_password_and_duplicate(client):
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": "short"}).status_code == 422
    register(client, "a@example.com")
    assert client.post("/api/auth/register", json={"email": "a@example.com", "password": "a-long-password-1"}).status_code == 409


def test_auth_required(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401
    assert client.post("/api/chat", json={"question": "hello there"}).status_code == 401


def test_login_rate_limited(client):
    for _ in range(10):
        client.post("/api/auth/login", json={"email": "x@example.com", "password": "nope-nope-nope"})
    assert client.post("/api/auth/login", json={"email": "x@example.com", "password": "nope-nope-nope"}).status_code == 429


def test_rbac_normal_user_cannot_use_admin(client):
    register(client, "root@example.com")
    h, _ = register(client, "u@example.com")
    for path in ("/api/admin/users", "/api/admin/audit-logs", "/api/admin/analytics", "/api/ingestion/jobs"):
        assert client.get(path, headers=h).status_code == 403, path
    assert upload(client, h).status_code == 403  # shared KB upload is staff-only


def test_upload_review_and_chat_flow(client, llm):
    admin, _ = register(client, "root@example.com")
    r = upload(client, admin)
    assert r.status_code == 201 and r.json()["status"] == "pending"
    user, _ = register(client, "u@example.com")
    q = {"question": "widget tax quokka holder section 2", "tax_year": "2026-27"}
    assert client.post("/api/chat", json=q, headers=user).json()["status"] == "no_evidence"  # not approved yet
    assert client.post(f"/api/documents/versions/{r.json()['version_id']}/approve", headers=user).status_code == 403
    assert client.post(f"/api/documents/versions/{r.json()['version_id']}/approve", headers=admin).status_code == 200
    out = client.post("/api/chat", json=q, headers=user).json()
    assert out["status"] == "answered" and out["sources"][0]["section"] == "2"
    chunk = client.get(f"/api/chunks/{out['sources'][0]['chunk_id']}", headers=user)
    assert chunk.status_code == 200 and chunk.json()["page"] == 1
    assert client.post(f"/api/messages/{out['message_id']}/feedback", json={"rating": 1}, headers=user).status_code == 201
    docs = client.get("/api/documents", headers=user).json()
    assert docs[0]["verification_status"] == "approved" and docs[0]["indexed_sections"] >= 3


def test_conversation_isolation(client):
    register(client, "root@example.com")
    a, _ = register(client, "a@example.com")
    b, _ = register(client, "b@example.com")
    cid = client.post("/api/chat", json={"question": "how much tax on salary?", "tax_year": "2026-27"}, headers=a).json()["conversation_id"]
    assert client.get(f"/api/conversations/{cid}", headers=a).status_code == 200
    assert client.get(f"/api/conversations/{cid}", headers=b).status_code == 404
    assert client.post("/api/chat", json={"question": "continue please", "conversation_id": cid}, headers=b).status_code == 404
    assert client.get("/api/conversations", headers=b).json() == []


def test_private_documents_isolated(client):
    register(client, "root@example.com")
    a, _ = register(client, "a@example.com")
    b, _ = register(client, "b@example.com")
    r = upload(client, a, private=True, content="1. Zebra clause.\nPrivate zebra text zebra.", title="Mine")
    assert r.status_code == 201
    q = {"question": "zebra clause private text", "tax_year": "2026-27"}
    assert client.post("/api/chat", json=q, headers=a).json()["status"] == "answered"
    assert client.post("/api/chat", json=q, headers=b).json()["status"] == "no_evidence"
    assert all(d["title"] != "Mine" for d in client.get("/api/documents", headers=b).json())
    cid = client.post("/api/chat", json=q, headers=a).json()["sources"][0]["chunk_id"]
    assert client.get(f"/api/chunks/{cid}", headers=b).status_code == 404


def test_upload_validation(client):
    admin, _ = register(client, "root@example.com")
    r = client.post("/api/documents/upload", headers=admin, files={"file": ("x.exe", b"MZ", "application/octet-stream")},
                    data={"title": "x", "category": "other"})
    assert r.status_code == 422
    r = client.post("/api/documents/upload", headers=admin, files={"file": ("x.txt", b"hi there", "text/plain")},
                    data={"title": "x", "category": "bogus"})
    assert r.status_code == 422


def test_llm_down_gives_503(client, llm):
    admin, _ = register(client, "root@example.com")
    r = upload(client, admin)
    client.post(f"/api/documents/versions/{r.json()['version_id']}/approve", headers=admin)
    llm.fail = True
    resp = client.post("/api/chat", json={"question": "widget tax quokka section 2", "tax_year": "2026-27"}, headers=admin)
    assert resp.status_code == 503 and "APIsFreeLLM" in resp.json()["detail"]


def test_tax_calc_refuses_without_verified_config(client):
    h, _ = register(client, "root@example.com")
    r = client.post("/api/tax/calculate", json={"tax_year": "2026-27", "salary_gross": 1000000}, headers=h)
    assert r.status_code == 409 and "No tax configuration" in r.json()["detail"]


def test_tax_config_verification_flow(client):
    admin, _ = register(client, "root@example.com")
    from tests.test_tax import CFG
    cfg = {k: v for k, v in CFG.items() if k not in ("tax_year", "verified", "source_reference")}
    body = {"tax_year": "2099-00", "config": cfg, "source_reference": "SYNTHETIC TEST"}
    assert client.post("/api/admin/tax-configs", json=body, headers=admin).status_code == 201
    calc = {"tax_year": "2099-00", "regime": "flat", "other_income": 1000000}
    assert client.post("/api/tax/calculate", json=calc, headers=admin).status_code == 409  # unverified
    client.post("/api/admin/tax-configs", json={**body, "verified": True}, headers=admin)
    r = client.post("/api/tax/calculate", json=calc, headers=admin)
    assert r.status_code == 200 and r.json()["breakdown"] and r.json()["source_reference"] == "SYNTHETIC TEST"
    cmp = client.post("/api/tax/calculate", json={"tax_year": "2099-00", "other_income": 1000000}, headers=admin).json()
    assert set(cmp["results"]) == {"flat", "ded"}


def test_security_headers_and_health(client):
    r = client.get("/health")
    assert r.json() == {"status": "ok"} and r.headers["x-content-type-options"] == "nosniff"


def test_sql_injection_in_search_is_inert(client):
    h, _ = register(client, "root@example.com")
    r = client.get("/api/sections/search", params={"q": "'; DROP TABLE users;--"}, headers=h)
    assert r.status_code == 200
    assert client.get("/api/auth/me", headers=h).status_code == 200


def test_conversation_history_returns_citation_details(client):
    admin, _ = register(client, "root@example.com")
    r = upload(client, admin)
    client.post(f"/api/documents/versions/{r.json()['version_id']}/approve", headers=admin)
    out = client.post("/api/chat", json={"question": "widget tax quokka section 2", "tax_year": "2026-27"}, headers=admin).json()
    conv = client.get(f"/api/conversations/{out['conversation_id']}", headers=admin).json()
    c = conv["messages"][-1]["citations"][0]
    assert c["label"] == "Section 2" and c["act_name"] == ACT_2025 and c["page"] == 1 and c["title"]
