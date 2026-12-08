"""Engines that make a tone at once, so the tests need no models."""

import threading
import time

import numpy as np

from speech_api.main import create_app
from speech_api.providers import SAMPLE_RATE
from speech_api.settings import Settings

KEY = "a-key-for-these-tests-only-0123456789"


class FakeEngine:
    settings: frozenset[str] = frozenset()
    version = "1"

    def __init__(self, name, voices, language="th"):
        self.name, self.voices, self.language, self.loads = name, voices, language, True
        self.said, self.fails_on, self.sound, self.seconds = [], lambda number: False, None, 0
        self.cannot_read: set[str] = set()
        self._calls, self._lock = 0, threading.Lock()

    def load(self):
        if not self.loads:
            raise RuntimeError("no model")

    def readable(self, text):
        return not any(word in text for word in self.cannot_read)

    def synthesize(self, text, voice, rate):
        with self._lock:
            self._calls += 1
            number = self._calls
        time.sleep(self.seconds)
        if self.fails_on(number):
            raise RuntimeError(f"failed on {text}")
        self.said.append((text, voice, rate))
        if self.sound is not None:
            return self.sound
        return 0.5 * np.sin(np.arange(SAMPLE_RATE // 2, dtype=np.float32) * 0.1)


def fake_engines():
    return [
        FakeEngine("makham", {"newvoice_male": "male", "newvoice_female": "female"}),
        FakeEngine("som", {"thai_som": "female"}),
        FakeEngine("makham-small", {"female": "female"}),
        FakeEngine(
            "kokoro",
            {"am_michael": "male", "am_fenrir": "male", "af_heart": "female", "af_bella": "female"},
            language="en",
        ),
    ]


def settings(**changes) -> Settings:
    return Settings(_env_file=None, **{"jwt_key": KEY, "cache_hours": 0, **changes})


def make_app(configuration, core_users=None, engines=None):
    return create_app(configuration, core_users, fake_engines() if engines is None else engines)
