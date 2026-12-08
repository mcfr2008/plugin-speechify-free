"""Puts the service together. Run it with `python -m speech_api`."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .auth import SessionCheck
from .cache import AudioCache
from .catalog import Catalog
from .errors import add_error_handlers
from .normalizer import normalize
from .page import add_page
from .providers import SpeechProvider, local_providers
from .settings import Settings
from .speaker import Speaker
from .speech import SPEECH_HEADERS, router

_CLEAN_EVERY_SECONDS = 600


def create_app(
    settings: Settings | None = None,
    core_users: httpx.BaseTransport | None = None,
    providers: list[SpeechProvider] | None = None,
    trial_token: Callable[[], str] | None = None,
) -> FastAPI:
    """core_users and providers: what answers for Core.Users and the engines in the tests. trial_token: see trial.py."""
    settings = settings or Settings()
    catalog = Catalog(settings)
    speaker = Speaker(
        local_providers(settings.models_dir) if providers is None else providers,
        AudioCache(settings.cache_dir, settings.cache_hours, settings.cache_max_mb),
    )
    for voice in catalog.voices.values():
        for choice in voice.engines:
            if choice.engine not in speaker.providers or choice.voice not in speaker.providers[choice.engine].voices:
                raise ValueError(f"Voice '{voice.name}' has an unknown engine or voice: {choice.engine}, {choice.voice}")

    async def clean_now_and_then() -> None:
        while True:
            await asyncio.to_thread(speaker.clean)
            await asyncio.sleep(_CLEAN_EVERY_SECONDS)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        normalize("เด็ก ๆ")  # loads PyThaiNLP's dictionary now, not in the first caller's request
        await asyncio.to_thread(speaker.load)
        cleaning = asyncio.create_task(clean_now_and_then())
        yield
        cleaning.cancel()
        app.state.session_check.close()

    app = FastAPI(
        title="Speech.Api",
        version=__version__,
        lifespan=lifespan,
        openapi_url="/openapi.json" if settings.docs else None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.catalog = catalog
    app.state.speaker = speaker
    app.state.session_check = SessionCheck(settings, core_users)

    add_error_handlers(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=SPEECH_HEADERS,
    )
    app.include_router(router)

    # Anonymous and outside /api/v1, in the same shape as the other APIs.
    @app.get("/health/live", include_in_schema=False)
    async def live() -> dict:
        return {"status": "Healthy", "version": __version__, "checks": {}}

    @app.get("/health/ready", include_in_schema=False)
    async def ready(response: Response) -> dict:
        """Degraded (200) when some engines can't be used, Unhealthy (503) when none can."""
        checks = {name: "Healthy" if name in speaker.ready else "Unhealthy" for name in speaker.providers}
        if not speaker.ready:
            response.status_code = 503
            return {"status": "Unhealthy", "version": __version__, "checks": checks}
        status = "Healthy" if len(speaker.ready) == len(checks) else "Degraded"
        return {"status": status, "version": __version__, "checks": checks}

    add_page(app, settings, trial_token)
    return app
