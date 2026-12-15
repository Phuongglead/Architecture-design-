"""Pre-render one short narration sample per Orpheus persona.

The teacher's AI Lecturer card previews voices by playing these static WAVs
(served from frontend/public/voices/), so previewing never calls the Groq API.
Re-run whenever settings.tts_voices changes.

Run from backend/ with:  uv run python -m scripts.gen_voice_samples
(needs TTS_PROVIDER=groq and GROQ_API_KEY in backend/.env)
"""
from __future__ import annotations

from pathlib import Path

from app.bootstrap import get_container
from app.infrastructure.ai.llm import LLMUnavailable

SAMPLE_TEXT = "Hi, I'm your AI lecturer. This is how I'll sound as I walk you through each lesson."

# backend/scripts/gen_voice_samples.py -> repo root -> frontend/public/voices
OUT_DIR = Path(__file__).resolve().parents[2] / "frontend" / "public" / "voices"


def run() -> None:
    c = get_container()
    if c.tts is None:
        raise SystemExit("TTS_PROVIDER is not 'groq'; set it (and GROQ_API_KEY) to render samples.")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Writing {len(c.settings.tts_voices)} samples to {OUT_DIR}")
    for voice in c.settings.tts_voices:
        try:
            audio, _ = c.tts.synthesize(SAMPLE_TEXT, voice=voice)
        except LLMUnavailable as e:
            print(f"  x {voice}: {e}")
            continue
        (OUT_DIR / f"{voice}.wav").write_bytes(audio)
        print(f"  ok {voice}.wav ({len(audio):,} bytes)")
    print("Done.")


if __name__ == "__main__":
    run()
