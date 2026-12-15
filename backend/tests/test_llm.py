import json
import httpx
import pytest
from app.llm.apisfreellm import APIsFreeLLMProvider
from app.llm.base import ChatMessage, LLMError

MSG = [ChatMessage("user", "hi")]


def provider(handler):
    return APIsFreeLLMProvider(httpx.Client(transport=httpx.MockTransport(handler)))


def ok(req):
    body = json.loads(req.content)
    assert body["model"] == "free-ai" and req.url.path.endswith("/chat/completions")
    return httpx.Response(200, json={"model": "free-ai", "choices": [{"message": {"content": "hello"}}],
                                     "usage": {"prompt_tokens": 3, "completion_tokens": 1}})


def test_chat_ok():
    r = provider(ok).chat(MSG)
    assert r.text == "hello" and r.prompt_tokens == 3


def test_retries_on_429_then_succeeds(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    calls = {"n": 0}

    def h(req):
        calls["n"] += 1
        return httpx.Response(429, headers={"retry-after": "0"}) if calls["n"] < 3 else ok(req)
    assert provider(h).chat(MSG).text == "hello" and calls["n"] == 3


def test_gives_up_with_clear_error(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    with pytest.raises(LLMError, match="unavailable"):
        provider(lambda r: httpx.Response(503)).chat(MSG)


def test_client_error_not_retried():
    n = {"c": 0}

    def h(r):
        n["c"] += 1
        return httpx.Response(400, text="bad")
    with pytest.raises(LLMError, match="rejected"):
        provider(h).chat(MSG)
    assert n["c"] == 1


def test_malformed_response():
    with pytest.raises(LLMError, match="format"):
        provider(lambda r: httpx.Response(200, json={"nope": 1})).chat(MSG)


def test_stream_parsing():
    sse = ('data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n'
           'data: {"choices":[{"delta":{"content":"lo"}}]}\n\ndata: [DONE]\n\n')
    p = provider(lambda r: httpx.Response(200, text=sse))
    assert "".join(p.stream(MSG)) == "Hello"
