"""The Final Transmission: the sound of the revelation, and the sight.

The conversation has been won.  The relic says the last thing it has
to say, in a voice that is not a voice, and it changes while it says
it.

**The transformation follows the soundtrack's own position.**  The
soundtrack is played by a media player, and the player knows where it
is; the sight is built from that position, not from a clock.  A
sound card that stutters, a window that is busy, a machine that is
slow: the sight is still in step with the sound, because both of them
are reading the same thing.

**The sound goes into the music's own analyser**, exactly as the
First Contact's voice does.  There is one analyser and one pair of
eyes, and the relic's eyes answer the transmission because the
transmission is being heard by the same analyser that the music would
have been heard by.  Nothing is captured from the sound card and
nothing is decoded twice.

The music is **not** touched here.  The encounter stopped it, and
this is the encounter's reward: the music is put back when this is
over, with the same fade the encounter would have given it, and not
before.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QUrl, Signal

from oldskul.audio import player as media
from oldskul.audio import silent
from oldskul.audio.voice import Voice

from .cinematic import Playback

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Phase:
    """One part of the transmission, and when it is."""

    #: The phase's name.
    name: str

    #: When it starts, in seconds.
    start: float

    #: When it ends, in seconds.
    end: float

    def holds(self, position: float) -> bool:
        """Whether the transmission is in this phase at this position."""
        return self.start <= position < self.end


#: The shape of the approved soundtrack.
#:
#: These are the times in the file as it was made, and they are the
#: shape of the piece: one voice playing the five-note motif, then
#: more voices joining it, then the cacophony, then the silence, and
#: then the deep five-note answer.
#:
#: The table is a table of the **file**, not of the clock.  The
#: player's own length is read from the media player, and the times
#: are scaled to it, so that the shape is kept whatever the file
#: turns out to be.
PHASES: tuple[Phase, ...] = (
    Phase("recognition", 0.00, 1.14),
    Phase("accelerating", 1.14, 7.08),
    Phase("cacophony", 7.08, 10.00),
    Phase("silence", 10.00, 11.75),
    Phase("declaration", 11.75, 18.45),
)

#: The length the table above was written against.
TABLE_SECONDS = 18.45

#: The phases' names, as the code says them.
#:
#: They are named after the transmission's phases and not after
#: anything else: the encounter has a phase of its own with the same
#: name, and the two must not be confused.
PHASE_RECOGNITION = "recognition"
PHASE_ACCELERATING = "accelerating"
PHASE_CACOPHONY = "cacophony"
PHASE_SILENCE = "silence"
PHASE_DECLARATION = "declaration"

#: How long the eyes take to come up in each phase, and how far they
#: go.  The eyes are the point of the whole thing, and they are kept
#: in step with the shape of the sound rather than with a clock.
#:
#: Each entry is (the light at the start of the phase, the light at
#: the end of it).
EYE_LEVELS: dict[str, tuple[float, float]] = {
    PHASE_RECOGNITION: (0.22, 0.48),
    PHASE_ACCELERATING: (0.48, 0.86),
    PHASE_CACOPHONY: (0.86, 1.00),
    PHASE_SILENCE: (1.00, 0.06),
    PHASE_DECLARATION: (0.06, 0.94),
}

#: How dark the relic is in each phase, as the multiplier on the
#: relic's own light.
#:
#: The encounter has already darkened the relic; the transmission
#: takes it further, until the metal is black and the green is coming
#: out of something that is otherwise dark.  It comes back a little at
#: the end: the permanent look is not a dark room.
DARKENING: dict[str, tuple[float, float]] = {
    PHASE_RECOGNITION: (0.80, 0.80),
    PHASE_ACCELERATING: (0.80, 0.92),
    PHASE_CACOPHONY: (0.92, 1.00),
    PHASE_SILENCE: (1.00, 1.00),
    PHASE_DECLARATION: (1.00, 1.00),
}

#: How much of the rune pattern is lit in each phase, from 0 to 1.
#:
#: The silence is the one phase with nothing lit: the runes stop,
#: and the skull is still.
RUNE_LEVEL: dict[str, tuple[float, float]] = {
    PHASE_RECOGNITION: (0.25, 0.55),
    PHASE_ACCELERATING: (0.55, 1.00),
    PHASE_CACOPHONY: (1.00, 1.00),
    PHASE_SILENCE: (1.00, 0.0),
    PHASE_DECLARATION: (0.0, 0.85),
}

#: How far the head comes down in each phase, in degrees.
#:
#: The declaration has the one deliberate movement in it: the skull
#: comes forward for the first deep note and settles back.
PITCH: dict[str, tuple[float, float]] = {
    PHASE_RECOGNITION: (0.0, 0.0),
    PHASE_ACCELERATING: (0.0, 1.2),
    PHASE_CACOPHONY: (1.2, 2.0),
    PHASE_SILENCE: (2.0, 1.4),
    PHASE_DECLARATION: (1.4, 0.0),
}

#: How far the relic has become the alien, from 0 to 1, in each
#: phase.
#:
#: The encounter wears the alien look only part of the way, so that
#: there is somewhere for the transmission to go: this is the rest of
#: the way.  The bronze's grade is what moves - the metal goes blacker
#: and the green comes out of it - and by the end of the declaration
#: it is all the way there.
COMMITMENT: dict[str, tuple[float, float]] = {
    PHASE_RECOGNITION: (0.45, 0.52),
    PHASE_ACCELERATING: (0.52, 0.80),
    PHASE_CACOPHONY: (0.80, 0.96),
    PHASE_SILENCE: (0.96, 0.96),
    PHASE_DECLARATION: (0.96, 1.00),
}

#: The five notes of the motif, as the jaw's runes are numbered.  The
#: lights travel between them while the transmission sounds.
MOTIF = (3, 4, 5, 2, 1)

#: The two runes on the forehead, which light with the jaw's.
FOREHEAD = ("raidho", "dagaz")

#: How long one note of the motif is lit for, in seconds.
NOTE_SECONDS = 0.23


class FinalTransmission(QObject):
    """The revelation: the soundtrack, and the sight that goes with it.

    The soundtrack is played by a media player of its own, so that its
    position can be read: the sight is built from that position.
    """

    #: Emitted when the soundtrack has finished, and the sight is over.
    finished = Signal()

    #: Emitted when the transmission has been stopped before its end.
    stopped = Signal()

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._player = None
        self._output = None
        self._voice: Optional[Voice] = None
        self._busy = False
        self._stopped = False
        self._position = 0.0
        self._duration = 0.0
        self._scale = 1.0
        self._volume = 1.0
        self._phase = PHASE_RECOGNITION

    # ---- Playing ----------------------------------------------------------

    def start(self, soundtrack: Path, volume: float = 1.0) -> bool:
        """Begin the transmission.

        False when the soundtrack is not there, in which case nothing
        happens at all: the conversation is still won and the relic
        still changes, and only the cinema is missing.
        """
        soundtrack = Path(soundtrack)
        if not soundtrack.is_file():
            logger.warning(
                "The final transmission %s is not there; it is skipped",
                soundtrack,
            )
            return False
        if self._busy:
            self.cancel()

        self._stopped = False
        self._position = 0.0
        self._volume = max(0.0, min(1.0, float(volume)))

        player = self._ensure_player()
        player.setSource(QUrl.fromLocalFile(str(soundtrack.resolve())))
        player.setPosition(0)
        if self._output is not None:
            self._output.setVolume(silent.volume(self._volume))

        # The file is read as well as played: the analyser's samples
        # come from the file, at the position the player is at.
        self._voice = Voice(soundtrack, self)
        self._voice.prepare()

        self._busy = True
        self._phase = PHASE_RECOGNITION
        player.play()
        logger.info("The final transmission begins")
        return True

    def _ensure_player(self):
        """The soundtrack's player, made when it is first wanted."""
        if self._player is not None:
            return self._player
        self._player = media.QMediaPlayer(self)
        self._output = media.QAudioOutput(self)
        self._player.setAudioOutput(self._output)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        return self._player

    def _on_media_status(self, status) -> None:
        """The player has said something about the media."""
        if status == media.QMediaPlayer.MediaStatus.EndOfMedia:
            self._finish()

    def cancel(self) -> None:
        """Stop the transmission.

        The sound stops at once and the sight stops with it.  What has
        already been earned is not taken back: the caller decides that.
        """
        if not self._busy:
            return
        logger.info("The final transmission is stopped")
        self._busy = False
        self._stopped = True
        if self._player is not None:
            self._player.stop()
        if self._voice is not None:
            self._voice.stop()
        self.stopped.emit()

    def _finish(self) -> None:
        """The soundtrack has ended."""
        if not self._busy:
            return
        self._busy = False
        if self._voice is not None:
            self._voice.stop()
        self.finished.emit()

    # ---- The clock --------------------------------------------------------

    def update(self, seconds: float) -> None:
        """Move the transmission on.

        The position comes from the player, and everything else is
        worked out from it.
        """
        if not self._busy:
            return
        if self._player is not None:
            self._position = self._player.position() / 1000.0
            duration = self._player.duration() / 1000.0
            if duration > 0.0:
                if duration != self._duration:
                    self._duration = duration
                    self._scale = duration / TABLE_SECONDS
                if self._position >= duration - 0.05:
                    # The soundtrack is over: the sight is over with
                    # it, and the music comes back.
                    self._finish()
                    return
        self._phase = self._phase_at(self._position)

    def _phase_at(self, position: float) -> str:
        """Which phase the transmission is in at this position."""
        for phase in PHASES:
            if phase.holds(position * self._scale):
                return phase.name
        return PHASES[-1].name

    # ---- What it is -------------------------------------------------------

    def is_busy(self) -> bool:
        """Whether the transmission is under way."""
        return self._busy

    def was_stopped(self) -> bool:
        """Whether the transmission was stopped before its end."""
        return self._stopped

    def position(self) -> float:
        """How far into the soundtrack the transmission is, in seconds."""
        return self._position

    def duration(self) -> float:
        """How long the soundtrack is, in seconds."""
        if self._duration > 0.0:
            return self._duration
        return TABLE_SECONDS

    def file_length(self) -> float:
        """The length of the file itself, in seconds.

        This is the file's own length, read from the file, and it is
        known before the soundtrack has been played: a recording has to
        be told how long the sound is going to be.
        """
        if self._voice is None:
            return 0.0
        return self._voice.length()

    def phase(self) -> str:
        """Which part of the transmission is under way."""
        return self._phase

    def progress(self) -> float:
        """How far through the current phase the transmission is."""
        phase = _phase_named(self._phase)
        if phase is None:
            return 0.0
        length = (phase.end - phase.start) or 1.0
        at = (self._position * self._scale) - phase.start
        return max(0.0, min(1.0, at / length))

    def _level(self, table: dict, default: float = 0.0) -> float:
        """A level that changes across the phase, from its table."""
        pair = table.get(self._phase)
        if pair is None:
            return default
        low, high = pair
        return low + (high - low) * self.progress()

    # ---- The sight --------------------------------------------------------

    def eye_level(self) -> float:
        """How brightly the eyes are lit, from 0 to 1."""
        return self._level(EYE_LEVELS)

    def darkening(self) -> float:
        """How dark the relic is, as a multiplier on its own light."""
        return self._level(DARKENING, 0.30)

    def rune_level(self) -> float:
        """How much of the rune pattern is lit, from 0 to 1."""
        return self._level(RUNE_LEVEL)

    def pitch(self) -> float:
        """How far the head comes down, in degrees."""
        return self._level(PITCH)

    def lit_runes(self) -> list[tuple[str, float]]:
        """The runes that are lit, and how brightly.

        The lights travel along the five notes of the motif, which is
        what the soundtrack is playing.  They travel in the jaw and on
        the forehead together, so that the pattern moves across the
        skull rather than in one place.
        """
        level = self.rune_level()
        if level <= 0.01:
            return []
        at = self._position * self._scale
        # The motif's five notes, one after another, over and over.
        step = int(at / NOTE_SECONDS) % len(MOTIF)
        if self._phase == PHASE_SILENCE:
            # In the silence the lights do not travel.  They are where
            # they were when the silence began, and they go out:
            # nothing is moving while nothing is sounding.
            silence = _phase_named(PHASE_SILENCE)
            begin = silence.start if silence is not None else 0.0
            still = int((begin * self._scale) / NOTE_SECONDS) % len(MOTIF)
            return [(f"jaw{MOTIF[still]}", level)]
        # The note that is sounding, and the one that is coming.
        current = MOTIF[step]
        following = MOTIF[(step + 1) % len(MOTIF)]
        share = (at / NOTE_SECONDS) % 1.0
        out = [(f"jaw{current}", level)]
        # The next note comes up as this one goes down.
        out.append((f"jaw{following}", level * (1.0 - share) * 0.6))
        # The forehead lights with them, on the same rhythm.
        for index, rune_id in enumerate(FOREHEAD):
            out.append((rune_id, level * (0.55 + 0.45 * share)
                        if index == step % len(FOREHEAD) else level * 0.45))
        return out

    def commitment(self) -> float:
        """How far the relic has become the alien, from 0 to 1.

        The encounter wears the alien look part of the way; this is
        the rest of the way, and it is what the transmission is for.
        """
        return self._level(COMMITMENT, 0.45)

    # ---- The analyser -----------------------------------------------------

    def feed(self, analyzer) -> None:
        """Hand the analyser the soundtrack's samples at its position.

        The analyser is the music's own, and it does the same work it
        always does: this is only where the samples come from.
        """
        if analyzer is None or self._voice is None:
            return
        self._voice.feed(analyzer, self._position)


class TransmissionPlayback(Playback):
    """The Final Transmission, played as a cinematic's soundtrack.

    The transmission reads its own position to build its sight, so it
    is played by a player of its own and cannot be played by the
    cinematic's.  It is handed to the cinematic as a ``Playback``, so
    that the music around it is faded out and brought back in exactly
    the way it is around the other two awakenings - one envelope, and
    not two.
    """

    def __init__(
        self, transmission: FinalTransmission, soundtrack: Path, volume: float
    ) -> None:
        self._transmission = transmission
        self._soundtrack = Path(soundtrack)
        self._volume = float(volume)
        self._started = False

    def start(self) -> bool:
        """Begin the transmission."""
        self._started = self._transmission.start(
            self._soundtrack, volume=self._volume
        )
        return self._started

    def stop(self) -> None:
        """Stop the transmission."""
        self._transmission.cancel()

    def is_finished(self) -> bool:
        """Whether the transmission has reached its end."""
        if not self._started:
            return False
        return not self._transmission.is_busy()

    def duration(self) -> float:
        """How long the soundtrack is, in seconds."""
        length = self._transmission.file_length()
        if length > 0.0:
            return length
        return self._transmission.duration()

    def position(self) -> float:
        """How far into the soundtrack the transmission is, in seconds."""
        return self._transmission.position()


def _phase_named(name: str) -> Optional[Phase]:
    """The phase with this name."""
    for phase in PHASES:
        if phase.name == name:
            return phase
    return None
