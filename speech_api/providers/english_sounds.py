"""English words as Kokoro's phonemes. Every engine but the Thai ones uses them for the Latin words in its texts."""

import re
import threading
from functools import cache
from typing import Any

from .english_names import phonemes as phonemes_of_unknown

UNKNOWN = "❓"
_lock = threading.Lock()  # spaCy, inside misaki, is not made for several threads


@cache
def english_g2p() -> Any:
    """misaki's English dictionary without espeak-ng (GPL), and english_names.py for unknown words. Both Kokoro models
    share it. en-core-web-sm is one of this project's packages, so misaki has no need to download it."""
    from misaki import en

    def fallback(token: Any) -> tuple[str | None, int | None]:
        sounds = phonemes_of_unknown(token.text)
        return (sounds, 1) if sounds else (None, None)

    return en.G2P(trf=False, british=False, fallback=fallback, unk=UNKNOWN)


# misaki says a lone A as the article ("uh"), also in "building A" and in codes. A capital A is the article only where a
# sentence starts, and not even there before another letter or a digit ("A four is closed").
_LONE_A = re.compile(r"(?<![\w'])A(?![\w'])")
_AFTER_LETTER_A = re.compile(
    r"\s*(?:$|[.,!?;:])|\s+(?:[A-Z]|zero|one|two|three|four|five|six|seven|eight|nine)\b(?!-)"
)


def english_sounds(text: str) -> str:
    def letter(m: re.Match) -> str:
        before = text[: m.start()].rstrip()
        starts = not before or before[-1] in ".!?:\"“"
        return "A" if starts and not _AFTER_LETTER_A.match(text, m.end()) else "[A](/ˈA/)"  # misaki's way to give a sound

    with _lock:
        return english_g2p()(_LONE_A.sub(letter, text))[0]
