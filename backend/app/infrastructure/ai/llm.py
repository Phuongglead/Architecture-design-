"""AI subsystem: the ``ILLMService`` interface and its provider implementations.

Strategy + Factory: the business layers depend only on ``ILLMService``;
``create_llm_service`` picks the concrete provider from ``settings.ai_provider``.
Adding a provider means adding one class here (NFR-MNT-01).

* ``ClaudeService``  — Anthropic Messages API, directly (``x-api-key``) or via a
  local proxy (``Authorization: Bearer``). The proxy may answer non-streaming
  calls in OpenAI shape, so ``_extract_text`` reads both shapes.
* ``GroqService``    — OpenAI-compatible chat completions.
* ``OfflineService`` — canned answers, no network; keeps the app usable without
  any API key (NFR-AI-02).
"""
from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from collections.abc import Iterator

import httpx

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError
from app.infrastructure.ai import prompts


class LLMUnavailable(ServiceUnavailableError):
    """The AI provider could not be reached or failed after retries."""

    default_code = "ai_unavailable"


class ILLMService(ABC):
    """What the application needs from a large language model."""

    @abstractmethod
    def complete(self, system: str, user: str, *, max_tokens: int = 1024, temperature: float = 0.4) -> str:
        """Blocking single-turn completion. Raises ``LLMUnavailable``."""

    @abstractmethod
    def stream(
        self, system: str, messages: list[dict], *, max_tokens: int = 1024, temperature: float = 0.3
    ) -> Iterator[str]:
        """Yield the answer as text deltas. Raises ``LLMUnavailable``."""

    @abstractmethod
    def health(self) -> bool:
        """Quick reachability probe for ``/health/llm``."""


def _extract_text(data: dict) -> str:
    """Assistant text from an Anthropic (``content[]``) or OpenAI (``choices[]``) response."""
    content = data.get("content")
    if isinstance(content, list):
        text = "".join(
            b.get("text", "") for b in content if isinstance(b, dict) and b.get("type") == "text"
        )
        if text.strip():
            return text.strip()
    choices = data.get("choices")
    if isinstance(choices, list) and choices:
        msg = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
        c = msg.get("content")
        if isinstance(c, str):
            return c.strip()
        if isinstance(c, list):
            return "".join(b.get("text", "") for b in c if isinstance(b, dict)).strip()
    return ""


def _sse_payloads(resp: httpx.Response) -> Iterator[dict]:
    for line in resp.iter_lines():
        if not line or not line.startswith("data:"):
            continue
        payload = line[len("data:"):].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            yield json.loads(payload)
        except json.JSONDecodeError:
            continue


class ClaudeService(ILLMService):
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json", "anthropic-version": self._s.anthropic_version}
        if self._s.anthropic_api_key:
            headers["x-api-key"] = self._s.anthropic_api_key
        else:
            headers["authorization"] = f"Bearer {self._s.anthropic_auth_token}"
        return headers

    def _client(self, timeout: float | None = None) -> httpx.Client:
        return httpx.Client(base_url=self._s.anthropic_base_url, timeout=timeout or self._s.llm_timeout_seconds)

    def complete(self, system: str, user: str, *, max_tokens: int = 1024, temperature: float = 0.4) -> str:
        body = {
            "model": self._s.anthropic_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
            "system": system,
            "messages": [{"role": "user", "content": user}],
        }
        last_err: Exception | None = None
        for _ in range(self._s.llm_max_retries + 1):
            try:
                with self._client() as client:
                    resp = client.post("/v1/messages", headers=self._headers(), json=body)
                    resp.raise_for_status()
                    return _extract_text(resp.json())
            except httpx.HTTPStatusError as e:
                last_err = e
                if 400 <= e.response.status_code < 500:  # bad request/auth: retrying won't help
                    break
            except (httpx.HTTPError, json.JSONDecodeError) as e:
                last_err = e
        raise LLMUnavailable(str(last_err) if last_err else "LLM request failed")

    def stream(
        self, system: str, messages: list[dict], *, max_tokens: int = 1024, temperature: float = 0.3
    ) -> Iterator[str]:
        body = {
            "model": self._s.anthropic_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "system": system,
            "messages": messages,
            "stream": True,
        }
        try:
            with self._client() as client, client.stream(
                "POST", "/v1/messages", headers=self._headers(), json=body
            ) as resp:
                resp.raise_for_status()
                got_any = False
                for evt in _sse_payloads(resp):
                    delta = evt.get("delta", {}) if evt.get("type") == "content_block_delta" else {}
                    # surface text deltas only, never thinking deltas
                    if delta.get("type") == "text_delta" and delta.get("text"):
                        got_any = True
                        yield delta["text"]
                if got_any:
                    return
        except httpx.HTTPError:
            pass
        # the proxy may not support streaming: fall back to one blocking call
        text = self.complete(system, messages[-1]["content"] if messages else "", max_tokens=max_tokens)
        if text:
            yield text

    def health(self) -> bool:
        try:
            with self._client(timeout=8.0) as client:
                resp = client.post(
                    "/v1/messages",
                    headers=self._headers(),
                    json={"model": self._s.anthropic_model, "max_tokens": 8,
                          "messages": [{"role": "user", "content": "ping"}]},
                )
                return resp.status_code == 200
        except httpx.HTTPError:
            return False


class GroqService(ILLMService):
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _headers(self) -> dict[str, str]:
        return {"content-type": "application/json", "authorization": f"Bearer {self._s.groq_api_key}"}

    def _client(self) -> httpx.Client:
        return httpx.Client(base_url=self._s.groq_base_url, timeout=self._s.llm_timeout_seconds)

    def complete(self, system: str, user: str, *, max_tokens: int = 1024, temperature: float = 0.4) -> str:
        body = {
            "model": self._s.groq_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        try:
            with self._client() as c:
                r = c.post("/chat/completions", headers=self._headers(), json=body)
                r.raise_for_status()
                return _extract_text(r.json())
        except httpx.HTTPError as e:
            raise LLMUnavailable(str(e)) from e

    def stream(
        self, system: str, messages: list[dict], *, max_tokens: int = 1024, temperature: float = 0.3
    ) -> Iterator[str]:
        body = {
            "model": self._s.groq_model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": True,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        try:
            with self._client() as c, c.stream(
                "POST", "/chat/completions", headers=self._headers(), json=body
            ) as r:
                r.raise_for_status()
                got = False
                for evt in _sse_payloads(r):
                    delta = (evt.get("choices") or [{}])[0].get("delta", {}).get("content")
                    if delta:
                        got = True
                        yield delta
                if got:
                    return
        except httpx.HTTPError:
            pass
        text = self.complete(system, messages[-1]["content"] if messages else "", max_tokens=max_tokens)
        if text:
            yield text

    def health(self) -> bool:
        try:
            with self._client() as c:
                return c.get("/models", headers=self._headers()).status_code == 200
        except httpx.HTTPError:
            return False


class OfflineService(ILLMService):
    """Deterministic sample answers so the demo runs with no API key."""

    def complete(self, system: str, user: str, *, max_tokens: int = 1024, temperature: float = 0.4) -> str:
        u = user.lower()
        if "json array" in u or "slide objects" in u:
            return json.dumps(_OFFLINE_DECK)
        if "takeaway" in u:
            return "Grasp the core idea\nConnect it to the bigger picture\nApply it with a quick example"
        if system is prompts.SUGGEST_SYSTEM or "study suggestion" in u:
            return (
                "Review your most recent chapter for ten focused minutes today.\n"
                "Re-take any quiz scoring under 80% to firm up weak spots.\n"
                "Keep your streak alive with one short session."
            )
        m = re.search(r"Slide title:\s*(.+)", user)
        title = m.group(1).strip() if m else "this topic"
        return (
            f"Let's talk about {title}. The key idea here is to connect each point into a "
            "single clear thread you can follow. (Sample offline narration.)"
        )

    def stream(
        self, system: str, messages: list[dict], *, max_tokens: int = 1024, temperature: float = 0.3
    ) -> Iterator[str]:
        answer = (
            "Based on this chapter's materials, here is a concise answer. This is a sample "
            "offline response that mimics the AI lecturer without calling a live model — see "
            "the cited sources above for full detail."
        )
        for word in answer.split(" "):
            yield word + " "

    def health(self) -> bool:
        return True


_OFFLINE_DECK = [
    {"kicker": "OVERVIEW", "title": "Introduction",
     "bullets": ["Why this topic matters", "What we'll cover", "How the pieces fit"],
     "script": "Welcome. In this chapter we map out the big picture before diving into detail, so you always know where each idea fits. This is a sample offline deck that mimics the AI without a live model.",
     "takeaways": ["Know the goal", "See the structure", "Stay oriented"]},
    {"kicker": "CORE IDEA", "title": "The Key Concept",
     "bullets": ["Definition in plain terms", "A concrete example", "A common pitfall"],
     "script": "Here is the central idea, explained simply and tied to a concrete example so it sticks. We also flag a common pitfall to avoid. Sample offline narration.",
     "takeaways": ["Define it clearly", "Anchor with an example", "Avoid the pitfall"]},
    {"kicker": "WRAP UP", "title": "Summary",
     "bullets": ["Recap of the main points", "How to practice", "What comes next"],
     "script": "To wrap up, we revisit the main points and suggest a quick way to practice before the next chapter. Sample offline narration.",
     "takeaways": ["Recap the essentials", "Practice deliberately", "Prepare for next"]},
]


def create_llm_service(settings: Settings) -> ILLMService:
    """Factory: the concrete provider named by ``settings.ai_provider``."""
    providers: dict[str, type[ILLMService]] = {
        "claude": ClaudeService,
        "groq": GroqService,
    }
    cls = providers.get(settings.ai_provider)
    return cls(settings) if cls else OfflineService()
