"""APIsFreeLLM provider (OpenAI Chat Completions-compatible).

Only /chat/completions is used (plain + SSE streaming). Embeddings, tool calling and JSON mode are NOT
assumed to be supported. Provider limits (per its docs): 10,000 requests or 10M tokens per IP per day,
32k context. The service logs request metadata, so callers must not send other people's personal data.
"""
import json
import time
import threading
from typing import Iterator
import httpx
from ..config import get_settings
from .base import ChatMessage, LLMError, LLMProvider, LLMResponse


class _RateLimiter:
    """Simple client-side spacing so bursts do not trip provider limits."""
    def __init__(self, min_interval: float = 0.2):
        self.min_interval, self._last, self._lock = min_interval, 0.0, threading.Lock()

    def wait(self):
        with self._lock:
            delta = time.monotonic() - self._last
            if delta < self.min_interval:
                time.sleep(self.min_interval - delta)
            self._last = time.monotonic()


class APIsFreeLLMProvider(LLMProvider):
    name = "apisfreellm"

    def __init__(self, client: httpx.Client | None = None):
        s = get_settings()
        self.s = s
        self.url = s.apisfreellm_base_url.rstrip("/") + "/chat/completions"
        self.headers = {"Authorization": f"Bearer {s.apisfreellm_api_key}", "Content-Type": "application/json"}
        self.client = client or httpx.Client(timeout=s.llm_timeout_seconds)
        self.limiter = _RateLimiter()

    def _payload(self, messages, temperature, max_tokens, stream):
        return {"model": self.s.apisfreellm_model, "messages": [m.as_dict() for m in messages],
                "temperature": temperature, "max_tokens": max_tokens or self.s.llm_max_output_tokens,
                "stream": stream}

    def chat(self, messages, *, temperature=0.1, max_tokens=None) -> LLMResponse:
        payload = self._payload(messages, temperature, max_tokens, False)
        last_err: Exception | None = None
        for attempt in range(self.s.llm_max_retries):
            self.limiter.wait()
            try:
                r = self.client.post(self.url, headers=self.headers, json=payload)
                if r.status_code == 429 or r.status_code >= 500:
                    retry_after = float(r.headers.get("retry-after", 2 ** attempt))
                    last_err = LLMError(f"Provider returned HTTP {r.status_code}")
                    time.sleep(min(retry_after, 20))
                    continue
                if r.status_code >= 400:
                    raise LLMError(f"Provider rejected the request (HTTP {r.status_code}): {r.text[:300]}")
                data = r.json()
                text = data["choices"][0]["message"]["content"]
                usage = data.get("usage") or {}
                return LLMResponse(text=text or "", model=data.get("model", self.s.apisfreellm_model),
                                   prompt_tokens=usage.get("prompt_tokens", 0),
                                   completion_tokens=usage.get("completion_tokens", 0))
            except (httpx.TimeoutException, httpx.TransportError) as e:
                last_err = LLMError(f"Provider unreachable: {e}")
                time.sleep(2 ** attempt)
            except (KeyError, IndexError, ValueError) as e:
                raise LLMError(f"Unexpected provider response format: {e}") from e
        raise LLMError(f"APIsFreeLLM is unavailable after {self.s.llm_max_retries} attempts: {last_err}")

    def stream(self, messages, *, temperature=0.1, max_tokens=None) -> Iterator[str]:
        payload = self._payload(messages, temperature, max_tokens, True)
        self.limiter.wait()
        try:
            with self.client.stream("POST", self.url, headers=self.headers, json=payload) as r:
                if r.status_code >= 400:
                    raise LLMError(f"Provider error HTTP {r.status_code}")
                for line in r.iter_lines():
                    if not line or not line.startswith("data:"):
                        continue
                    chunk = line[5:].strip()
                    if chunk == "[DONE]":
                        return
                    try:
                        delta = json.loads(chunk)["choices"][0].get("delta", {}).get("content")
                    except (ValueError, KeyError, IndexError):
                        continue
                    if delta:
                        yield delta
        except (httpx.TimeoutException, httpx.TransportError) as e:
            raise LLMError(f"Provider unreachable: {e}") from e


def get_llm() -> LLMProvider:
    return APIsFreeLLMProvider()
