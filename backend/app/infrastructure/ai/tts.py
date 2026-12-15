"""Text-to-speech subsystem (server-side narration, optional).

The default narration runs in the browser (Web Speech API); this subsystem is
used only when ``settings.tts_provider == "groq"``. ``GroqTTSService`` returns
the WAV plus per-word timings (from Whisper) so captions can follow the voice,
and caches both in the file store so a worker can warm what the API serves.
"""
from __future__ import annotations

import hashlib
import io
import json
from abc import ABC, abstractmethod

import httpx

from app.core.config import Settings
from app.infrastructure.ai.llm import LLMUnavailable
from app.infrastructure.storage.file_storage import IFileStorage


class ITextToSpeech(ABC):
    @abstractmethod
    def synthesize(self, text: str, voice: str | None = None) -> tuple[bytes, list[dict]]:
        """Return ``(wav_bytes, [{word, start, end}, ...])``. Raises ``LLMUnavailable``."""


class GroqTTSService(ITextToSpeech):
    def __init__(self, settings: Settings, storage: IFileStorage) -> None:
        self._s = settings
        self._storage = storage

    def _headers(self) -> dict[str, str]:
        return {"authorization": f"Bearer {self._s.groq_api_key}"}

    def synthesize(self, text: str, voice: str | None = None) -> tuple[bytes, list[dict]]:
        voice = voice or self._s.groq_tts_voice
        key = "tts_cache/" + hashlib.sha256(f"{voice}:{text}".encode()).hexdigest()[:24]
        if self._storage.exists(key + ".wav") and self._storage.exists(key + ".json"):
            return self._storage.read(key + ".wav"), json.loads(self._storage.read(key + ".json"))

        body = {"model": self._s.groq_tts_model, "voice": voice, "input": text, "response_format": "wav"}
        try:
            with httpx.Client(base_url=self._s.groq_base_url, timeout=self._s.llm_timeout_seconds) as c:
                r = c.post("/audio/speech", headers={**self._headers(), "content-type": "application/json"}, json=body)
                r.raise_for_status()
                wav = r.content
        except httpx.HTTPError as e:
            raise LLMUnavailable(str(e)) from e

        timings = self._word_timings(wav)
        self._storage.write(key + ".wav", wav)
        self._storage.write(key + ".json", json.dumps(timings).encode())
        return wav, timings

    def _word_timings(self, wav: bytes) -> list[dict]:
        try:
            with httpx.Client(base_url=self._s.groq_base_url, timeout=self._s.llm_timeout_seconds) as c:
                r = c.post(
                    "/audio/transcriptions",
                    headers=self._headers(),
                    files={"file": ("audio.wav", io.BytesIO(wav), "audio/wav")},
                    data={"model": "whisper-large-v3-turbo", "response_format": "verbose_json",
                          "timestamp_granularities[]": "word"},
                )
        except httpx.HTTPError:
            return []
        if r.status_code != 200:
            return []
        return [
            {"word": w.get("word", "").strip(), "start": w.get("start", 0.0), "end": w.get("end", 0.0)}
            for w in r.json().get("words", [])
        ]
