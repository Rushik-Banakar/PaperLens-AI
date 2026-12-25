"""One error format for the whole API, with messages that are safe to show to users."""

import logging
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """An expected problem that should be reported to the caller."""

    def __init__(self, status: int, code: str, message: str, retry_after: int | None = None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.retry_after = retry_after


def _error_response(
    request: Request,
    status: int,
    code: str,
    message: str,
    *,
    retry_after: int | None = None,
    details: list[dict[str, str]] | None = None,
) -> JSONResponse:
    request_id = request.state.request_id
    headers = {"X-Request-ID": request_id}
    if retry_after is not None:
        headers["Retry-After"] = str(retry_after)
    return JSONResponse(
        status_code=status,
        headers=headers,
        content={
            "code": code,
            "message": message,
            "request_id": request_id,
            "retryable": status in (429, 503),
            "retry_after": retry_after,
            "details": details or [],
        },
    )


def install_error_handling(app: FastAPI) -> None:
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):
        request.state.request_id = str(uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        return response

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, error: AppError):
        return _error_response(
            request, error.status, error.code, error.message, retry_after=error.retry_after
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, error: RequestValidationError):
        # Report the field and the reason, but never the value: it could be a password.
        details = [
            {"field": ".".join(str(part) for part in item["loc"][1:]), "message": item["msg"]}
            for item in error.errors()
        ]
        return _error_response(
            request, 422, "INVALID_INPUT", "Please check the highlighted fields.", details=details
        )

    @app.exception_handler(HTTPException)
    async def handle_http_error(request: Request, error: HTTPException):
        if error.status_code == 404:
            return _error_response(request, 404, "NOT_FOUND", "Not found.")
        return _error_response(request, error.status_code, "HTTP_ERROR", str(error.detail))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, error: Exception):
        # The server logs the full traceback; this line links it to the request ID.
        logger.error("Request %s failed: %s", request.state.request_id, type(error).__name__)
        return _error_response(
            request, 500, "INTERNAL_ERROR", "Something went wrong. Please try again."
        )
