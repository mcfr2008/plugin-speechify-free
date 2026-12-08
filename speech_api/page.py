"""The page for trying texts and voices (web/), at /page/. It is open to everyone and holds no data: what it shows comes
from the API, with the login of the person using it.
"""

from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Response
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.middleware.gzip import GZipMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from . import __version__
from .settings import Settings

_WEB = Path(__file__).parent / "web"


class _SecurityHeaders:
    def __init__(self, app: ASGIApp, login_origin: str) -> None:
        self._app = app
        policy = (
            "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; "
            f"media-src blob:; connect-src 'self' {login_origin}".rstrip()
            + "; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
        )
        self._headers = {
            "Content-Security-Policy": policy,
            "X-Content-Type-Options": "nosniff",
            "Referrer-Policy": "no-referrer",
            "Permissions-Policy": "microphone=(), camera=(), geolocation=()",
            "Cache-Control": "no-cache",  # asked again each time (ETag), so a new version is seen at once
        }

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                MutableHeaders(scope=message).update(self._headers)
            await send(message)

        await self._app(scope, receive, with_headers)


def add_page(app: FastAPI, settings: Settings, trial_token: Callable[[], str] | None = None) -> None:
    """trial_token: makes a token for whoever opens the page. Only trial.py gives one."""
    login_url = "" if trial_token else (settings.auth_base_url or settings.core_users_base_url).rstrip("/")
    parts = urlsplit(login_url)
    if login_url and (parts.scheme not in ("http", "https") or not parts.netloc or set(parts.netloc) & set(" ;,'\"")):
        raise ValueError("Auth__BaseUrl (or CoreUsers__BaseUrl) is not an http address")

    @app.get("/", include_in_schema=False)
    async def home() -> RedirectResponse:
        return RedirectResponse("page/")

    @app.get("/page/settings.json", include_in_schema=False)
    async def page_settings(response: Response) -> dict[str, str | None]:
        response.headers["Cache-Control"] = "no-store"
        return {
            "version": __version__,
            "loginUrl": login_url,
            "trialToken": trial_token() if trial_token else None,
        }

    files = GZipMiddleware(StaticFiles(directory=_WEB, html=True))
    login_origin = f"{parts.scheme}://{parts.netloc}" if login_url else ""
    app.mount("/page", _SecurityHeaders(files, login_origin))
