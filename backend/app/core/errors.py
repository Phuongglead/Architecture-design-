"""Application error hierarchy.

Every layer raises these instead of HTTP exceptions; ``app.main`` maps them to
the ``{"error": {"code", "message", "problems?"}}`` response shape (NFR-USA-02).
Domain rule violations subclass them too, so a broken business rule surfaces
as a 409/422 without the domain knowing anything about HTTP.
"""
from __future__ import annotations


class AppError(Exception):
    status_code = 400
    default_code = "error"

    def __init__(self, message: str, *, code: str | None = None, problems: list[str] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.problems = problems

    def to_dict(self) -> dict:
        body: dict = {"code": self.code, "message": self.message}
        if self.problems:
            body["problems"] = self.problems
        return body


class UnauthorizedError(AppError):
    status_code = 401
    default_code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    default_code = "forbidden"


class NotFoundError(AppError):
    status_code = 404
    default_code = "not_found"


class ConflictError(AppError):
    status_code = 409
    default_code = "conflict"


class PayloadTooLargeError(AppError):
    status_code = 413
    default_code = "too_large"


class ValidationError(AppError):
    status_code = 422
    default_code = "validation_error"


class RateLimitedError(AppError):
    status_code = 429
    default_code = "rate_limited"


class ServiceUnavailableError(AppError):
    status_code = 503
    default_code = "unavailable"


# ---- domain rule violations ----
class InvalidStateTransition(ConflictError):
    """An entity was asked to move to a state its state machine forbids."""

    default_code = "invalid_state"


class BusinessRuleViolation(ValidationError):
    """Input is well-formed but breaks a business rule (BRxx)."""

    default_code = "rule_violation"
