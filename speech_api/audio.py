"""Text cut into pieces an engine can read, and sound turned into one MP3 as it is made."""

import re

import lameenc
import numpy as np
from pythainlp.tokenize import word_tokenize

from .providers import SAMPLE_RATE

MP3_KBPS = 96
# The engines take 510 phonemes at a time; tests/test_engines.py checks that a piece of this length fits.
MAX_PIECE = 150

# Keep closing marks and repeated stops with the sentence.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+|(?<=[。！？])(?![。！？”’」』）])\s*|(?<=[。！？][”’」』）])\s*|\n+")

# Words that start a clause. A long phrase without spaces is cut before one of them, not in the middle of "ใน|พื้นที่".
_CLAUSE = {"และ", "หรือ", "แต่", "หาก", "ถ้า", "เมื่อ", "เพื่อ", "โดย", "ซึ่ง", "จึง", "ห้าม", "กรุณา", "โปรด", "ขอให้", "ขอเชิญ"}


def pieces(text: str) -> list[tuple[str, bool]]:
    """(piece, whether a sentence ends there). Long sentences are cut at a space, or else between words."""
    found: list[tuple[str, bool]] = []
    for sentence in (s.strip() for s in _SENTENCE_END.split(text)):
        if not any(c.isalnum() for c in sentence):  # only marks: nothing to say
            continue
        parts = _cut(sentence)
        found += [(part, i == len(parts)) for i, part in enumerate(parts, 1)]
    return found


def _cut(sentence: str) -> list[str]:
    parts = [""]
    for phrase in re.findall(r"\S+\s*", sentence):
        words = [phrase] if len(phrase) <= MAX_PIECE else word_tokenize(phrase, engine="newmm-safe")
        for number, word in enumerate(words):
            # Past half of a piece, a clause that would not fit in it starts the next one.
            if word in _CLAUSE and len(parts[-1]) > MAX_PIECE / 2:
                after = next((i for i in range(number + 1, len(words)) if words[i] in _CLAUSE), len(words))
                if len(parts[-1]) + len("".join(words[number:after])) > MAX_PIECE:
                    parts.append("")
            for start in range(0, len(word), MAX_PIECE):
                bit = word[start : start + MAX_PIECE]
                if parts[-1] and len(parts[-1]) + len(bit) > MAX_PIECE:
                    parts.append("")
                parts[-1] += bit
    return [part.strip() for part in parts if part.strip()]


class Mp3:
    def __init__(self, volume: int) -> None:
        self._gain = volume / 100 * 32767
        self._encoder = lameenc.Encoder()
        self._encoder.silence()
        self._encoder.set_channels(1)
        self._encoder.set_in_sample_rate(SAMPLE_RATE)
        self._encoder.set_bit_rate(MP3_KBPS)
        self._encoder.set_quality(2)

    def add(self, sound: np.ndarray, pause_ms: int = 0) -> bytes:
        samples = (np.clip(sound, -1, 1) * self._gain).astype("<i2")
        pause = np.zeros(SAMPLE_RATE * pause_ms // 1000, dtype="<i2")
        return bytes(self._encoder.encode(np.concatenate([samples, pause]).tobytes()))

    def end(self) -> bytes:
        return bytes(self._encoder.flush())
