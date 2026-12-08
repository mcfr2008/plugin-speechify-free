"""Errors as the ecosystem's APIs answer them: ProblemDetails (RFC 9457) with a fixed `code` and `args`."""

import logging
from http import HTTPStatus
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)

# code -> (status, message). The shared ones have the same code and words as Shared.Api's CommonErrors.
CATALOG: dict[str, tuple[int, str]] = {
    "VALIDATION_FAILED": (400, "One or more fields are invalid (see errors)."),
    "UNAUTHORIZED": (401, "Login required or the token has expired."),
    "SESSION_REVOKED": (
        401,
        "Your session has ended (password or role changed, or signed out by an administrator). Please log in again.",
    ),
    "FORBIDDEN": (403, "You don't have permission for this action."),
    "PASSWORD_CHANGE_REQUIRED": (403, "Set a new password first (POST /api/v1/Users/me/password)."),
    "ROOM_DISPLAY_ONLY": (403, "This login is for the screen at a meeting room's door and can open nothing else."),
    "TV_DISPLAY_ONLY": (403, "This login is for a branch TV screen and can open nothing else."),
    "NOT_FOUND": (404, "The requested record was not found."),
    "INTERNAL_ERROR": (500, "An unexpected error occurred."),
    "SPEECH_PRESET_UNKNOWN": (400, "There is no preset '{preset}' (see GET /api/v1/speech/presets)."),
    "SPEECH_NOTHING_TO_SAY": (400, "The text has nothing that can be read aloud."),
    "SPEECH_UNREADABLE": (400, "Some of the text can't be read in {language} (see args.words): write it another way."),
    "SPEECH_UNAVAILABLE": (
        503,
        "No engine can speak {language} with the voice '{voice}' now. Use the browser's voice with the text of "
        "POST /api/v1/speech/normalize.",
    ),
    "SPEECH_VOICE_UNKNOWN": (400, "There is no voice '{voice}' (see GET /api/v1/speech/voices)."),
}
_CODE_OF_STATUS = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND"}


class ApiError(Exception):
    def __init__(self, code: str, **args: Any) -> None:
        self.code, self.args_ = code, args
        self.status, message = CATALOG[code]
        self.message = message.format(**args)
        super().__init__(self.message)


class ProblemDetails(BaseModel):
    """What every error looks like (for the OpenAPI document)."""

    title: str
    status: int
    detail: str | None = None
    code: str
    args: dict[str, Any] | None = None
    errors: dict[str, list[str]] | None = None
    traceId: str


def _problem(status: int, code: str, headers: dict[str, str] | None = None, **more: Any) -> JSONResponse:
    body = {"title": HTTPStatus(status).phrase, "status": status, "code": code, "traceId": uuid4().hex, **more}
    if status == 401:
        headers = {"WWW-Authenticate": "Bearer", **(headers or {})}
    return JSONResponse(body, status, headers, media_type="application/problem+json")


def add_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(_: Request, error: ApiError) -> JSONResponse:
        return _problem(error.status, error.code, detail=error.message, args=error.args_)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        # Only where and why, never the value sent: the text may hold people's names.
        errors: dict[str, list[str]] = {}
        for e in error.errors():
            field = ".".join(str(part) for part in e["loc"][1:]) or str(e["loc"][0])
            errors.setdefault(field, []).append(e["msg"])
        status, message = CATALOG["VALIDATION_FAILED"]
        return _problem(status, "VALIDATION_FAILED", detail=message, errors=errors)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, error: HTTPException) -> JSONResponse:
        code = _CODE_OF_STATUS.get(error.status_code, f"HTTP_{error.status_code}")
        return _problem(error.status_code, code, dict(error.headers or {}), detail=str(error.detail))

    @app.exception_handler(Exception)
    async def unexpected(_: Request, error: Exception) -> JSONResponse:
        status, message = CATALOG["INTERNAL_ERROR"]
        response = _problem(status, "INTERNAL_ERROR", detail=message)
        logger.error("Unexpected %s, answered as %s", type(error).__name__, response.body.decode())
        return response
