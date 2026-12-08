"""/api/v1/speech: what a caller uses. Every endpoint needs a login."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import Field, StringConstraints

from .auth import TV_DISPLAY, require_login, screens_allowed
from .catalog import ApiModel, Catalog, Language, Overrides, Preset, Voice
from .errors import ProblemDetails
from .normalizer import normalize
from .providers import Gender
from .speaker import Speaker

MAX_TEXT = 5000
SPEECH_HEADERS = ["ETag", "Speech-Engine", "Speech-Voice", "Speech-Not-Applied"]
_PARTICLE: dict[Gender, str] = {"male": "ครับ", "female": "ค่ะ"}

router = APIRouter(
    prefix="/api/v1/speech",
    tags=["Speech"],
    dependencies=[Depends(require_login)],
    responses={"default": {"model": ProblemDetails, "description": "ProblemDetails with a code"}},
)


def _catalog(request: Request) -> Catalog:
    return request.app.state.catalog


CatalogDep = Annotated[Catalog, Depends(_catalog)]


def _speaker(request: Request) -> Speaker:
    return request.app.state.speaker


class SpeechRequest(ApiModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT)]
    preset: str | None = Field(None, description="read-aloud when not given")
    overrides: Overrides | None = None
    cache: bool = Field(True, description="false keeps no copy of the sound: for text with people's names")


class NormalizeRequest(ApiModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_TEXT)]
    language: Language | None = Field(None, description="The preset's when not given")
    preset: str | None = Field(None, description="read-aloud when not given")
    overrides: Overrides | None = None


class NormalizeResponse(ApiModel):
    spoken: str


def _spoken(text: str, preset: Preset, catalog: Catalog, gender: Gender) -> str:
    return normalize(
        text,
        language=preset.language,
        lexicon=catalog.lexicon(preset.language),
        buddhist_year=preset.buddhist_year,
        particle=_PARTICLE[gender] if preset.polite_particle else None,
    )


@router.post(
    "",
    operation_id="speak",
    response_class=StreamingResponse,
    responses={200: {"content": {"audio/mpeg": {"schema": {"type": "string", "format": "binary"}}}}},
)
@screens_allowed(TV_DISPLAY)
def speak(
    body: SpeechRequest, catalog: CatalogDep, speaker: Annotated[Speaker, Depends(_speaker)]
) -> StreamingResponse:
    """The text as MP3, sent as it is made. 503 SPEECH_UNAVAILABLE: use the browser's voice.

    Speech-Engine and Speech-Voice say who speaks (a fallback may have another gender). Speech-Not-Applied lists the
    settings that are not in the sound: chime and repeat are the player's.
    """
    preset, voice = catalog.resolve(body.preset, body.overrides)
    speech = speaker.speak(preset, voice, lambda gender: _spoken(body.text, preset, catalog, gender), body.cache)
    headers = {
        "ETag": speech.etag,
        "Cache-Control": "private, no-cache" if body.cache else "no-store",
        "Speech-Engine": speech.engine,
        "Speech-Voice": speech.voice,
    }
    if speech.not_applied:
        headers["Speech-Not-Applied"] = ", ".join(speech.not_applied)
    return StreamingResponse(speech.audio, media_type="audio/mpeg", headers=headers)


# Not async: the rules are plain computing, so FastAPI runs them in a thread and other requests are not held up.
@router.post("/normalize", operation_id="normalize")
@screens_allowed(TV_DISPLAY)
def normalize_text(body: NormalizeRequest, catalog: CatalogDep) -> NormalizeResponse:
    """The words that will be spoken: to check a reading, or for the browser's own voice to say."""
    preset, voice = catalog.resolve(body.preset, body.overrides)
    if body.language:
        preset = preset.model_copy(update={"language": body.language})
    return NormalizeResponse(spoken=_spoken(body.text, preset, catalog, voice.gender))


@router.get("/presets", operation_id="getPresets")
def get_presets(catalog: CatalogDep) -> list[Preset]:
    return list(catalog.presets.values())


@router.get("/voices", operation_id="getVoices")
def get_voices(catalog: CatalogDep) -> list[Voice]:
    return list(catalog.voices.values())
