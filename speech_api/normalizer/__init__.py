"""Turns written text into the words to be read, the same for every engine.

Each language has a file of rules, each a function text -> text. Their order matters: what is most specific (a date, a
phone number) is read before what is general (any number), and a rule leaves nothing that a later one would read again.
"""

import re
import unicodedata
from collections.abc import Callable

from . import english, thai

Rule = Callable[[str], str]

_RULES: dict[str, tuple[Rule, ...]] = {
    "th": (
        thai.flights,
        thai.times,  # after thai.dates, which needs to know how to read the year
        thai.plates,
        thai.phones,
        thai.money,
        thai.abbreviations,
        thai.codes,
        thai.numbers,
        thai.repeats,
    ),
    "en": (
        english.dates,
        english.flights,
        english.times,
        english.phones,
        english.money,
        english.abbreviations,
        english.codes,
        english.numbers,
    ),
}
LANGUAGES = tuple(_RULES)

_PARTICLES = re.compile(r"(?:ครับ|คับ|ค่ะ|คะ|ค่า)[\s.!?]*$")
_WRONG_PARTICLE = {
    "ครับ": re.compile(r"(?:ค่ะ|คะ)(?=[\s.!?]*$)"),
    "ค่ะ": re.compile(r"(?:ครับ|คับ)(?=[\s.!?]*$)"),
}
_ASKS = re.compile(r"(?:นะ|ไหม|มั้ย|หรือยัง|หรือเปล่า|หรือ)\s*$")  # a woman says คะ after these
_INVISIBLE = re.compile("[​-‍⁠﻿]")


def normalize(
    text: str,
    *,
    language: str = "th-TH",
    lexicon: dict[str, str] | None = None,
    buddhist_year: bool = True,
    particle: str | None = None,
) -> str:
    """The text as it is to be spoken.

    buddhist_year and particle are for Thai only.
    """
    text = _INVISIBLE.sub("", unicodedata.normalize("NFC", text)).replace("ํา", "ำ")
    spoken_language = language.split("-")[0].lower()
    if spoken_language not in _RULES:
        raise ValueError("language must be Thai or English")

    text = thai.thai_digits(text)
    text = thai.company_words(text, lexicon or {})
    if spoken_language == "th":
        text = thai.dates(text, buddhist_year)
    for rule in _RULES[spoken_language]:
        text = rule(text)
    text = _tidy(text)

    if spoken_language == "th" and particle and text:
        text = _with_particle(text, particle)
    return text


def _with_particle(text: str, particle: str) -> str:
    """Ends with the voice's own ครับ or ค่ะ: a man's voice must not say the ค่ะ that someone typed."""
    if wrong := _WRONG_PARTICLE[particle].search(text):
        before = text[: wrong.start()]
        own = "คะ" if particle == "ค่ะ" and _ASKS.search(before) else particle
        return before + own + text[wrong.end() :]
    return text if _PARTICLES.search(text) else text.rstrip(" .") + particle


def _tidy(text: str) -> str:
    lines = (re.sub(r"[^\S\n]+", " ", line).strip() for line in text.splitlines())
    return "\n".join(line for line in lines if line)
