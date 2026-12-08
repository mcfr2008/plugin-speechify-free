"""The English Kokoro engine."""

import json
from functools import cache
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

from ..models import MODELS, checked_folder
from .base import Gender
from .english_sounds import english_g2p, english_sounds


@cache
def _kokoro_session(path: Path) -> Any:
    """Keep one copy of the model session in memory."""
    import onnxruntime

    return onnxruntime.InferenceSession(str(path), providers=["CPUExecutionProvider"])


class _Kokoro:
    """A word or sign without a known sound is an error: it would be left out of the sound."""

    name: str
    language: str
    voices: dict[str, Gender]
    settings: frozenset[str] = frozenset()
    packages: tuple[str, ...]
    MAX_PHONEMES: int

    def __init__(self, models_dir: Path) -> None:
        self._models_dir = models_dir
        files = MODELS[self.name]
        self.version = "-".join([*(version(name) for name in self.packages), *(file.sha256[:8] for file in files), "2"])

    def load(self) -> None:
        folder = checked_folder(self._models_dir, self.name)
        self._vocabulary: dict[str, int] = json.loads((folder / "tokenizer.json").read_text("utf-8"))["model"]["vocab"]
        self._styles = {
            voice: np.fromfile(folder / f"{voice}.bin", dtype=np.float32).reshape(-1, 1, 256) for voice in self.voices
        }
        self._load_phonemes(folder)
        self._session = _kokoro_session(folder / "model.onnx")

    def _load_phonemes(self, folder: Path) -> None:
        raise NotImplementedError

    def _phonemes(self, text: str) -> str:
        raise NotImplementedError

    def _halves(self, text: str) -> tuple[str, str]:
        words = text.split()
        middle = len(words) // 2
        return " ".join(words[:middle]), " ".join(words[middle:])

    def _pace(self, length: int) -> float:
        return 1.0

    def _text_to_phonemes(self, text: str) -> str:
        sounds = self._phonemes(text)
        if any(sound not in self._vocabulary for sound in sounds):
            raise ValueError("a word has no known sound")
        return sounds

    def readable(self, text: str) -> bool:
        try:
            self._text_to_phonemes(text)
        except ValueError:
            return False
        return True

    def synthesize(self, text: str, voice: str, rate: float) -> np.ndarray:
        return np.concatenate([self._say(sounds, voice, rate) for sounds in self._in_parts(text)])

    def _in_parts(self, text: str) -> list[str]:
        """The text's phonemes, cut between words when there are too many."""
        sounds = self._text_to_phonemes(text)
        if not sounds:
            raise ValueError("no phonemes")
        if len(sounds) <= self.MAX_PHONEMES:
            return [sounds]
        first, second = self._halves(text)
        if not first or not second:
            raise ValueError("a word is too long")
        return self._in_parts(first) + self._in_parts(second)

    def _say(self, sounds: str, voice: str, rate: float) -> np.ndarray:
        ids = [0, *(self._vocabulary[sound] for sound in sounds), 0]
        inputs = {
            "input_ids": np.array([ids], dtype=np.int64),
            "style": self._styles[voice][len(sounds) - 1],
            "speed": np.array([rate * self._pace(len(sounds))], dtype=np.float32),
        }
        return np.asarray(self._session.run(None, inputs)[0], dtype=np.float32).reshape(-1)


class Kokoro(_Kokoro):
    name = "kokoro"
    language = "en"
    voices: dict[str, Gender] = {
        "am_michael": "male",
        "am_fenrir": "male",
        "af_heart": "female",
        "af_bella": "female",
    }
    packages = ("misaki", "en-core-web-sm", "pythaitts")
    MAX_PHONEMES = 400  # It can take 510, but its makers say it rushes above 400.

    def _load_phonemes(self, folder: Path) -> None:
        english_g2p()

    def _phonemes(self, text: str) -> str:
        return english_sounds(text)
