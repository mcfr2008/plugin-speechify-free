"""Voices, presets and the company's words: read once from JSON files and checked when the service starts."""

import json
from pathlib import Path
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from pydantic.alias_generators import to_camel

from .errors import ApiError
from .normalizer import LANGUAGES
from .settings import Settings

_BUILT_IN = Path(__file__).parent / "config"

Language = Annotated[str, Field(pattern=r"^(?:th|en)(?:-[A-Z]{2})?$", examples=["th-TH", "en-US"])]
Tone = Literal["formal", "neutral", "friendly", "urgent"]
Chime = Literal["none", "soft", "two-tone", "alarm"]
Queue = Literal["none", "normal", "important", "emergency"]
Rate = Annotated[float, Field(ge=0.5, le=2.0, description="1.0 is normal speed")]
Pitch = Annotated[int, Field(ge=-50, le=50, description="Percent from the voice's own pitch")]
Volume = Annotated[int, Field(ge=0, le=100, description="Percent")]
SentencePauseMs = Annotated[int, Field(ge=0, le=2000)]
Repeat = Annotated[int, Field(ge=1, le=5, description="How many times it is read")]


def spoken_language(code: str) -> str:
    """The language that is spoken: th for th-TH."""
    return code.split("-")[0]


class ApiModel(BaseModel):
    """camelCase in JSON. An unknown field is an error, so that a misspelt setting is never silently dropped."""

    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, extra="forbid")


class EngineVoice(ApiModel):
    engine: str
    voice: str


class Voice(ApiModel):
    name: str
    language: Language
    gender: Literal["male", "female"]
    character: str = ""
    engines: list[EngineVoice] = Field([], description="Tried in this order; none: only the browser's voice")


class Overrides(ApiModel):
    """Values of the preset to change for one call."""

    language: Language | None = None
    voice: str | None = None
    tone: Tone | None = None
    rate: Rate | None = None
    pitch: Pitch | None = None
    volume: Volume | None = None
    sentence_pause_ms: SentencePauseMs | None = None
    chime: Chime | None = None
    repeat: Repeat | None = None


class Preset(ApiModel):
    name: str
    when: str = ""
    language: Language = "th-TH"
    voice: str
    tone: Tone = "neutral"
    rate: Rate = 1.0
    pitch: Pitch = 0
    volume: Volume = 100
    sentence_pause_ms: SentencePauseMs = 300
    chime: Chime = "none"
    repeat: Repeat = 1
    queue: Queue = "normal"
    polite_particle: bool = Field(False, description="End with ครับ or ค่ะ, by the voice's gender")
    buddhist_year: bool = Field(True, description="Read a ค.ศ. year with no era written as พ.ศ.")
    then_language: Language | None = Field(None, description="Read again in this language (not built yet: part 8)")


# What a tone means as values, for engines that have no styles. A preset's own values already include its tone, so these
# are used only when a call changes the tone: formal-announcement stays at 0.9 and is not slowed down twice.
_TONES: dict[str, dict[str, Any]] = {
    "formal": {"rate": 0.9, "sentence_pause_ms": 600, "polite_particle": True},
    "neutral": {"rate": 1.0, "sentence_pause_ms": 300, "polite_particle": False},
    "friendly": {"rate": 1.05, "sentence_pause_ms": 300, "polite_particle": False},
    "urgent": {"rate": 1.0, "sentence_pause_ms": 200, "polite_particle": False},
}


class Catalog:
    default_preset = "read-aloud"

    def __init__(self, settings: Settings) -> None:
        folder = settings.config_dir
        if folder and not folder.is_dir():
            raise ValueError(f"Speech__ConfigDir is not a folder: {folder}")
        self.voices = _by_name(TypeAdapter(list[Voice]).validate_python(_read(folder, "voices.json")), "voices.json")
        self.presets = _by_name(TypeAdapter(list[Preset]).validate_python(_read(folder, "presets.json")), "presets.json")
        self._lexicons = {}
        for language in LANGUAGES:
            file = "lexicon.json" if language == "th" else f"lexicon.{language}.json"
            words = self._lexicons[language] = TypeAdapter(dict[str, str]).validate_python(_read(folder, file))
            if any(not written.strip() for written in words):
                raise ValueError(f"{file} has an empty word")
        if self.default_preset not in self.presets:
            raise ValueError(f"presets.json must have '{self.default_preset}', the default")
        for preset in self.presets.values():
            if preset.voice not in self.voices:
                raise ValueError(f"Preset '{preset.name}' has an unknown voice '{preset.voice}'")

    def lexicon(self, language: str) -> dict[str, str]:
        return self._lexicons.get(spoken_language(language), {})

    def resolve(self, name: str | None, overrides: Overrides | None) -> tuple[Preset, Voice]:
        """The preset with the call's own values over it, and its voice."""
        name = name or self.default_preset
        if name not in self.presets:
            raise ApiError("SPEECH_PRESET_UNKNOWN", preset=name)
        changes = overrides.model_dump(exclude_none=True) if overrides else {}
        preset = self.presets[name]
        if changes.get("tone", preset.tone) != preset.tone:
            changes = _TONES[changes["tone"]] | changes
        voice = self.voices.get(changes.get("voice", preset.voice))
        if voice is None:
            raise ApiError("SPEECH_VOICE_UNKNOWN", voice=changes["voice"])
        if "voice" in changes:  # an English voice reads English, unless the call says otherwise
            changes = {"language": voice.language} | changes
        elif "language" in changes:  # and a call that asks for English gets an English voice
            voice = self._voice_for(changes["language"], voice)
            changes["voice"] = voice.name
        return preset.model_copy(update=changes), voice

    def _voice_for(self, language: str, preferred: Voice) -> Voice:
        """The preset's voice if it speaks the language, or else one that does, of the same gender when there is one."""

        def speaks(voice: Voice) -> bool:
            return spoken_language(voice.language) == spoken_language(language)

        if speaks(preferred):
            return preferred
        others = [voice for voice in self.voices.values() if speaks(voice)]
        same_gender = [voice for voice in others if voice.gender == preferred.gender]
        return next(iter(same_gender + others), preferred)


def _read(folder: Path | None, name: str) -> Any:
    own = folder / name if folder else None
    path = own if own and own.is_file() else _BUILT_IN / name
    return json.loads(path.read_text(encoding="utf-8"))


def _by_name[T: (Voice, Preset)](items: list[T], file: str) -> dict[str, T]:
    found = {item.name: item for item in items}
    if len(found) != len(items):
        raise ValueError(f"{file} has the same name twice")
    return found
