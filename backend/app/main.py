"""FastAPI application entry point.

Mounts every /api/v1 router, configures CORS for the Next.js origin, maps the
application error hierarchy to ``{"error": {code, message, problems?}}`` so
the frontend never sees a stack trace (NFR-USA-02), and on startup re-enqueues
jobs stranded by a previous crash (NFR-REL-01).
"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routers import (
    analytics,
    auth,
    chapters,
    chat,
    courses,
    dashboard,
    enroll,
    learning,
    materials,
    notifications,
    quiz,
)
from app.bootstrap import get_container
from app.core.config import settings
from app.core.database import init_db
from app.core.errors import AppError


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    get_container().processor.recover_pending()
    yield


app = FastAPI(
    title=settings.app_name,
    version="2.0.0",
    description="AI Lecturer Platform API — IT3120 Phân tích và thiết kế hệ thống.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ---------------- error normalisation ----------------
@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"error": exc.to_dict()})


@app.exception_handler(StarletteHTTPException)
async def http_exc_handler(request: Request, exc: StarletteHTTPException):
    detail = exc.detail
    body = detail if isinstance(detail, dict) else {"code": "error", "message": str(detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": body})


@app.exception_handler(RequestValidationError)
async def validation_exc_handler(request: Request, exc: RequestValidationError):
    first = exc.errors()[0] if exc.errors() else {}
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "validation_error", "message": first.get("msg", "Invalid input.")}},
    )


# ---------------- health / config ----------------
@app.get("/health", tags=["meta"])
def health() -> dict:
    return {"status": "ok", "service": settings.app_name}


@app.get("/health/llm", tags=["meta"])
def health_llm() -> dict:
    return {"llm_reachable": get_container().llm.health(), "provider": settings.ai_provider}


@app.get(f"{settings.api_prefix}/config", tags=["meta"])
def config() -> dict:
    """Public runtime config the frontend reads to pick TTS/AI behaviour."""
    return {
        "ai_provider": settings.ai_provider,
        "tts_provider": settings.tts_provider,
        "tts_voice": settings.groq_tts_voice,
        "tts_voices": settings.tts_voices,
        "idle_logout_minutes": settings.idle_logout_minutes,
    }


for r in (auth, courses, chapters, materials, enroll, learning, quiz, chat, dashboard, analytics, notifications):
    app.include_router(r.router, prefix=settings.api_prefix)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port, reload=True)
