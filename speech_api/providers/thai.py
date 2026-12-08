"""MakHam and Som: the Thai engines, through PyThaiTTS."""

import re
import threading
from importlib.metadata import version
from pathlib import Path
from typing import Any

import numpy as np

from ..models import MODELS, checked_folder
from .base import Gender


class _PyThaiTts:
    """PyThaiTTS's engines keep the speed on themselves, so each one reads one text at a time."""

    language = "th"
    settings: frozenset[str] = frozenset()

    def __init__(self, models_dir: Path) -> None:
        self._models_dir = models_dir
        self._lock = threading.Lock()
        self._model: Any = None
        files = MODELS.get(self.name, ())
        # The last number is our own code's (this file): raise it when that changes the sound.
        self.version = "-".join([version("pythaitts"), *(file.sha256[:8] for file in files), "2"])

    def _prepare(self, model: Any) -> None:
        """PyThaiTTS's own phonemes, with the changes of this file."""
        made = model._text_to_phonemes
        model._text_to_phonemes = lambda text, *args, **kwargs: self._changed(made(text, *args, **kwargs))
        self._model = model

    def _changed(self, phonemes: str) -> str:
        return phonemes

    def readable(self, text: str) -> bool:
        """PyThaiTTS gives back the letters it doesn't know, and its engines then leave them out.

        One word at a time: among others, a word that it can't read at all is left out of the phonemes too.
        """
        for word in re.sub("[ๆฯ]", "", text).split():  # marks, not words
            sounds = self._model._text_to_phonemes(word)
            if any(c.isalnum() and c in word and c not in self._model._vocab for c in sounds):
                return False
            if any(c.isalnum() for c in word) and not any(c.isalnum() for c in sounds):
                return False
        return True

    def synthesize(self, text: str, voice: str, rate: float) -> np.ndarray:
        if not self.readable(text):
            raise ValueError("a word has no known sound")
        with self._lock:
            self._model.speed = rate
            return np.asarray(self._generate(text, voice), dtype=np.float32)

    def _generate(self, text: str, voice: str) -> np.ndarray:
        return self._model.generate(text)


class _LowKha(_PyThaiTts):
    """ค่ะ in a low tone. The user chose it by ear on 2026-12-01: in the falling one, the pitch rose again at the end."""

    _KHA = re.compile(r"(?<![^\s.])kʰaʔ↘(?!\S)")

    def _changed(self, phonemes: str) -> str:
        return self._KHA.sub("kʰaʔ↓", phonemes)


class MakHam(_LowKha):
    name = "makham"
    voices: dict[str, Gender] = {"newvoice_male": "male", "newvoice_female": "female"}

    def load(self) -> None:
        from pythaitts.pretrained.makham import MakHamTTS

        folder = checked_folder(self._models_dir, self.name)
        model = MakHamTTS(
            model_path=folder / "kokoro_thai.onnx",
            config_path=folder / "config.json",
            voicepack_path=folder / "newvoice_male.npy",
            speaker_idx="newvoice_male",
        )
        # Put in by hand so that PyThaiTTS (its exact version is pinned) never downloads the second voice.
        model._voicepacks["newvoice_female"] = np.load(folder / "newvoice_female.npy", allow_pickle=False)
        self._prepare(model)

    def _generate(self, text: str, voice: str) -> np.ndarray:
        return self._model.generate(text, speaker_idx=voice)


class Som(_LowKha):
    name = "som"
    voices: dict[str, Gender] = {"thai_som": "female"}

    def load(self) -> None:
        from pythaitts.pretrained.fastthaig2p.tts import TTS

        folder = checked_folder(self._models_dir, self.name)
        model = TTS(
            model_path=folder / "kokoro_thai.onnx",
            voicepack_path=folder / "thai_som.npy",
            config_path=folder / "config.json",
        )
        self._prepare(model)


class MakHamSmall(_PyThaiTts):
    """Comes inside the PyThaiTTS package, so it speaks even when nothing was downloaded."""

    name = "makham-small"
    voices: dict[str, Gender] = {"female": "female"}

    def load(self) -> None:
        from pythaitts.pretrained.makham import MakHamTTSParadee

        self._prepare(MakHamTTSParadee())
