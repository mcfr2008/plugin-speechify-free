"""The engines that turn words into sound, behind one interface (base.py)."""

from pathlib import Path

from .base import SAMPLE_RATE, Gender, SpeechProvider, unreadable_parts
from .kokoro import Kokoro
from .thai import MakHam, MakHamSmall, Som

__all__ = ["ENGINES", "SAMPLE_RATE", "Gender", "SpeechProvider", "local_providers", "unreadable_parts"]

# A new engine is added here, and to the voices that use it in config/voices.json.
ENGINES = (MakHam, Som, MakHamSmall, Kokoro)


def local_providers(models_dir: Path) -> list[SpeechProvider]:
    return [engine(models_dir) for engine in ENGINES]
