"""The awakening cinematic: the music stops, the horn sounds, the relic changes.

A ritual that is finished for the first time does not simply end.  The
music is faded out and paused, the skull is held still and dark for a
moment, and then the awakening runs: the approved soundtrack, and the
skull changing into the mode the ritual has unlocked.  When it is over
the music comes back, faded in over the same shape it faded out with.

The sequence is in five phases:

    idle -> fading_out -> holding -> playing -> settling -> fading_in -> idle

**Nothing here is permanent.**  The music is paused with
``QMediaPlayer``'s own pause, so its position is kept and its playlist
and shuffle state are untouched.  The fade is a *gain* on the audio
output, so the level the player chose is never changed and never has
to be put back.

**The player can interrupt any of it.**  A stop, a pause, a track
change or a quit cancels the cinematic, and a cancelled cinematic never
resumes the music: a cancellation is the player saying no.
"""

from __future__ import annotations

import logging
from enum import Enum
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QUrl, Signal

from oldskul.audio import player as media

logger = logging.getLogger(__name__)

#: How long the music takes to fade out, in seconds.
FADE_OUT = 0.4

#: How long the skull is held still and dark before the awakening
#: begins.  The pause and this hold are what make the moment before
#: the awakening feel deliberate rather than a gap.
HOLD = 0.25

#: How long the music takes to fade back in, in seconds.
FADE_IN = 0.4

#: How long the skull takes to settle into its new mode after the
#: soundtrack has finished, in seconds.
SETTLE = 0.6


#: The transformation's keyframes: when, and how far into the new mode
#: the relic has got by then.
#:
#: These are read off the approved soundtracks, and they are not a
#: straight line: the relic does not change at a constant rate, it
#: changes in the shape the music changes in.
TIMELINES = {
    "coldskul": (
        (0.00, 0.00),   # the wind starts, and the light with it
        (0.60, 0.05),
        (1.18, 0.16),   # the horn enters; the runes begin
        (2.00, 0.36),
        (3.50, 0.70),   # the blizzard at its strongest
        (5.50, 0.95),
        (7.65, 1.00),   # settled
    ),
    "burnskul": (
        (0.00, 0.00),
        (0.30, 0.10),   # the ignition
        (0.90, 0.22),   # the bronze darkens
        (1.80, 0.40),   # the eyes and the engravings take
        (3.50, 0.62),
        (7.00, 0.82),   # the infernal light is fully developed
        (10.50, 0.96),  # the fire is going out
        (12.70, 1.00),  # settled
    ),
}

#: How brightly the relic is lit through the awakening.
#:
#: It is not flat at its maximum: the light comes up, holds, and then
#: goes down as the fire or the blizzard goes out, so that the last
#: seconds are the relic settling rather than the relic blazing.
LIGHT_TIMELINES = {
    "coldskul": (
        (0.00, 0.00),
        (0.60, 0.15),
        (1.50, 0.55),
        (3.00, 1.00),
        (5.50, 0.95),
        (7.65, 0.85),
    ),
    "burnskul": (
        (0.00, 0.00),
        (0.30, 0.30),
        (1.20, 0.70),
        (3.50, 1.00),
        (7.00, 0.95),
        (10.50, 0.70),
        (12.70, 0.60),
    ),
}

#: When the runes light up, and how brightly.
#:
#: The runes are lit by the horn's entrance, and they are still
#: burning when the music has gone.
RUNE_TIMELINES = {
    "coldskul": (
        (0.00, 0.00),
        (1.18, 0.00),   # the horn enters
        (2.60, 1.00),
        (5.50, 0.90),
        (7.65, 0.55),
    ),
    "burnskul": (
        (0.00, 0.00),
        (0.60, 0.00),
        (2.50, 1.00),
        (7.00, 0.85),
        (10.50, 0.50),
        (12.70, 0.35),
    ),
}


def _at(timeline, moment: float) -> float:
    """How far along a keyframed curve a moment is, from 0 to 1.

    The curve is eased between its keyframes, so that the relic moves
    rather than slides.
    """
    if not timeline:
        return 0.0
    if moment <= timeline[0][0]:
        return timeline[0][1]
    for index in range(1, len(timeline)):
        when, amount = timeline[index]
        if moment > when:
            continue
        before, previous = timeline[index - 1]
        if when <= before:
            return amount
        share = (moment - before) / (when - before)
        share = share * share * (3.0 - 2.0 * share)
        return previous + (amount - previous) * share
    return timeline[-1][1]


#: The approved soundtracks, and where they are in the package.
SOUNDTRACKS = {
    "coldskul": "awakening/coldskul-awakening-v4.wav",
    "burnskul": "awakening/burnskul-awakening.wav",
}

#: How long each soundtrack is meant to be, in seconds.
#:
#: These are the lengths of the approved mixes, and they are here for
#: the case where the player has not reported the length of the file
#: yet - which is the case when a recording begins in the middle of an
#: awakening, and the file's own length is not yet known.
SOUNDTRACK_SECONDS = {
    "coldskul": 7.65,
    "burnskul": 12.70,
}


def soundtrack_path(mode: str) -> Optional[Path]:
    """The soundtrack for a mode, if it is in the package."""
    from .assets import asset_dir

    resource = SOUNDTRACKS.get(str(mode or ""))
    if resource is None:
        return None
    path = asset_dir() / "sounds" / resource
    return path if path.is_file() else None


class Playback:
    """A soundtrack the cinematic plays, but does not own.

    The cinematic normally plays the soundtrack itself, with a player
    of its own.  A soundtrack that is played by something else - the
    Final Transmission, which reads its own position to build its
    sight - is handed to the cinematic as a ``Playback`` instead, so
    that the same fade, the same pause, the same hold and the same
    settling happen around it.

    There is one envelope and not two: the music is faded out and
    paused, there is a short dark hold, the soundtrack sounds, the
    relic settles into it, and the music comes back.
    """

    def start(self) -> bool:
        """Begin playing.

        False when it could not be started, in which case the
        cinematic is called off.
        """
        raise NotImplementedError

    def stop(self) -> None:
        """Stop it."""
        raise NotImplementedError

    def is_finished(self) -> bool:
        """Whether it has reached its end."""
        raise NotImplementedError

    def duration(self) -> float:
        """How long it is, in seconds."""
        raise NotImplementedError

    def position(self) -> float:
        """How far through it is, in seconds."""
        raise NotImplementedError


class Phase(Enum):
    """Where the cinematic has got to."""

    IDLE = "idle"
    FADING_OUT = "fading_out"
    HOLDING = "holding"
    PLAYING = "playing"
    SETTLING = "settling"
    FADING_IN = "fading_in"

    @property
    def is_busy(self) -> bool:
        """Whether the cinematic is doing anything."""
        return self is not Phase.IDLE


def ease(value: float) -> float:
    """A smooth 0..1 curve.

    The fade is smoothstep rather than a straight line, because a
    straight line sounds like a volume slider being dragged and a
    smoothstep sounds like a room going quiet.
    """
    value = max(0.0, min(1.0, float(value)))
    return value * value * (3.0 - 2.0 * value)


class AwakeningCinematic(QObject):
    """The sequence that runs when a ritual is finished for the first time.

    It owns the soundtrack's own player, so that the music can stay
    paused and keep its place while the awakening sounds.
    """

    #: Emitted with the mode's key when the awakening has run and the
    #: skull has settled into it.
    completed = Signal(str)

    #: Emitted when the cinematic is cancelled - by the player, or by
    #: something going wrong.  The music is never resumed after this.
    cancelled = Signal()

    #: Emitted whenever the phase changes, with the new phase's name.
    phase_changed = Signal(str)

    #: Emitted when the cinematic begins fading the music out, with
    #: the length of the fade in seconds.
    #:
    #: The fade is *announced* rather than watched for: a recorder
    #: that polls the music's position cannot see a fade that is
    #: happening, only a fade that has happened.
    music_fading_out = Signal(float)

    #: Emitted when the cinematic has faded the music out and stopped
    #: it.  The music is still where it was.
    music_paused = Signal()

    #: Emitted when the fade is abandoned - the cinematic was
    #: cancelled while the music was fading, so the gain goes back and
    #: the music carries on at full level.
    music_fade_abandoned = Signal()

    #: Emitted when the cinematic has put the music back, with the
    #: position in the track it was put back at and the length of the
    #: fade in.
    music_resumed = Signal(float, float)

    #: Emitted when the soundtrack begins to sound, with the mode, the
    #: volume it is sounding at, and how long it is.
    soundtrack_started = Signal(str, float, float)

    #: Emitted when the soundtrack stops before it has finished.
    soundtrack_stopped = Signal()

    def __init__(self, engine, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._engine = engine
        self._phase = Phase.IDLE
        self._mode = ""
        self._clock = 0.0
        self._was_playing = False
        self._resume_position = 0.0
        self._cancelled = False
        # How loud the soundtrack sounds.  It is a sound effect, and
        # it is given the same level as the rest of them.
        self._volume = 1.0
        # Whether the soundtrack has begun to sound, so that a
        # cancellation knows whether there is anything to cut short.
        self._soundtrack_playing = False
        # The clocks of the three phases that have one.
        self._fade_elapsed = 0.0
        self._hold_elapsed = 0.0
        self._settle_elapsed = 0.0

        # The soundtrack's own player.  It is separate from the music's
        # so that the music can stay paused with its position kept.
        #
        # It is made when a cinematic actually starts rather than when
        # the window is built: most of the time there is no cinematic,
        # and there is no reason to open a media player for one.
        self._player = None
        self._output = None
        # A soundtrack that is played by something else.  When there
        # is one, the cinematic does not play a file: it plays the
        # playback, and reads its position from it.
        self._playback: Optional[Playback] = None

    # ---- State ------------------------------------------------------------

    def phase(self) -> Phase:
        """Where the cinematic has got to."""
        return self._phase

    def is_busy(self) -> bool:
        """Whether a cinematic is running."""
        return self._phase.is_busy

    def mode(self) -> str:
        """The mode the running cinematic is going to."""
        return self._mode

    def elapsed(self) -> float:
        """How far through the soundtrack the cinematic is.

        This is the soundtrack's own position, so that what is seen is
        locked to what is heard.  Before the soundtrack has started
        there is no position to read, and the clock is used instead.
        """
        if self._phase in (Phase.PLAYING, Phase.SETTLING):
            if self._playback is not None:
                return self._playback.position()
            if self._player is not None:
                position = self._player.position() / 1000.0
                if position > 0.0:
                    return position
        return self._clock

    def progress(self) -> float:
        """How far through the soundtrack the cinematic is, 0 to 1."""
        duration = self.duration()
        if duration <= 0.0:
            return 0.0
        return max(0.0, min(1.0, self.elapsed() / duration))

    def duration(self) -> float:
        """How long the soundtrack is, in seconds."""
        if self._playback is not None:
            return self._playback.duration()
        if self._player is None:
            return 0.0
        return self._player.duration() / 1000.0

    def _set_phase(self, phase: Phase) -> None:
        if phase is self._phase:
            return
        self._phase = phase
        logger.info("The cinematic is now %s", phase.value)
        self.phase_changed.emit(phase.value)

    def light(self) -> float:
        """How brightly the relic is lit by the awakening, 0 to 1.

        The music is paused for the whole of the cinematic, so the
        relic would otherwise go back to sleep in the middle of the
        thing that is waking it up.
        """
        if self._phase in (Phase.IDLE, Phase.FADING_OUT, Phase.HOLDING):
            return 0.0
        return _at(LIGHT_TIMELINES.get(self._mode, ()), self.elapsed())

    def blend(self) -> float:
        """How far into the new mode the relic has got, from 0 to 1.

        This is read off the soundtrack's own position, so that what is
        seen is locked to what is heard.
        """
        if self._phase in (Phase.IDLE, Phase.FADING_OUT, Phase.HOLDING):
            return 0.0
        return _at(TIMELINES.get(self._mode, ()), self.elapsed())

    def rune_light(self) -> float:
        """How brightly the runes are lit by the awakening, 0 to 1."""
        if self._phase in (Phase.IDLE, Phase.FADING_OUT, Phase.HOLDING):
            return 0.0
        return _at(RUNE_TIMELINES.get(self._mode, ()), self.elapsed())

    def is_transforming(self) -> bool:
        """Whether the transformation is under way."""
        return self._phase in (Phase.PLAYING, Phase.SETTLING)

    def _ensure_player(self):
        """The soundtrack's player, made when it is first wanted."""
        if self._player is not None:
            return self._player
        self._player = media.QMediaPlayer(self)
        self._output = media.QAudioOutput(self)
        self._player.setAudioOutput(self._output)
        self._output.setVolume(self._volume)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        return self._player

    def set_soundtrack_volume(self, volume: float) -> None:
        """How loud the soundtrack is to sound.

        The soundtrack is a sound effect, and it is given the same
        level as the rest of them - so that a player who has turned
        the effects down gets an awakening that is turned down too,
        and a recording of it says so.
        """
        self._volume = max(0.0, min(1.0, float(volume)))
        if self._output is not None:
            self._output.setVolume(self._volume)

    # ---- Running ----------------------------------------------------------

    def start(self, mode: str, soundtrack: Path) -> bool:
        """Begin the awakening.

        ``mode`` is the key of the mode the ritual unlocks.  False when
        the soundtrack is not there, in which case nothing happens at
        all - the ritual is still complete and the mode is still
        unlocked; only the cinema is missing.
        """
        soundtrack = Path(soundtrack)
        if not soundtrack.is_file():
            logger.warning(
                "The soundtrack %s is not there; the awakening is skipped",
                soundtrack,
            )
            return False
        if self._phase.is_busy:
            self.cancel()

        self._begin(mode)

        player = self._ensure_player()
        player.setSource(QUrl.fromLocalFile(str(soundtrack.resolve())))
        player.setPosition(0)

        self._set_phase(Phase.FADING_OUT)
        # The fade is announced as it begins, so that a recorder can
        # put it in the recording where it happened.
        self.music_fading_out.emit(FADE_OUT)
        return True

    def start_with(self, mode: str, playback: Playback) -> bool:
        """Begin an awakening whose soundtrack is played by something else.

        The envelope is the one the cinematic always uses: the music is
        faded out and paused, there is a short dark hold, the
        soundtrack sounds, the relic settles, and the music comes back
        with the same fade it went out with.

        This is how the Final Transmission is replayed: the
        transmission builds its own sight from its own position, so it
        cannot be played by the cinematic's own player, but the music
        around it is the same music, faded the same way.
        """
        if playback is None:
            return False
        if self._phase.is_busy:
            self.cancel()

        self._begin(mode)
        self._playback = playback

        self._set_phase(Phase.FADING_OUT)
        self.music_fading_out.emit(FADE_OUT)
        return True

    def _begin(self, mode: str) -> None:
        """Get ready to run an awakening.

        What the music was doing is remembered here, so that it can be
        put back: a cinematic that is called off does not put it back,
        but one that runs to the end does.
        """
        self._mode = mode
        self._clock = 0.0
        self._cancelled = False
        self._fade_elapsed = 0.0
        self._hold_elapsed = 0.0
        self._settle_elapsed = 0.0
        # What the music was doing, so that it can be put back.
        self._was_playing = self._engine.playback_state() == "playing"
        self._resume_position = self._engine.position()
        self._soundtrack_playing = False
        self._playback = None

    def update(self, seconds: float) -> None:
        """Move the cinematic on.

        ``seconds`` is how long has passed.  The window's own tick
        calls this, so the cinematic runs on the same clock as
        everything else in the skull.
        """
        if seconds <= 0.0 or not self._phase.is_busy:
            return
        self._clock += seconds

        if self._phase is Phase.FADING_OUT:
            # The music goes quiet over the fade, and is paused when
            # the fade is over.
            remaining = max(0.0, FADE_OUT - self._fade_elapsed)
            self._engine.set_gain(ease(remaining / FADE_OUT))
            self._fade_elapsed += seconds
            if self._fade_elapsed >= FADE_OUT:
                self._engine.set_gain(0.0)
                self._pause_music()
                self._fade_elapsed = 0.0
                self._set_phase(Phase.HOLDING)

        elif self._phase is Phase.HOLDING:
            self._hold_elapsed += seconds
            # The hold is over, but the horn only sounds once the
            # soundtrack is there to sound.  Starting it before then
            # would put the horn under the fade-out, and the relic
            # would begin to change before anything was heard.
            if self._hold_elapsed >= HOLD and self._media_is_ready():
                self._begin_playback()

        elif self._phase is Phase.PLAYING:
            if self._soundtrack_finished():
                self._set_phase(Phase.SETTLING)
                self._settle_elapsed = 0.0

        elif self._phase is Phase.SETTLING:
            self._settle_elapsed += seconds
            if self._settle_elapsed >= SETTLE:
                self._settle_elapsed = 0.0
                self._finish()

        elif self._phase is Phase.FADING_IN:
            self._fade_elapsed += seconds
            fraction = min(1.0, self._fade_elapsed / FADE_IN)
            self._engine.set_gain(ease(fraction))
            if fraction >= 1.0:
                self._engine.set_gain(1.0)
                self._fade_elapsed = 0.0
                self._set_phase(Phase.IDLE)

    # ---- Finishing --------------------------------------------------------

    def _finish(self) -> None:
        """The awakening is over: put the music back and settle."""
        if self._player is not None:
            self._player.stop()
        self._resume_music()
        self._set_phase(Phase.FADING_IN)
        self._fade_elapsed = 0.0
        self.completed.emit(self._mode)

    def release_the_music(self) -> bool:
        """Give the music back to the player.

        The player has asked for the music while the awakening was
        holding it.  The awakening goes on: the transformation is a
        reward that has already been earned, and it is not thrown away
        because the player wanted their music back.  The music is the
        player's again, at the level it was at.

        True when the music was given back.
        """
        if not self._phase.is_busy:
            return False
        if self._phase is Phase.FADING_OUT:
            # The fade was only half done and the music never stopped.
            # The fade is abandoned, so that the awakening does not
            # take the music away again, and the awakening carries on
            # to its soundtrack.
            self.music_fade_abandoned.emit()
            self._engine.set_gain(1.0)
            self._fade_elapsed = 0.0
            self._set_phase(Phase.HOLDING)
            return True
        if self._phase in (Phase.HOLDING, Phase.PLAYING, Phase.SETTLING):
            # The music was stopped for the awakening.  The player has
            # started it again, so the gain goes back and the music
            # can be heard; the awakening carries on over it.
            self._engine.set_gain(1.0)
            self.music_resumed.emit(float(self._engine.position()), 0.0)
            return True
        return False

    def cancel(self) -> None:
        """Stop the cinematic.

        The music is **not** resumed: a cancellation is either the
        player saying no or something going wrong, and in both cases
        the music stays where the player left it.
        """
        if not self._phase.is_busy:
            return
        logger.info("The cinematic is cancelled")
        self._cancelled = True
        if self._player is not None:
            self._player.stop()
        if self._playback is not None:
            # Somebody else is playing the soundtrack: they are told
            # to stop before anything else, so that the sound stops
            # with the cancellation.
            playback = self._playback
            self._playback = None
            playback.stop()
        if self._soundtrack_playing:
            # The horn was cut short, and a recording has to be told
            # so: it is only in the recording for as long as it was
            # heard.
            self._soundtrack_playing = False
            self.soundtrack_stopped.emit()
        if self._phase is Phase.FADING_OUT:
            # The music was fading but had not stopped.  The gain goes
            # back, so the fade is not there any more - and a recorder
            # that has put one in has to be told to take it out.
            self.music_fade_abandoned.emit()
        # The gain goes back whatever the music is doing.
        self._engine.set_gain(1.0)
        self._set_phase(Phase.IDLE)
        self.cancelled.emit()

    # ---- The music --------------------------------------------------------

    def _pause_music(self) -> None:
        """Pause the music, keeping its place.

        This is the engine's own doing and not the player's, so it is
        not announced as a command - the cinematic must not cancel
        itself.
        """
        with self._engine.internal():
            self._engine.pause()
        if self._was_playing:
            # The music has really stopped, and a recorder has to be
            # told so: a recording that goes on with the music still
            # playing under the horn is not what was heard.
            self.music_paused.emit()

    def _resume_music(self) -> None:
        """Put the music back, if it was playing before.

        If the player stopped it, paused it or changed track while the
        cinematic was running, the music is left alone: the cinematic
        was cancelled by then, and this is only reached when it was
        not.
        """
        if not self._was_playing:
            return
        if self._engine.playback_state() == "playing":
            return
        with self._engine.internal():
            self._engine.seek(self._resume_position)
            self._engine.play()
        self.music_resumed.emit(float(self._resume_position), FADE_IN)

    def _soundtrack_finished(self) -> bool:
        """Whether the soundtrack has reached its end."""
        if self._playback is not None:
            return self._playback.is_finished()
        if self._player is None:
            return False
        status = self._player.mediaStatus()
        if status == media.QMediaPlayer.MediaStatus.EndOfMedia:
            return True
        duration = self.duration()
        if duration <= 0.0:
            return False
        return self._player.position() / 1000.0 >= duration - 0.05

    def _on_media_status(self, status) -> None:
        """A soundtrack that could not be played is a cancelled cinematic."""
        if status == media.QMediaPlayer.MediaStatus.InvalidMedia:
            logger.warning("The soundtrack could not be played")
            self.cancel()
            return
        if status in (
            media.QMediaPlayer.MediaStatus.LoadedMedia,
            media.QMediaPlayer.MediaStatus.BufferedMedia,
        ):
            # The soundtrack has arrived.  If the hold is already over,
            # the horn sounds now.
            if self._phase is Phase.HOLDING and self._hold_elapsed >= HOLD:
                self._begin_playback()

    def _media_is_ready(self) -> bool:
        """Whether the soundtrack is loaded and can be played."""
        if self._playback is not None:
            # Somebody else is playing it, and they are ready when
            # they are asked to begin.
            return True
        if self._player is None:
            return False
        status = self._player.mediaStatus()
        return status in (
            media.QMediaPlayer.MediaStatus.LoadedMedia,
            media.QMediaPlayer.MediaStatus.BufferedMedia,
        )

    def _begin_playback(self) -> None:
        """The horn sounds, and the transformation starts with it.

        The clock is put back to zero here, because it has been running
        through the fade-out and the hold: from this moment the
        soundtrack's own position is what the transformation follows,
        so what is seen is locked to what is heard.
        """
        self._clock = 0.0
        self._hold_elapsed = 0.0
        if self._playback is not None:
            if not self._playback.start():
                logger.warning("The soundtrack could not be played")
                self.cancel()
                return
        elif self._player is not None:
            self._player.setPosition(0)
            self._player.play()
        self._soundtrack_playing = True
        self._set_phase(Phase.PLAYING)
        # The horn is announced as it begins to sound - not when it was
        # loaded.  A soundtrack that was loaded and never played is not
        # in the recording at all.
        self.soundtrack_started.emit(
            self._mode, self._volume, self._soundtrack_seconds()
        )

    def _soundtrack_seconds(self) -> float:
        """How long the soundtrack is, in seconds.

        The player's own length is used when it is known.  When it is
        not - the file has not finished loading, which is what a
        recording begun in the middle of an awakening sees - the length
        of the approved mix is used instead.
        """
        length = self.duration()
        if length > 0.0:
            return length
        return float(SOUNDTRACK_SECONDS.get(self._mode, 0.0))
