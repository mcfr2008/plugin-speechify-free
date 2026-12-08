"""Trying the service on this machine without a login: `python -m speech_api.trial`.

It is not the real service: it uses a key made for this run only (never the one in .env), answers only this machine, and
stores no sound. Do not put it behind a proxy or a tunnel: whoever reaches it needs no login.
"""

import argparse
import secrets
import threading
import time
import webbrowser

import httpx
import jwt
import uvicorn
from fastapi import FastAPI
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .main import create_app
from .providers import SpeechProvider
from .settings import Settings

_TOKEN_SECONDS = 2 * 3600  # as Core.Users; the page gets a new one by itself
# Without the second, a web page on the internet could reach this one under a name that it points here (DNS rebinding).
_HOST, _NAMES = "127.0.0.1", ["127.0.0.1", "localhost"]


def trial_settings() -> Settings:
    key = secrets.token_urlsafe(48)
    # Copied, so that these win whatever the environment and .env say.
    return Settings(**{"Jwt__Key": key}).model_copy(
        update={
            "jwt_key": key,
            "core_users_base_url": "",
            "auth_base_url": "",
            "cors_origins": [],
            "cache_hours": 0,
            "host": _HOST,
        }
    )


def create_trial_app(settings: Settings, providers: list[SpeechProvider] | None = None) -> FastAPI:
    def token() -> str:
        claims = {
            "sub": "trial",
            "iss": settings.jwt_issuer,
            "aud": settings.jwt_audience,
            "exp": int(time.time()) + _TOKEN_SECONDS,
        }
        return jwt.encode(claims, settings.jwt_key, "HS256")

    app = create_app(settings, providers=providers, trial_token=token)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=_NAMES, www_redirect=False)
    return app


def _open_when_ready(address: str) -> None:
    for _ in range(240):
        try:
            if httpx.get(f"{address}/health/live", timeout=1).is_success:
                webbrowser.open(f"{address}/page/")
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)


def main() -> None:
    parser = argparse.ArgumentParser(description="Try the voices on this machine, without a login.")
    parser.add_argument("--no-browser", action="store_true", help="do not open the page")
    arguments = parser.parse_args()

    settings = trial_settings()
    address = f"http://{_HOST}:{settings.port}"
    print(f"โหมดทดลอง ใช้ได้เฉพาะเครื่องนี้: {address}/page/  (กด Ctrl+C เพื่อปิด)", flush=True)
    if not arguments.no_browser:
        threading.Thread(target=_open_when_ready, args=(address,), daemon=True).start()
    uvicorn.run(create_trial_app(settings), host=_HOST, port=settings.port, proxy_headers=False)


if __name__ == "__main__":
    main()
