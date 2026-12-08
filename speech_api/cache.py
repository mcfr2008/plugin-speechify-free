"""Finished MP3 files, kept for a short time. They may hold people's names, so only the service's user can read them."""

import logging
import os
import tempfile
import time
from pathlib import Path

logger = logging.getLogger(__name__)


class AudioCache:
    """A problem with the disk is logged and never stops the speaking. No hours: nothing is kept."""

    def __init__(self, folder: Path, hours: float, max_mb: int) -> None:
        self._folder, self._seconds, self._max_bytes = folder, hours * 3600, max_mb * 1024 * 1024

    def read(self, key: str) -> bytes | None:
        path = self._folder / f"{key}.mp3"
        try:
            if time.time() - path.stat().st_mtime < self._seconds:
                return path.read_bytes()
        except FileNotFoundError:
            pass
        except OSError as error:
            logger.warning("The audio cache could not be read (%s)", type(error).__name__)
        return None

    def write(self, key: str, audio: bytes) -> None:
        if not self._seconds:
            return
        try:
            self._folder.mkdir(mode=0o700, parents=True, exist_ok=True)
            # Written whole under another name first (readable by the owner only), so nobody reads half a file.
            handle, temporary = tempfile.mkstemp(dir=self._folder, suffix=".part")
            try:
                with os.fdopen(handle, "wb") as file:
                    file.write(audio)
                os.replace(temporary, self._folder / f"{key}.mp3")
            except BaseException:
                Path(temporary).unlink(missing_ok=True)
                raise
        except OSError as error:
            logger.warning("The audio cache could not be written (%s)", type(error).__name__)
        self.purge()

    def purge(self) -> None:
        """Deletes what is too old and then, when there is too much, the oldest."""
        try:
            files = []
            for pattern in ("*.mp3", "*.part"):
                for path in self._folder.glob(pattern):
                    try:
                        files.append((path.stat(), path))
                    except FileNotFoundError:  # another thread was first
                        continue
            files.sort(key=lambda item: item[0].st_mtime, reverse=True)
            # A .part file is only ever a moment old, unless the service was stopped while writing it.
            kept, now = 0, time.time()
            for stat, path in files:
                life = self._seconds if path.suffix == ".mp3" else 600
                kept += stat.st_size
                if now - stat.st_mtime >= life or kept > self._max_bytes:
                    kept -= stat.st_size
                    path.unlink(missing_ok=True)
        except OSError as error:
            logger.warning("The audio cache could not be cleaned (%s)", type(error).__name__)
