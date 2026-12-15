"""Application settings, sourced from environment variables / backend/.env.

Every infrastructure choice (AI provider, file storage, job queue, mail) is a
setting, so the composition root (``app.bootstrap``) can pick the concrete
subsystem implementation without the business layers knowing which one runs.
"""
from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @classmethod
    def settings_customise_sources(
        cls, settings_cls, init_settings, env_settings, dotenv_settings, file_secret_settings
    ):
        # backend/.env takes precedence over process env vars so stale shell
        # ANTHROPIC_* exports on the demo box can't override the local proxy.
        return (init_settings, dotenv_settings, env_settings, file_secret_settings)

    # --- core ---
    app_name: str = "AI Lecturer API"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./ai_lecturer.db"

    # --- auth ---
    jwt_secret: str = "dev-only-change-me-in-production-2026"
    jwt_algorithm: str = "HS256"
    # BR14: a session lasts at most 8h; the frontend also logs out after
    # ``idle_logout_minutes`` without user activity.
    jwt_expire_hours: int = 8
    idle_logout_minutes: int = 30
    # BR13: password-reset links are single-use and expire after this window.
    reset_token_minutes: int = 15

    # --- Claude (local Sonnet 4.6 proxy) ---
    # Defaults target the local proxy; backend/.env is authoritative (see
    # settings_customise_sources) so stale shell ANTHROPIC_* exports don't leak in.
    anthropic_base_url: str = "http://localhost:20128"
    # Bearer token for a local proxy, or a real Anthropic API key (sent as
    # x-api-key). Set exactly one of them.
    anthropic_auth_token: str = ""
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-4.6"
    anthropic_version: str = "2023-06-01"
    llm_timeout_seconds: float = 60.0
    llm_max_retries: int = 2

    # --- AI provider switch ---
    # ai_provider: claude (local proxy) | groq | offline (canned sample answers)
    ai_provider: str = "offline"
    # tts_provider: browser (SpeechSynthesis) | groq (Orpheus, server-side audio)
    tts_provider: str = "browser"

    # --- Groq (OpenAI-compatible chat + Orpheus TTS) ---
    groq_api_key: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"
    groq_model: str = "llama-3.3-70b-versatile"
    groq_tts_model: str = "canopylabs/orpheus-v1-english"
    groq_tts_voice: str = "troy"
    # Selectable Orpheus personas (canopylabs/orpheus-v1-english). The teacher
    # picks one per course; the student narration synthesizes with it.
    tts_voices: list[str] = ["autumn", "diana", "hannah", "austin", "daniel", "troy"]

    # --- server ---
    port: int = 2623

    # --- storage ---
    upload_dir: str = "./uploads"
    # storage_backend: local (filesystem under upload_dir) | s3 (object store).
    # Local is the demo default; s3 lets the API and a separate worker process
    # share files. extract_text/TTS cache both route through the active backend.
    storage_backend: str = "local"
    s3_bucket: str = ""
    s3_endpoint_url: str = ""  # set for MinIO/R2; blank = real AWS
    s3_region: str = "us-east-1"
    aws_access_key_id: str = ""
    aws_secret_access_key: str = ""

    # --- job broker ---
    # broker_url: ""  -> in-process daemon thread (demo default, no infra)
    #             redis://host:port/db -> Redis list broker + separate worker
    # Either way the durable `jobs` table is the source of truth, so a dropped
    # message is recovered by startup reconciliation (at-least-once).
    broker_url: str = ""
    # how often the worker re-scans the jobs table for stranded QUEUED rows
    worker_poll_seconds: float = 5.0
    job_max_attempts: int = 3

    # --- mail (UC04 password reset) ---
    # mail_backend: console (log the message, demo default) | smtp
    mail_backend: str = "console"
    mail_from: str = "AI Lecturer <no-reply@ai-lecturer.local>"
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    # base URL of the Next.js app, used to build links inside e-mails
    frontend_url: str = "http://localhost:3000"

    # --- limits ---
    max_upload_mb: int = 25
    daily_qa_limit: int = 50

    # --- CORS ---
    # 3001 included as a fallback for when :3000 is occupied by another app.
    cors_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    ]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
