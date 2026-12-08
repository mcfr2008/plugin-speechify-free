"""What every engine offers. A cloud engine would be one more class like those in this folder."""

import unicodedata
from collections.abc import Callable
from typing import Literal, Protocol

import numpy as np

SAMPLE_RATE = 24_000  # every engine's, so one reading can go on with another engine

Gender = Literal["male", "female"]


class SpeechProvider(Protocol):
    name: str
    language: str  # the language it reads, such as "th"
    voices: dict[str, Gender]  # its own voice names
    settings: frozenset[str]  # what it can do besides rate and volume: "pitch"
    version: str  # part of the cache key: another version is another sound

    def load(self) -> None:
        """Gets ready to speak, or raises."""

    def readable(self, text: str) -> bool:
        """Whether every word of it has a sound: one without would be left out."""

    def synthesize(self, text: str, voice: str, rate: float) -> np.ndarray:
        """Mono float32 sound at SAMPLE_RATE. Called by several threads at once."""


def unreadable_parts(text: str, readable: Callable[[str], bool]) -> list[str]:
    """The words that can't be read, each once. The whole text when none of them fails alone."""
    if readable(text):
        return []
    runs = [run for word in text.split() for run in _same_script(word)]
    found: list[str] = []
    for run in runs:
        if not readable(run):
            found.append(run)
    return list(dict.fromkeys(found)) or [text]


def _same_script(word: str) -> list[str]:
    """The word cut where its script changes: ยินดีต้อนรับ王先生 is two. Marks and digits stay with what is before them."""
    runs: list[str] = []
    before = None
    for c in word:
        script = unicodedata.name(c, "").split(" ")[0] if c.isalpha() else before
        script = "CJK" if script in ("HIRAGANA", "KATAKANA", "KATAKANA-HIRAGANA") else script
        if runs and (script == before or before is None):
            runs[-1] += c
        else:
            runs.append(c)
        before = script
    return runs
