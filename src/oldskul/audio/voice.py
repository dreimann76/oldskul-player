"""A voice the relic speaks with.

The Third Encounter stops the music while the relic answers, so the
music's own analyser hears nothing - and the eyes are meant to answer
the voice that is sounding.

**The voice goes to the same analyser, in the same way.**  The file is
decoded as the voice sounds: the samples at the voice's own position
are handed to the analyser's channel input, and the analyser does
exactly the work it does for the music.  There is no second
analyser, no second set of eyes and nothing captured from the sound
card - the voice is another source for the one that is already there.

The voice is *played* through Qt's own sound effects, which is the
path the rune sounds take: it sounds over the music without
disturbing it, and it follows the level the sound effects are set to.
"""

from __future__ import annotations

import logging
import wave
from array import array
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QSoundEffect

from oldskul.audio import silent

logger = logging.getLogger(__name__)


class Voice(QObject):
    """A recorded file the relic plays, and answers to.

    The position of the voice is the caller's to say, because the voice
    is not played by a player that keeps a clock: it is a sound
    effect, and the thing that knows how far into it the encounter is
    is the encounter.
    """

    def __init__(self, path: Path, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._path = Path(path)
        self._effect = QSoundEffect(self)
        self._channels: list[list[float]] = []
        self._rate = 44100
        self._frames = 0
        self._volume = 1.0
        self._data = b""
        self._width = 2
        self._count = 1

    # ---- The file ---------------------------------------------------------

    def _read(self) -> bool:
        """Read the file's samples, so that they can be handed over.

        The samples are kept as they are - twenty-four bits is three
        bytes, little-endian, with the sign in the top bit - and are
        turned into floats only for the window that is wanted.
        """
        if self._channels:
            return True
        try:
            with wave.open(str(self._path), "rb") as handle:
                self._rate = handle.getframerate()
                self._width = handle.getsampwidth()
                self._count = handle.getnchannels()
                self._data = handle.readframes(handle.getnframes())
        except (OSError, wave.Error) as exc:
            logger.warning("The voice %s could not be read: %s", self._path, exc)
            return False
        self._frames = len(self._data) // (self._width * self._count)
        self._channels = [[] for _ in range(self._count)]
        return True

    def _window(self, first: int, count: int) -> list[list[float]]:
        """The frames from the file, one list per channel."""
        stride = self._width * self._count
        start = max(0, first) * stride
        end = min(len(self._data), start + count * stride)
        chunk = self._data[start:end]
        if not chunk:
            return [[] for _ in range(self._count)]
        if self._width == 3:
            values = array("i")
            for index in range(0, len(chunk) - 2, 3):
                value = (
                    chunk[index]
                    | (chunk[index + 1] << 8)
                    | (chunk[index + 2] << 16)
                )
                if value & 0x800000:
                    value -= 0x1000000
                values.append(value)
            scale = 8388608.0
        else:
            values = array("h")
            values.frombytes(chunk[:len(chunk) // 2 * 2])
            scale = 32768.0
        return [
            [
                values[index] / scale
                for index in range(channel, len(values), self._count)
            ]
            for channel in range(self._count)
        ]

    # ---- Playing ----------------------------------------------------------

    def prepare(self) -> bool:
        """Get the voice ready to sound.

        The file is given to the effect before the moment it is
        wanted, so that it is loaded and ready by then.
        """
        if not self._read():
            return False
        if self._effect.source().isEmpty():
            self._effect.setSource(
                QUrl.fromLocalFile(str(self._path.resolve()))
            )
        return True

    def play(self, volume: float = 1.0) -> bool:
        """Sound the voice from the beginning."""
        if not self.prepare():
            logger.warning("The voice %s is not there", self._path)
            return False
        self._volume = max(0.0, min(1.0, float(volume)))
        self._effect.setVolume(silent.volume(self._volume))
        self._effect.play()
        return True

    def stop(self) -> None:
        """Stop the voice."""
        self._effect.stop()

    def is_playing(self) -> bool:
        """Whether the voice is sounding."""
        return self._effect.isPlaying()

    def length(self) -> float:
        """How long the file is, in seconds.

        This is the file's own length, and it is known before the
        voice has been played: a recording has to be told how long the
        sound is going to be.
        """
        if not self._read():
            return 0.0
        if self._rate <= 0:
            return 0.0
        return self._frames / float(self._rate)

    # ---- The analyser -----------------------------------------------------

    def feed(self, analyzer, position: float) -> None:
        """Hand the analyser the samples at the voice's own position.

        The analyser is the music's own, and it does the same work it
        always does: this is only where the samples come from.
        """
        if analyzer is None:
            return
        if not self._channels:
            return
        last = int(max(0.0, float(position)) * self._rate)
        if last <= 0:
            return
        first = max(0, last - analyzer.FFT_SIZE)
        channels = self._window(first, last - first)
        if not channels or not channels[0]:
            return
        analyzer.process_channels(channels, sample_rate=self._rate)
