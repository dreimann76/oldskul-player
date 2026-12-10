"""The sounds the runes make.

**All of them are recordings.**  A rune that is selected sounds a short
bronze bell, and the skull's demonstration of a pattern sounds a shofar
at the same pitch.  The two instruments were auditioned separately - see
``experiments/bronze-bell/`` and ``experiments/shofar/`` - and both use
the same seven notes, so the rune that is touched and the rune that is
demonstrated are the same note in two voices.

A ritual announces itself with a chime: one when the ritual begins and
one when a stage is finished.  Those two are curated recordings - see
``experiments/horns/`` - and they are the same chime for each ritual,
one of them shorter than the other.

The recordings live in the package, under
``assets/skull_relic/sounds/``.  Nothing is **generated** at the moment:
the cascade that used to end a stage has been retired, and the means of
making a sound is kept for anything that has no recording to use.

Everything is played through Qt's own sound effects, which have their
own audio output - so that nothing the puzzles do can be heard in the
music, and the music cannot be heard in the puzzles.

**One effect per sound, kept.**  A click plays the effect it already
has: the sound is not made again, the device is not opened again, and
nothing is allocated.  Clicking the same rune a hundred times in a
second is one effect being restarted, over and over.
"""

from __future__ import annotations

import hashlib
import logging
import math
import struct
import tempfile
import wave
from array import array
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QSoundEffect

from oldskul.audio import silent

logger = logging.getLogger(__name__)

#: The rate the samples are made at.
SAMPLE_RATE = 44100

#: Where the samples are written.  It is a scratch folder: the sounds
#: are made again if it is emptied, and nothing there is precious.
CACHE_DIR = Path(tempfile.gettempdir()) / "oldskul-rune-sounds"

#: The folder inside the package holding the recorded samples.
SOUND_SUBDIR = "sounds"


@dataclass(frozen=True)
class Sample:
    """One sound, and how it is made.

    ``partials`` are the overtones of a struck metal: a frequency
    ratio and how much of it there is.  They are not in step with each
    other, which is what makes a bell a bell and not an organ.
    """

    #: The sound's name.
    name: str

    #: The note it is built on, in hertz.
    frequency: float

    #: The overtones: a frequency ratio and its weight.
    partials: tuple[tuple[float, float], ...]

    #: How long it lasts, in seconds.
    seconds: float

    #: How quickly it fades, in seconds.  The smaller it is, the more
    #: percussive the sound.
    decay: float

    #: How loud it is, from 0 to 1.
    gain: float = 0.6

    #: Extra notes struck after the first: when they are struck, and
    #: how high they are.  This is what makes the end of a ritual a
    #: little cascade rather than one note.
    strikes: tuple[tuple[float, float], ...] = ()

    def notes(self) -> tuple[tuple[float, float], ...]:
        """Every note of the sound: when it is struck, and how high."""
        return ((0.0, self.frequency),) + tuple(self.strikes)


@dataclass(frozen=True)
class FileSample:
    """One sound that is a recording, kept in the package.

    ``resource`` is where the file is, under the sounds folder.
    """

    #: The sound's name.
    name: str

    #: The file, relative to the sounds folder.
    resource: str


def _bell(frequency: float, partials, seconds: float, decay: float, gain=0.6):
    return Sample("", frequency, partials, seconds, decay, gain)


#: A struck metal: a note with three overtones that are not in step.
_BELL_PARTIALS = ((1.0, 1.0), (2.76, 0.45), (5.40, 0.18))
#: A heavier metal: fewer overtones, lower and longer.
_HEAVY_PARTIALS = ((1.0, 1.0), (2.01, 0.40), (3.05, 0.14))

#: The seven notes of the jaw's word: the place in the word, the note
#: it is written as, and the pitch of that note.
#:
#: Both instruments were auditioned against this mapping, and both
#: were measured against it afterwards - the bell within thirteen cents
#: and the shofar within four.  The two sets of files are named after
#: it, so the note a file holds is the note its name says.
JAW_NOTES: tuple[tuple[int, str, float], ...] = (
    (1, "g4", 392.00),
    (2, "c4", 261.63),
    (3, "d5", 587.33),
    (4, "e5", 659.26),
    (5, "c5", 523.25),
    (6, "a4", 440.00),
    (7, "f4", 349.23),
)

#: The two runes of the forehead, and the jaw note each one shares.
#:
#: Raidho is the note of jaw five and Dagaz the note of jaw three.
#: Those are the notes the forehead has always had - the same two
#: pitches - and they are two of the seven the instrument already
#: knows, so the forehead needs no notes of its own.
FOREHEAD_SHARES = {"raidho": 5, "dagaz": 3}

#: The two characters of sound: ColdSkul's are cool and bright,
#: BurnSkul's are warm and heavy.
COLD = "cold"
BURN = "burn"


def _samples() -> dict[str, Sample]:
    """The sounds that are still made rather than played back.

    **There are none.**  The cascade of struck notes that used to end
    a stage has been retired in favour of a recorded chime, and every
    other sound the rituals make is a recording as well.

    The means of making a sound is kept, because a sound without a
    recording of it would need it - but nothing is generated now, and
    nothing is written into the scratch folder at run time.
    """
    return {}


#: The sounds that are made rather than played back, by name.
SAMPLES: dict[str, Sample] = _samples()


def _file_samples() -> dict[str, FileSample]:
    """The recordings, by name.

    There is one name for each note of each instrument, one for the
    sound of a wrong answer, four for the chimes that announce a
    ritual - one for each ritual, for the beginning of the ritual and
    for the end of a stage - and the two awakening soundtracks.

    The files are named after the note they hold, so that the name and
    the file agree.
    """
    out: dict[str, FileSample] = {}
    for position, slug, _frequency in JAW_NOTES:
        out[f"bell_jaw_{position}"] = FileSample(
            f"bell_jaw_{position}", f"bell/{position}-{slug}.wav"
        )
        out[f"shofar_jaw_{position}"] = FileSample(
            f"shofar_jaw_{position}", f"shofar/{position}-{slug}.wav"
        )
    out["wrong_damped"] = FileSample("wrong_damped", "wrong/damped-metal.wav")
    for style in (COLD, BURN):
        out[f"{style}_init"] = FileSample(
            f"{style}_init", f"chime/{style}-init-chime.wav"
        )
        out[f"{style}_stage"] = FileSample(
            f"{style}_stage", f"chime/{style}-stage-chime.wav"
        )
    for name, sample in AWAKENING_SAMPLES.items():
        out[sample.name] = sample
    for name, sample in ENCOUNTER_SAMPLES.items():
        out[sample.name] = sample
    return out


#: The awakening soundtracks, by the mode they belong to.
#:
#: They are the approved mixes, and they are here so that a recording
#: can be given them as an input: the recorder needs the file that was
#: played, and the file that was played is the one in the package.
AWAKENING_SAMPLES: dict[str, FileSample] = {
    "coldskul": FileSample(
        "coldskul_awakening", "awakening/coldskul-awakening-v4.wav"
    ),
    "burnskul": FileSample(
        "burnskul_awakening", "awakening/burnskul-awakening.wav"
    ),
}


#: The Third Encounter's own voices.
#:
#: They are not runes and they are not a rune's note: they are the
#: relic speaking.  They are here so that a recording can be given
#: them as an input, exactly as it is given the rune sounds.
ENCOUNTER_SAMPLES: dict[str, FileSample] = {
    "first_contact": FileSample(
        "first_contact", "encounter/first-contact.wav"
    ),
    "lost_contact": FileSample(
        "lost_contact", "encounter/lost-contact.wav"
    ),
    # The Final Transmission: the sound that plays when the
    # conversation is won.  It is here for the same reason the others
    # are - a recording needs the file that was played.
    "final_transmission": FileSample(
        "final_transmission", "encounter/final-transmission.wav"
    ),
}


#: The recordings, by name.
FILE_SAMPLES: dict[str, FileSample] = _file_samples()


def awakening_sample(mode: str) -> Optional[str]:
    """The name of the sound a mode's awakening soundtrack is.

    The soundtrack is a sound like any other, so that a recording can
    be given it as an input and put it in at the moment it was heard.
    """
    sample = AWAKENING_SAMPLES.get(str(mode or ""))
    return sample.name if sample is not None else None


#: Why a sound is played.
PURPOSE_NOTE = "note"
PURPOSE_CLUE = "clue"
PURPOSE_CORRECT = "correct"
PURPOSE_WRONG = "wrong"
PURPOSE_INIT = "init"
PURPOSE_COMPLETE = "complete"

#: The feedback that is not a rune: a right answer, a wrong one, the
#: beginning of a ritual and the end of a stage.
FEEDBACK = (PURPOSE_CORRECT, PURPOSE_WRONG, PURPOSE_INIT, PURPOSE_COMPLETE)

#: How loud the sounds are at each level.
LEVELS = {"off": 0.0, "low": 0.25, "medium": 0.5, "high": 0.85}


def volume_for_level(level: str) -> float:
    """How loud a level is.

    An unknown level is read as "medium", so that a settings file
    edited by hand does not leave the player with no sound at all.
    """
    return LEVELS.get(str(level or "").lower(), LEVELS["medium"])


def note_for(rune_id: str) -> Optional[int]:
    """The place in the word a rune holds, and so the note it plays.

    The seven runes of the jaw hold the seven places.  The two runes
    of the forehead hold the notes of jaw five and jaw three.
    """
    from .rune_regions import KIND_FOREHEAD, by_id

    rune = by_id(rune_id)
    if rune is None:
        return None
    if rune.kind == KIND_FOREHEAD:
        return FOREHEAD_SHARES.get(rune.name)
    return rune.logical or None


def sound_for(
    purpose: str,
    rune_id: str,
    puzzle_key: Optional[str] = None,
) -> Optional[str]:
    """The sound for a moment, and the rune it is about.

    **This is the one place that decides what a moment sounds like.**
    Everything else asks this function, so that changing what the
    runes sound like is a change here and nowhere else.

    * ``note`` - a rune was selected.  The short bronze bell.
    * ``clue`` - the skull is demonstrating.  The shofar, at the same
      pitch, so that the note the player is shown and the note the
      player gives are the same note in two voices.
    * ``correct`` - the answer was right.  Nothing: the bell note of
      the rune that was just given *is* the confirmation, and nothing
      is stacked on top of it.
    * ``wrong`` - the answer was wrong.  A short, damped knock.
    * ``init`` - a ritual is beginning.  Its chime.
    * ``complete`` - a stage of a ritual is done.  Its chime.

    ``None`` means there is no sound for this moment.
    """
    if purpose in (PURPOSE_INIT, PURPOSE_COMPLETE):
        style = BURN if str(puzzle_key or "").startswith("burn") else COLD
        moment = "init" if purpose == PURPOSE_INIT else "stage"
        return f"{style}_{moment}"
    if purpose == PURPOSE_WRONG:
        return "wrong_damped"
    if purpose == PURPOSE_CORRECT:
        # The note of the rune that was just entered was played when
        # the rune was selected.  That is the confirmation; a second
        # note on top of it would be one sound too many.
        return None
    position = note_for(rune_id)
    if position is None:
        return None
    instrument = "shofar" if purpose == PURPOSE_CLUE else "bell"
    return f"{instrument}_jaw_{position}"


def render(sample: Sample, rate: int = SAMPLE_RATE) -> bytes:
    """A sound, as 16-bit mono PCM."""
    total = max(1, int(rate * sample.seconds))
    data = bytearray()
    for index in range(total):
        t = index / float(rate)
        value = 0.0
        for offset, frequency in sample.notes():
            local = t - offset
            if local < 0.0:
                continue
            for ratio, weight in sample.partials:
                value += weight * math.sin(
                    2.0 * math.pi * frequency * ratio * local
                )
            # Each note fades on its own, from the moment it is struck.
            value *= math.exp(-local / sample.decay)
        value *= sample.gain
        # The envelope: a very short attack, so that the tap does not
        # click.
        value *= min(1.0, t / 0.003)
        value = max(-1.0, min(1.0, value))
        data += struct.pack("<h", int(value * 32767))
    return bytes(data)


def _fingerprint(sample: Sample) -> str:
    """A short mark of how the sample was made.

    It goes into the file name, so that a sound which is changed is
    made again rather than played from the old file.
    """
    text = "|".join(
        [
            sample.name,
            f"{sample.frequency:.3f}",
            ",".join(f"{r:.3f}:{w:.3f}" for r, w in sample.partials),
            f"{sample.seconds:.3f}",
            f"{sample.decay:.3f}",
            f"{sample.gain:.3f}",
            ",".join(f"{o:.3f}:{f:.3f}" for o, f in sample.strikes),
        ]
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def sample_path(sample: Sample, directory: Path = CACHE_DIR) -> Path:
    """Where the sample's file is."""
    return directory / f"{sample.name}-{_fingerprint(sample)}.wav"


def write_sample(sample: Sample, directory: Path = CACHE_DIR) -> Optional[Path]:
    """Write a sound out as a WAV file, and say where it is.

    A sound that is already there is not made again.
    """
    path = sample_path(sample, directory)
    if path.is_file():
        return path
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(SAMPLE_RATE)
            handle.writeframes(render(sample))
    except (OSError, wave.Error) as exc:
        logger.warning("The sound %r could not be made: %s", sample.name, exc)
        return None
    return path


def sound_path(resource: str) -> Optional[Path]:
    """Where a recorded sample is, inside the package.

    ``None`` when the file is not there - which should not happen,
    because the files are shipped with the app.
    """
    from .assets import asset_dir

    path = asset_dir() / SOUND_SUBDIR / resource
    return path if path.is_file() else None


def sample_file(name: str, directory: Path = CACHE_DIR) -> Optional[Path]:
    """Where the file for a sound is, made if it is not there yet.

    A recording needs the sound's own file so that FFmpeg can be
    given it as an input.  The file is the one that was played, so
    what goes into the recording is what the player heard.

    A recorded sample is already a file, and it is the file in the
    package.  A made one is written out here.
    """
    sample = SAMPLES.get(name)
    if sample is not None:
        return write_sample(sample, directory)
    recorded = FILE_SAMPLES.get(name)
    if recorded is None:
        return None
    return sound_path(recorded.resource)


#: The level above which the mixed sounds are compressed rather than
#: kept.  Two taps together can be louder than one, and the file must
#: not fall apart when it is.
CLIP_LEVEL = 0.7

#: The level the compressed sounds are shaped towards.
#:
#: It is below full scale on purpose.  The file is encoded again
#: afterwards, and a lossy encode of a sound that is already at full
#: scale overshoots - so the mix has to leave room for it.  Without
#: that room a pile of overlapping sounds comes out of the recording
#: cracking.
CLIP_CEILING = 0.75


def mix_events(
    events,
    seconds: float,
    directory: Path = CACHE_DIR,
    rate: int = SAMPLE_RATE,
) -> Optional[Path]:
    """Mix a list of sounds into one WAV file.

    This is the way out of a recording with more rune sounds in it
    than FFmpeg can be given an input each for: the sounds are mixed
    here, and FFmpeg is given the one file.

    ``events`` is a list of ``(name, time, volume)`` - the sound, the
    second it belongs at, and how loud it was.  A fourth item is
    accepted and is how long the sound lasted, for a sound that was
    cut short: a cinematic's soundtrack that was cancelled is only in
    the recording for as long as it was heard.

    The result is one file, exactly ``seconds`` long, with the sounds
    in it where they belong and nothing louder than full scale.
    """
    if not events:
        return None
    total = max(1, int(rate * seconds))
    mixed = array("f", bytes(4 * total))

    for event in events:
        name, when, volume = event[0], event[1], event[2]
        duration = event[3] if len(event) > 3 else None
        path = sample_file(name, directory)
        if path is None:
            logger.warning("The sound %r is not there to be mixed in", name)
            continue
        try:
            with wave.open(str(path), "rb") as handle:
                channels = handle.getnchannels()
                file_rate = handle.getframerate()
                width = handle.getsampwidth()
                frames = handle.readframes(handle.getnframes())
        except (OSError, wave.Error) as exc:
            logger.warning("The sound %r could not be read: %s", name, exc)
            continue
        # A recording can be at a different rate from the mix, and at a
        # different depth and with a different number of channels.  The
        # sound is read at its own rate and stepped along at the mix's,
        # and its channels are averaged into the one channel the mix is.
        ratio = float(file_rate) / float(rate) if file_rate else 1.0
        span = max(1, channels)
        if width == 3:
            # 24 bits is three bytes, little-endian, with the sign in
            # the top bit.
            count = len(frames) // (3 * span)
            samples = array("i")
            for index in range(count * span):
                at = index * 3
                value = (
                    frames[at] | (frames[at + 1] << 8) | (frames[at + 2] << 16)
                )
                if value & 0x800000:
                    value -= 0x1000000
                samples.append(value)
            scale = 8388608.0
        else:
            count = len(frames) // (2 * span)
            samples = array("h")
            samples.frombytes(frames[: count * 2 * span])
            scale = 32768.0
        offset = int(max(0.0, float(when)) * rate)
        gain = max(0.0, float(volume))
        usable = int(count / ratio) if ratio > 0.0 else count
        if duration is not None:
            # The sound was cut short: only the part that was heard
            # goes into the mix.
            heard = int(max(0.0, float(duration)) * rate)
            usable = min(usable, heard)
        for index in range(usable):
            at = offset + index
            if at >= total:
                break
            source = min(int(index * ratio), count - 1)
            value = 0.0
            for channel in range(span):
                value += samples[source * span + channel] / scale
            mixed[at] += value / span * gain

    # The peaks are compressed rather than cut off, so that two taps
    # together do not turn into a crack - and the compression stops
    # short of full scale, so that the encode afterwards has room.
    for index in range(total):
        value = mixed[index]
        if value > CLIP_LEVEL or value < -CLIP_LEVEL:
            size = abs(value)
            over = (size - CLIP_LEVEL) / (1.0 - CLIP_LEVEL)
            shaped = CLIP_LEVEL + (CLIP_CEILING - CLIP_LEVEL) * math.tanh(over)
            mixed[index] = shaped if value > 0 else -shaped

    directory.mkdir(parents=True, exist_ok=True)
    out = directory / f"mixed-{_fingerprint_of(events)}-{int(seconds * 1000)}.wav"
    try:
        with wave.open(str(out), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(rate)
            handle.writeframes(
                array(
                    "h",
                    (
                        int(max(-1.0, min(1.0, value)) * 32767)
                        for value in mixed
                    ),
                ).tobytes()
            )
    except (OSError, wave.Error) as exc:
        logger.warning("The sounds could not be mixed: %s", exc)
        return None
    return out


def _fingerprint_of(events) -> str:
    """A short mark of what was mixed, for the file's name."""
    text = "|".join(
        "|".join(
            f"{item:.3f}" if isinstance(item, float) else str(item)
            for item in event
        )
        for event in events
    )
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


class RuneSounds(QObject):
    """The rune sounds, played through Qt.

    The effects are made when a sound is first wanted and kept, so
    that a quick click is a restart of an effect that is already
    there rather than a new sound and a new device.
    """

    def __init__(
        self,
        parent: Optional[QObject] = None,
        enabled: bool = True,
        volume: float = 0.5,
    ) -> None:
        super().__init__(parent)
        self._enabled = bool(enabled)
        self._volume = max(0.0, min(1.0, float(volume)))
        self._effects: dict[str, QSoundEffect] = {}
        self._sink = None

    # ---- The settings ------------------------------------------------------

    def set_enabled(self, enabled: bool) -> None:
        """Turn the sounds on or off."""
        self._enabled = bool(enabled)

    def enabled(self) -> bool:
        """Whether the sounds are on."""
        return self._enabled

    def set_volume(self, volume: float) -> None:
        """How loud the sounds are, from 0 to 1."""
        self._volume = max(0.0, min(1.0, float(volume)))
        for effect in self._effects.values():
            effect.setVolume(silent.volume(self._volume))

    def volume(self) -> float:
        """How loud the sounds are."""
        return self._volume

    # ---- Playing -----------------------------------------------------------

    def play(self, name: str) -> bool:
        """Play a sound by name.

        Says whether it was played.  A sound that cannot be made - no
        scratch folder, no device - is quietly not played, because a
        puzzle is not worth taking the player down for.
        """
        if not self._enabled or self._volume <= 0.0:
            return False
        effect = self._effect(name)
        if effect is None:
            return False
        try:
            effect.play()
        except Exception as exc:  # pragma: no cover - defensive
            logger.debug("The sound %r would not play: %s", name, exc)
            return False
        self._report(name)
        return True

    # ---- Reporting --------------------------------------------------------

    def set_event_sink(self, sink) -> None:
        """Be told about every sound that is played.

        The sink is called with the sound's name and the volume it
        was played at, as soon as the sound is played - so that a
        recording can put the sound into the file at the moment it
        was heard.  Nothing waits for anything, and a sound is never
        delayed by being reported.

        A sound that was *not* heard - the sounds are off, the volume
        is zero, or the device would not play it - is not reported:
        there is nothing to put in the file.
        """
        self._sink = sink

    def clear_event_sink(self) -> None:
        """Stop reporting the sounds."""
        self._sink = None

    def _report(self, name: str) -> None:
        """Tell the sink, if there is one."""
        sink = self._sink
        if sink is None:
            return
        try:
            sink(name, self._volume)
        except Exception as exc:  # pragma: no cover - defensive
            # A sink that cannot cope must not stop the sound.
            logger.debug("The sound %r was not reported: %s", name, exc)

    def _effect(self, name: str) -> Optional[QSoundEffect]:
        """The effect for a sound, made when it is first wanted."""
        effect = self._effects.get(name)
        if effect is not None:
            return effect
        if name not in SAMPLES and name not in FILE_SAMPLES:
            logger.debug("There is no sound called %r", name)
            return None
        path = sample_file(name)
        if path is None:
            logger.warning("The sound %r could not be found", name)
            return None
        effect = QSoundEffect(self)
        try:
            effect.setSource(QUrl.fromLocalFile(str(path)))
            effect.setVolume(silent.volume(self._volume))
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("The sound %r could not be made: %s", name, exc)
            return None
        self._effects[name] = effect
        return effect
