"""The login check every API of the ecosystem makes: Core.Users' token, its scope, and whether its session is open.

The whole router requires a login. A screen's 7-day token (scope tv-display or room-display) reaches only the
endpoints marked with @screens_allowed, as [TvDisplayAllowed] and [RoomDisplayAllowed] do in Shared.Api.
"""

import logging
import time
from collections.abc import Callable
from typing import Annotated, Any

import httpx
import jwt
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .errors import ApiError
from .settings import Settings

logger = logging.getLogger(__name__)

TV_DISPLAY = "tv-display"
ROOM_DISPLAY = "room-display"
PASSWORD_CHANGE = "password-change"
_REFUSED = {
    TV_DISPLAY: "TV_DISPLAY_ONLY",
    ROOM_DISPLAY: "ROOM_DISPLAY_ONLY",
    PASSWORD_CHANGE: "PASSWORD_CHANGE_REQUIRED",
}
_CLOCK_SKEW_SECONDS = 300  # .NET's default, so a token is valid here as long as in the other APIs
_MAX_REMEMBERED = 1000

_bearer = HTTPBearer(auto_error=False, bearerFormat="JWT", description="The token of Core.Users")


def screens_allowed(*scopes: str) -> Callable[[Callable], Callable]:
    """Marks an endpoint a screen's token may call. Mark only what the screen needs."""

    def mark(endpoint: Callable) -> Callable:
        endpoint.screens_allowed = frozenset(scopes)
        return endpoint

    return mark


class SessionCheck:
    """Asks Core.Users whether a token's session is still open, and remembers the answer a minute.

    As Shared.Api's SessionCheck: when Core.Users can't be asked the request goes on, with a warning in the log.
    """

    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self._remember = settings.session_cache_seconds
        self._answers: dict[tuple[str, str], tuple[float, bool]] = {}
        self._client = (
            httpx.Client(base_url=settings.core_users_base_url.rstrip("/") + "/", timeout=3, transport=transport)
            if settings.core_users_base_url
            else None
        )

    def is_closed(self, claims: dict[str, Any], token: str) -> bool:
        username, stamp = claims.get("sub"), claims.get("stamp")
        if self._client is None or not username or not stamp:
            return False
        key, now = (username.strip().lower(), str(stamp)), time.monotonic()
        known = self._answers.get(key)
        if known and known[0] > now:
            return known[1]
        closed = self._ask(token)
        if len(self._answers) >= _MAX_REMEMBERED:
            self._answers = {k: v for k, v in list(self._answers.items()) if v[0] > now}
        self._answers[key] = (now + self._remember, closed)
        return closed

    def _ask(self, token: str) -> bool:
        try:
            response = self._client.get("api/v1/Users/me/session", headers={"Authorization": f"Bearer {token}"})
        except httpx.HTTPError as error:
            logger.warning("Core.Users could not be asked about a session (%s): let through", type(error).__name__)
            return False
        if response.status_code in (401, 403):
            return True
        if not response.is_success:
            logger.warning("Core.Users answered %s about a session: let through", response.status_code)
        return False

    def close(self) -> None:
        if self._client:
            self._client.close()


def require_login(
    request: Request, credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> None:
    if credentials is None:
        raise ApiError("UNAUTHORIZED")
    settings: Settings = request.app.state.settings
    try:
        claims = jwt.decode(
            credentials.credentials,
            settings.jwt_key,
            algorithms=["HS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            leeway=_CLOCK_SKEW_SECONDS,
            options={"require": ["exp", "iss", "aud"]},
        )
    except jwt.InvalidTokenError:
        raise ApiError("UNAUTHORIZED") from None

    if request.app.state.session_check.is_closed(claims, credentials.credentials):
        raise ApiError("SESSION_REVOKED")

    # .NET writes one claim as a string and several of the same name as a list.
    scope = claims.get("scope") or []
    allowed = getattr(request.scope.get("endpoint"), "screens_allowed", frozenset())
    for held in [scope] if isinstance(scope, str) else scope:
        if held in _REFUSED and held not in allowed:
            raise ApiError(_REFUSED[held])
