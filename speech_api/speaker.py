"""Speaks with the first engine that can: the voice's engines in order, from the cache when it was said before.

The first piece is made before anything is sent, so a failing engine is replaced unseen. If one fails later, the next
goes on from the same piece. When none can speak the caller gets 503 and uses the browser's voice.
"""

import hashlib
import json
import logging
import threading
from collections import OrderedDict
from collections.abc import Callable, Iterator
from dataclasses import dataclass

import numpy as np

from .audio import MP3_KBPS, Mp3, pieces
from .cache import AudioCache
from .catalog import Preset, Voice, spoken_language
from .errors import ApiError
from .providers import SAMPLE_RATE, Gender, SpeechProvider, unreadable_parts

logger = logging.getLogger(__name__)

_REMEMBERED_PIECES = 32


@dataclass(frozen=True)
class Speech:
    engine: str
    voice: str
    etag: str
    not_applied: list[str]
    audio: Iterator[bytes]


class Speaker:
    def __init__(self, providers: list[SpeechProvider], cache: AudioCache) -> None:
        self.providers = {provider.name: provider for provider in providers}
        self.ready: set[str] = set()
        self._cache = cache
        self._locks = {name: threading.Lock() for name in self.providers}
        self._recent: OrderedDict[tuple, np.ndarray] = OrderedDict()

    def load(self) -> None:
        for name, provider in self.providers.items():
            try:
                provider.load()
                self.ready.add(name)
            except Exception as error:
                logger.error("The engine %s can't be used: %s: %s", name, type(error).__name__, error)

    def clean(self) -> None:
        self._cache.purge()
        for lock in self._locks.values():
            lock.acquire()
        try:
            self._recent.clear()
        finally:
            for lock in self._locks.values():
                lock.release()

    def speak(self, preset: Preset, voice: Voice, spoken_by: Callable[[Gender], str], keep: bool) -> Speech:
        """spoken_by: the words for a voice of that gender (ครับ or ค่ะ). keep: whether the sound may be stored."""
        language = spoken_language(preset.language)
        choices = [
            (self.providers[choice.engine], choice.voice)
            for choice in voice.engines
            if choice.engine in self.ready and self.providers[choice.engine].language == language
        ]
        unreadable: list[str] = []
        for position, (provider, engine_voice) in enumerate(choices):
            spoken = spoken_by(provider.voices[engine_voice])
            parts = pieces(spoken)
            if not parts:
                raise ApiError("SPEECH_NOTHING_TO_SAY")
            key = self._key(provider, engine_voice, preset, spoken)
            audio = self._cache.read(key) if keep else None
            if audio is None:
                # All of it before the sound starts: afterwards it's too late to say which word it is.
                words = [word for text, _ in parts for word in unreadable_parts(text, provider.readable)]
                if words:
                    unreadable = unreadable or list(dict.fromkeys(words))
                    continue
                try:
                    first = self._say(provider, engine_voice, preset.rate, parts[0][0], keep)
                except Exception as error:
                    self._log_failure(provider, error)
                    continue
                stream = self._stream(choices[position:], preset, parts, first, key if keep else None)
            else:
                stream = iter([audio])
            if position or provider.name != voice.engines[0].engine:
                logger.warning("The voice %s was spoken by its fallback %s", voice.name, provider.name)
            return Speech(provider.name, engine_voice, f'"{key}"', _not_applied(preset, provider), stream)
        if unreadable:
            raise ApiError("SPEECH_UNREADABLE", words=unreadable, language=preset.language)
        raise ApiError("SPEECH_UNAVAILABLE", voice=voice.name, language=preset.language)

    def _stream(
        self,
        choices: list[tuple[SpeechProvider, str]],
        preset: Preset,
        parts: list[tuple[str, bool]],
        first: np.ndarray,
        key: str | None,
    ) -> Iterator[bytes]:
        mp3, made, changed = Mp3(preset.volume), [], False
        for number, (text, sentence_ends) in enumerate(parts):
            sound = first if number == 0 else None
            while sound is None:
                provider, engine_voice = choices[0]
                try:
                    sound = self._say(provider, engine_voice, preset.rate, text, key is not None)
                except Exception as error:
                    self._log_failure(provider, error)
                    choices, changed = choices[1:], True
                    if not choices:
                        # Too late for a 503: breaking off tells the caller that the rest is missing.
                        raise RuntimeError("No engine could finish the reading") from None
            last = number == len(parts) - 1
            block = mp3.add(sound, preset.sentence_pause_ms if sentence_ends and not last else 0)
            if block:
                made.append(block)
                yield block
        made.append(mp3.end())
        # Kept only when one engine read all of it, as the key says. Before the last block, which the caller may not wait for.
        if key and not changed:
            self._cache.write(key, b"".join(made))
        yield made[-1]

    def _say(self, provider: SpeechProvider, voice: str, rate: float, text: str, keep: bool) -> np.ndarray:
        """Several screens often ask for the same announcement at once: it is made once and the others wait for it."""
        wanted = (provider.name, voice, rate, text)
        with self._locks[provider.name]:
            sound = self._recent.get(wanted) if keep else None
            if sound is None:
                sound = provider.synthesize(text, voice, rate)
                _check(sound, text, rate)
                if keep:
                    self._recent[wanted] = sound
                    while len(self._recent) > _REMEMBERED_PIECES:
                        try:
                            self._recent.popitem(last=False)
                        except KeyError:  # another engine's thread was first
                            break
            return sound

    @staticmethod
    def _key(provider: SpeechProvider, voice: str, preset: Preset, spoken: str) -> str:
        what = [provider.name, provider.version, voice, spoken, MP3_KBPS]
        how = [preset.rate, preset.pitch, preset.volume, preset.sentence_pause_ms]
        return hashlib.sha256(json.dumps([what, how]).encode()).hexdigest()

    @staticmethod
    def _log_failure(provider: SpeechProvider, error: Exception) -> None:
        # Never the error's own words: they may repeat the text.
        logger.warning("The engine %s failed (%s): trying the next", provider.name, type(error).__name__)


def _check(sound: np.ndarray, text: str, rate: float) -> None:
    """Some engines fail by making nothing, noise, or minutes of sound for a few words."""
    if sound.ndim != 1 or not sound.size or not np.isfinite(sound).all() or not np.abs(sound).max() > 0.001:
        raise ValueError("no sound")
    if sound.size / SAMPLE_RATE > (5 + 0.5 * len(text)) / rate:
        raise ValueError("far too long")


def _not_applied(preset: Preset, provider: SpeechProvider) -> list[str]:
    """What was asked for and is not in the sound. Chimes and repeats are the player's to do."""
    asked = {
        "pitch": preset.pitch != 0 and "pitch" not in provider.settings,
        "chime": preset.chime != "none",
        "repeat": preset.repeat > 1,
        "thenLanguage": preset.then_language is not None,
    }
    return [name for name, missing in asked.items() if missing]
