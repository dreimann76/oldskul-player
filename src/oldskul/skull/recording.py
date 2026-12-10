"""Recording the Awakened Relic into a shareable MP4.

The recording is the *running* relic. Nothing here draws a skull of
its own: the frames are the pictures the window has just painted, so
what is recorded is what is on the screen - the same light, the same
pitch, the same breath, the same runes.

The music is taken from the file that is playing rather than from the
sound card, so the recording is silent while it is being made and the
matching part of the file is muxed in afterwards. The part of the file
is chosen from the playback position at the first recorded frame and
at the last one, not from the moment the user pressed the button, so
the start-up latency does not shift the sound against the picture.

FFmpeg does the encoding. It is not bundled: the brief is explicit
that an unverified executable should not be introduced quietly, and
FFmpeg's own licence depends on how it was built. :func:`find_ffmpeg`
looks for one in the places a user can put one, and the recording
refuses to start - with a message that says why - when there is none.
"""

from __future__ import annotations

import collections
import logging
import os
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QRectF, QStandardPaths, Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QWidget

logger = logging.getLogger(__name__)

#: The size of the recording.
CANVAS_WIDTH = 1920
CANVAS_HEIGHT = 1080

#: How many frames a second the recording has.
FRAME_RATE = 30

#: How long a recording may be, in seconds.
MAX_SECONDS = 60

#: The colour behind the skull. A dark charcoal, so that the relic is
#: the brightest thing in the picture and the edges of the artwork -
#: which are soft - have something to sit against.
BACKGROUND = QColor(0x14, 0x16, 0x1A)

#: Where FFmpeg may be, if the environment says so. This is the way to
#: point the recorder at a particular copy without it having to be on
#: the PATH.
FFMPEG_ENV_VAR = "OLDSKUL_FFMPEG"

#: How many bytes of pictures may be waiting for the encoder. The
#: queue is deliberately bounded: a slow encoder must cost frames, not
#: memory.
MAX_PENDING_BYTES = 24 * 1024 * 1024

#: How far the encoder may fall behind before the recording gives up.
#: A recording whose picture is seconds behind its music is worse than
#: no recording, so this ends it with a message instead.
MAX_LAG_SECONDS = 2.0

#: How far the playback position may stray from where it should be
#: before it counts as a seek rather than a hiccup.
SEEK_TOLERANCE = 1.5

#: How close two moments in the music have to be to count as the same
#: one. The player's position is read in steps, and a picture taken at
#: the same step belongs to that step's frame. It is kept well below
#: a frame, so that a frame can never be given the *next* picture.
POSITION_EPSILON = 0.01

#: The shortest recording worth keeping, in frames.
#:
#: A recording of a fraction of a second is not a recording: it is
#: the space between pressing the button and letting go.  Below this
#: the file is not written at all, and the user is told why, because a
#: one-frame MP4 that plays for a blink is worse than no file.
MIN_FRAMES = 3

#: The most rune sounds that will be mixed into a recording one at a
#: time.
#:
#: Each sound is one input to FFmpeg and one branch of the filter
#: graph, and the graph is written into the command line - which is
#: not endless.  A recording with more sounds than this is mixed a
#: different way rather than not at all: the sounds are mixed into
#: one file first, and FFmpeg is given that.
MAX_EVENTS = 128

#: The marker for a frame that shows the picture before it again.
#: It is used when the encoder is too far behind to be given a
#: picture of its own.
REPEAT = object()

#: What is known about each FFmpeg that has been tried. Running
#: ``ffmpeg -version`` takes a moment, and the answer does not change
#: while the program is running.
_VERIFIED: dict[str, tuple[Optional[str]]] = {}


class RecordingError(RuntimeError):
    """Something stopped a recording from starting or finishing."""


@dataclass(frozen=True)
class SoundEvent:
    """One sound that was heard, and when it was heard.

    ``time`` is a time in the *recording* - the video's own clock -
    and not a time on the wall.  A recording has one timeline and it
    is the frames: the sound belongs to the frame that was on the
    screen when it was heard.

    ``volume`` is the level the sound was played at, which is the
    player's own level for the rune sounds.  The sample's own gain is
    inside the sound's file, and this is the rest of it.

    ``duration`` is how long the sound lasted, when that is known and
    is not simply the length of the file: a cinematic's soundtrack can
    be cut short, and the recording has to be cut with it.
    """

    #: The sound's name - the key into ``rune_sounds.SAMPLES``.
    name: str

    #: When it was heard, in seconds into the recording.
    time: float

    #: How loud it was, from 0 to 1.
    volume: float

    #: How long it lasted, in seconds, or ``None`` for all of it.
    duration: Optional[float] = None


@dataclass(frozen=True)
class MusicSpan:
    """One stretch of music in a recording.

    A recording used to hold one stretch of music: the track file,
    from where it was to where it got to.  A cinematic makes that
    untrue - the music fades out, stops, and comes back later - and a
    recording that cannot say so would have the music running on
    under the horn.

    ``source`` is the file the music is in and ``source_start`` where
    in that file this stretch begins.  ``start`` and ``end`` are where
    it is in the *recording*, and ``end`` of ``None`` means it runs to
    the end of the recording.  ``fade_in`` and ``fade_out`` are the
    fades at its ends, in seconds.
    """

    #: The file the music is in.
    source: Path

    #: Where in that file this stretch begins, in seconds.
    source_start: float

    #: Where it begins in the recording, in seconds.
    start: float

    #: Where it ends in the recording, or ``None`` for the end of it.
    end: Optional[float] = None

    #: The fade at the start of the stretch, in seconds.
    fade_in: float = 0.0

    #: The fade at the end of the stretch, in seconds.
    fade_out: float = 0.0

    def length(self) -> float:
        """How long the stretch is, in the recording."""
        if self.end is None:
            return 0.0
        return max(0.0, self.end - self.start)


@dataclass(frozen=True)
class Framing:
    """How a recording is framed.

    The canvas is the size the video is written at, and the crop is
    the part of the picture that is shown in it, as fractions of the
    picture's own width and height. ``None`` means the whole picture,
    scaled to fit.
    """

    name: str
    width: int
    height: int
    crop: Optional[tuple[float, float, float, float]] = None


#: The framing presets, by the name they are remembered under.
FRAMINGS: dict[str, tuple[str, int, int]] = {
    "cinematic": ("Cinematic", 1920, 1080),
    "close-up": ("Close-up", 1080, 1080),
}

#: The framing used when nothing has been chosen.
DEFAULT_FRAMING = "cinematic"

#: The close-up's crop, worked out once.
_CLOSE_UP_CROP: Optional[tuple[float, float, float, float]] = None


def _close_up_crop() -> tuple[float, float, float, float]:
    """The square that holds the whole skull.

    The skull is the artwork's opaque part, and the largest square
    that holds it is the closest the camera can get without clipping
    anything. The pitch does not clip it either: the perspective is
    scaled back into the frame it started in, so the skull only ever
    gets smaller and stays centred.

    The crop is a square, so the skull is not distorted by it.
    """
    global _CLOSE_UP_CROP
    if _CLOSE_UP_CROP is not None:
        return _CLOSE_UP_CROP
    from . import assets

    image = assets.load_base_image()
    width, height = image.width(), image.height()
    left, top, right, bottom = assets.artwork_content_bounds()
    if width <= 0 or height <= 0:
        _CLOSE_UP_CROP = (0.0, 0.0, 1.0, 1.0)
        return _CLOSE_UP_CROP

    # The square is measured in the artwork's own pixels, so that the
    # skull is not distorted by it.
    side = max((right - left) * width, (bottom - top) * height)
    centre_x = (left + right) / 2.0 * width
    centre_y = (top + bottom) / 2.0 * height
    _CLOSE_UP_CROP = (
        (centre_x - side / 2.0) / width,
        (centre_y - side / 2.0) / height,
        side / width,
        side / height,
    )
    return _CLOSE_UP_CROP


def framing_by_name(name: str) -> Framing:
    """The framing with that name, or the cinematic one."""
    if name == "close-up":
        return Framing("Close-up", 1080, 1080, _close_up_crop())
    return Framing("Cinematic", 1920, 1080, None)


def find_ffmpeg(configured: str = "") -> Optional[Path]:
    """Where FFmpeg is, if it is anywhere we are allowed to look.

    The places, in order:

    1. the ``OLDSKUL_FFMPEG`` environment variable, which is the user
       saying "this one";
    2. the path the user chose with the Browse button, which is the
       same thing said once and remembered;
    3. beside the running application, which is where a copy that was
       put there deliberately would live;
    4. the ``bin`` folder of a source checkout;
    5. the places FFmpeg is usually installed;
    6. the PATH.

    Nothing is downloaded and nothing is bundled: FFmpeg is not ours
    to redistribute, and how it was built decides which licence it
    carries.

    A file that is there but would not run is passed over, so that a
    broken copy does not stop the search.

    A path that was *asked for* - the environment variable, or the one
    the user chose - is not passed over: if it does not work, that is
    what the user needs to be told, rather than being given a
    different one without being told.
    """
    asked_for = os.environ.get(FFMPEG_ENV_VAR) or configured
    if asked_for:
        path = Path(asked_for)
        if path.is_file() and verify_ffmpeg(path) is None:
            return path
        return None

    for candidate in ffmpeg_candidates(configured):
        path = Path(candidate)
        if not path.is_file():
            continue
        if verify_ffmpeg(path) is None:
            return path
    return None


def ffmpeg_candidates(configured: str = "") -> list[Path]:
    """Every place FFmpeg might be, in the order they are looked in."""
    candidates: list[Path] = []

    override = os.environ.get(FFMPEG_ENV_VAR)
    if override:
        candidates.append(Path(override))

    if configured:
        candidates.append(Path(configured))

    executable = Path(sys.executable)
    if getattr(sys, "frozen", False):
        candidates.append(executable.parent / "ffmpeg.exe")
    else:
        root = Path(__file__).resolve().parents[2]
        candidates.append(root / "bin" / "ffmpeg.exe")

    candidates.extend(installed_ffmpeg_locations())

    found = shutil.which("ffmpeg")
    if found:
        candidates.append(Path(found))
    return candidates


def installed_ffmpeg_locations() -> list[Path]:
    """The places FFmpeg is usually installed on Windows.

    Most people who have FFmpeg have it because something else put it
    there: Shotcut and HandBrake both ship a copy, the package
    managers put it in their own places, and plenty of people unpack
    it into a folder of their own. Those are all worth looking in
    before giving up and asking.
    """
    program_files = [
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")),
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")),
    ]
    candidates: list[Path] = []
    for root in program_files:
        candidates.append(root / "ffmpeg" / "bin" / "ffmpeg.exe")
        candidates.append(root / "ffmpeg" / "ffmpeg.exe")
        # Shotcut and HandBrake both ship an FFmpeg of their own.
        candidates.append(root / "Shotcut" / "ffmpeg.exe")
        candidates.append(root / "HandBrake" / "ffmpeg.exe")

    candidates.append(Path("C:/ffmpeg/bin/ffmpeg.exe"))
    candidates.append(Path("C:/ffmpeg/ffmpeg.exe"))
    candidates.append(
        Path(os.environ.get("ProgramData", r"C:\ProgramData"))
        / "chocolatey"
        / "bin"
        / "ffmpeg.exe"
    )

    home = Path.home()
    candidates.append(home / "scoop" / "shims" / "ffmpeg.exe")
    candidates.append(
        home / "scoop" / "apps" / "ffmpeg" / "current" / "ffmpeg.exe"
    )

    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(
            Path(local) / "Microsoft" / "WinGet" / "Links" / "ffmpeg.exe"
        )
        candidates.append(
            Path(local) / "Programs" / "ffmpeg" / "bin" / "ffmpeg.exe"
        )
    return candidates


def verify_ffmpeg(path: Path) -> Optional[str]:
    """Whether this FFmpeg actually runs.

    ``None`` means it does. Anything else says why not, in words meant
    for the user.

    A file being there is not the same as it working: a copy that is
    the wrong architecture, or one whose libraries are missing, is
    there and does nothing.
    """
    key = str(path)
    cached = _VERIFIED.get(key)
    if cached is not None:
        return cached[0]
    problem = _verify_ffmpeg(path)
    _VERIFIED[key] = (problem,)
    return problem


def _verify_ffmpeg(path: Path) -> Optional[str]:
    """Run ``ffmpeg -version`` and see what it says."""
    try:
        result = subprocess.run(
            [str(path), "-version"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=20,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except subprocess.TimeoutExpired:
        return "it did not answer in time"
    except OSError as exc:
        return f"it could not be run: {exc}"
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", "replace").strip()
        return f"it did not run properly: {message}" if message else (
            "it did not run properly"
        )
    return None


def missing_ffmpeg_reason(configured: str = "") -> str:
    """Why there is no FFmpeg to record with, in words for the user."""
    override = os.environ.get(FFMPEG_ENV_VAR)
    if override:
        path = Path(override)
        if not path.is_file():
            return (
                f"The FFmpeg that {FFMPEG_ENV_VAR} points at is not "
                f"there:\n{path}\n\n"
                "It may have been moved, renamed or uninstalled."
            )
        problem = verify_ffmpeg(path)
        if problem:
            return (
                f"The FFmpeg that {FFMPEG_ENV_VAR} points at would not "
                f"run:\n{path}\n\n{problem}"
            )
    if configured:
        path = Path(configured)
        if not path.is_file():
            return (
                f"The FFmpeg that was chosen is not there any more:\n"
                f"{path}\n\n"
                "It may have been moved, renamed or uninstalled."
            )
        problem = verify_ffmpeg(path)
        if problem:
            return (
                f"The FFmpeg that was chosen would not run:\n{path}\n\n"
                f"{problem}"
            )
    return (
        "FFmpeg is needed to record, and it could not be found.\n\n"
        "It is looked for in the OLDSKUL_FFMPEG environment variable, "
        "beside OldSkul Player, in the places it is usually installed "
        "(Shotcut and HandBrake both ship a copy) and on the PATH.\n\n"
        "Browse for it, and the choice is remembered."
    )


def find_ffprobe(ffmpeg: Path) -> Optional[Path]:
    """The ``ffprobe`` that sits beside an ``ffmpeg``, if there is one.

    Only used by the tests, to look at what was recorded.
    """
    probe = ffmpeg.with_name("ffprobe.exe")
    if not probe.is_file():
        probe = ffmpeg.with_name("ffprobe")
    return probe if probe.is_file() else None


class _FrameQueue:
    """The frames waiting for the encoder.

    The painting thread puts a frame down and goes back to painting; the
    writer thread takes frames and writes them. Neither waits for the
    other: a slow encoder costs the *content* of a frame, never the
    length of the recording.

    The queue is bounded, because a queue that grows without limit is a
    queue that runs the machine out of memory. When there is no room
    for another picture, the frame holds the picture before it instead,
    so that the recording still has the same number of frames - and so
    the sound still lines up with it.
    """

    def __init__(self, limit_bytes: int = MAX_PENDING_BYTES) -> None:
        self._items: "collections.deque" = collections.deque()
        self._condition = threading.Condition()
        self._limit = limit_bytes
        self._bytes = 0
        self._closed = False

    def put(self, item) -> None:
        """Put one frame down. Never waits, and never blocks."""
        with self._condition:
            self._items.append(item)
            if item is not REPEAT:
                self._bytes += item.sizeInBytes()
            self._condition.notify()

    def take(self, timeout: float = 0.2):
        """The next frame, or None when there is nothing more coming."""
        with self._condition:
            while not self._items and not self._closed:
                self._condition.wait(timeout)
            if not self._items:
                return None
            item = self._items.popleft()
            if item is not REPEAT:
                self._bytes -= item.sizeInBytes()
            return item

    def close(self) -> None:
        """No more frames are coming."""
        with self._condition:
            self._closed = True
            self._condition.notify_all()

    def room_for(self, size: int) -> bool:
        """Whether another picture of this size would fit."""
        with self._condition:
            return self._bytes + size <= self._limit

    def pending(self) -> int:
        """How many frames are waiting to be written."""
        with self._condition:
            return len(self._items)

    def bytes_used(self) -> int:
        """How much memory the waiting pictures take."""
        with self._condition:
            return self._bytes


class _FrameWriter(threading.Thread):
    """The thread that turns pictures into encoded video.

    The pictures arrive from the window's paint path; this thread
    composes them onto the canvas and writes them to FFmpeg's pipe.
    The two are kept apart so that a slow encoder cannot hold up the
    painting, and so that the painting never has to wait for the
    encoder.
    """

    def __init__(
        self,
        process: subprocess.Popen,
        frames: _FrameQueue,
        framing: Framing,
    ) -> None:
        super().__init__(name="oldskul-recorder", daemon=True)
        self._process = process
        self._frames = frames
        self._framing = framing
        # The canvas is the frame that is written: it is in the format
        # FFmpeg asks for, so nothing has to be converted afterwards.
        self._canvas = QImage(
            framing.width, framing.height, QImage.Format_RGB888
        )
        self._canvas.fill(BACKGROUND)
        self._error: Optional[str] = None
        self._written = 0

    def written(self) -> int:
        """How many frames have been written."""
        return self._written

    def error(self) -> Optional[str]:
        """What FFmpeg said, if it said anything."""
        return self._error

    def run(self) -> None:
        try:
            self._run()
        except Exception as exc:  # pragma: no cover - defensive
            self._error = str(exc)
            logger.exception("The recording writer failed")

    def _run(self) -> None:
        stdin = self._process.stdin
        while True:
            item = self._frames.take()
            if item is None:
                break
            self._write(item)
        if stdin is not None:
            try:
                stdin.close()
            except OSError:
                pass

    def _write(self, item) -> None:
        """Compose one frame onto the canvas and hand it to FFmpeg."""
        if item is not REPEAT:
            self._compose(item)
        data = bytes(self._canvas.constBits())
        stdin = self._process.stdin
        if stdin is None:
            raise RecordingError("FFmpeg is not reading its input.")
        try:
            stdin.write(data)
        except (BrokenPipeError, OSError) as exc:
            raise RecordingError(f"FFmpeg stopped reading: {exc}") from exc
        self._written += 1

    def _compose(self, picture: QImage) -> None:
        """Draw the picture onto the canvas, over the background."""
        painter = QPainter(self._canvas)
        painter.fillRect(self._canvas.rect(), BACKGROUND)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        crop = self._framing.crop
        if crop is None:
            painter.drawImage(
                QRectF(self._placement(picture)), picture, picture.rect()
            )
        else:
            # The close-up: the part of the picture that holds the
            # skull, scaled up to fill the square canvas.
            x, y, width, height = crop
            source = QRectF(
                x * picture.width(), y * picture.height(),
                width * picture.width(), height * picture.height(),
            )
            painter.drawImage(
                QRectF(
                    0, 0, self._canvas.width(), self._canvas.height()
                ),
                picture, source,
            )
        painter.end()

    def _placement(self, picture: QImage) -> QRectF:
        """Where the picture goes on the canvas.

        The skull is scaled to fit the canvas and centred, and its
        shape is kept: it is never stretched to fill the canvas.
        """
        if picture.width() <= 0 or picture.height() <= 0:
            return QRectF(0, 0, self._framing.width, self._framing.height)
        ratio = min(
            self._framing.width / picture.width(),
            self._framing.height / picture.height(),
        )
        width = picture.width() * ratio
        height = picture.height() * ratio
        return QRectF(
            (self._framing.width - width) / 2.0,
            (self._framing.height - height) / 2.0,
            width,
            height,
        )


class DemoRecorder:
    """Records the running relic, and the music that is playing with it.

    The recorder is driven by the window: :meth:`capture` is called
    with each picture the window paints, and the recorder decides which
    of them are frames of the recording. It also watches the playback,
    and ends the recording if the music stops, is seeked, changes track
    or changes speed - because a recording whose sound does not match
    its picture is worse than no recording.
    """

    def __init__(
        self,
        engine,
        output: Optional[Path] = None,
        clock=None,
        ffmpeg_path: str = "",
        framing: Optional[Framing] = None,
    ) -> None:
        self._engine = engine
        self._output = output
        # The FFmpeg the user chose, if they chose one.
        self._ffmpeg_path = ffmpeg_path
        # How the recording is framed.
        self._framing = framing or framing_by_name(DEFAULT_FRAMING)
        # The clock the schedule is kept on. It is a parameter so that
        # a test can say exactly when each frame was taken.
        self._clock = clock or time.monotonic
        self._process: Optional[subprocess.Popen] = None
        self._writer: Optional[_FrameWriter] = None
        self._frames: _FrameQueue = _FrameQueue()
        self._temporary: Optional[Path] = None
        self._recording = False
        self._last_position: Optional[float] = None
        self._submitted = 0
        # The pictures taken so far, with the moments they were taken
        # at, so that a frame can be given the picture that was on the
        # screen at its own moment.
        self._paintings: "collections.deque" = collections.deque()
        self._current_picture: Optional[QImage] = None
        self._last_capture: Optional[float] = None
        self._broken: Optional[str] = None
        self._start_time = 0.0

        # ---- The dormant phase -------------------------------------------
        #
        # A recording may begin before the music does. The dormant
        # skull is recorded on the wall clock, because there is no
        # music to be in step with, and the music joins the recording
        # when it starts - at the point in the video where it really
        # began, so that the two seconds of silence before it are
        # still there.
        #
        # ``_music_start_frame`` is the frame the music joins at: the
        # dormant frames before it are the leading silence, and the
        # music's delay in the finished video is that many frames.
        self._playing = False
        self._music_start_frame = 0
        self._music_start_position: Optional[float] = None
        # The picture on the screen while the relic is dormant.
        self._dormant_picture: Optional[QImage] = None
        # Where the music was when the recording began, so that a
        # position that moves on from it can be recognised as music
        # that has started.
        self._dormant_position: Optional[float] = None
        # How many pictures the encoder was actually given.
        self._written = 0
        # How many frames showed the picture before them again, because
        # the encoder could not keep up.
        self._repeated = 0
        # The sounds that were heard while the recording was running.
        self._events: list[SoundEvent] = []
        # The stretches of music in the recording.  There is usually
        # one; a cinematic makes more of them, because the music stops
        # and comes back.
        self._spans: list[MusicSpan] = []
        # Whether the music has been stopped by a cinematic.  While it
        # is, the recording is on the wall clock and the music's own
        # clock is not running.
        self._paused = False
        # The recording's clock is the music's clock while the music
        # plays, and the wall clock while it does not.  These are the
        # two ends of that: the recording time and the music position
        # they were joined at.  A cinematic that pauses the music moves
        # them, so that the recording does not jump when the music
        # comes back.
        self._anchor_time = 0.0
        self._anchor_position = 0.0
        # Where the music was left when a cinematic stopped it, so
        # that the recorder can tell a music that is still stopped
        # from one the player has started again.
        self._paused_position: Optional[float] = None
        # The track the recording is of.
        self._track_path: Optional[Path] = None
        # How many sounds were left out of the recording because they
        # fell outside it.
        self._dropped = 0
        # The file the sounds were mixed into, when there were too
        # many of them for FFmpeg to be given one each.
        self._mixed: Optional[Path] = None
        # The things that happened that the recording cannot show.
        # They are given to the caller with the finished recording, so
        # that a recording which is not quite what was heard says so.
        self._notes: list[str] = []

    # ---- State -----------------------------------------------------------

    def is_recording(self) -> bool:
        """Whether a recording is running."""
        return self._recording

    def ffmpeg_path(self) -> str:
        """The FFmpeg that was chosen, if one was."""
        return self._ffmpeg_path

    def set_ffmpeg_path(self, path: str) -> None:
        """Use this FFmpeg from now on."""
        self._ffmpeg_path = str(path or "")

    def framing(self) -> Framing:
        """How the recording is framed."""
        return self._framing

    def set_framing(self, framing: Framing) -> None:
        """Frame the recording this way from now on.

        It takes effect on the next recording: a recording that has
        started keeps the framing it began with.
        """
        self._framing = framing

    def elapsed(self) -> float:
        """How long the recording has been running, in seconds."""
        if not self._recording:
            return 0.0
        return min(MAX_SECONDS, self._clock() - self._start_time)

    def frames(self) -> int:
        """How many frames have been submitted."""
        return self._submitted

    def dropped_events(self) -> int:
        """How many sounds were left out of the recording.

        A sound heard after the last frame has no picture to go with,
        and it is left out rather than moved back into the recording.
        The number is here so that the loss can be reported rather
        than passed over in silence.
        """
        return self._dropped

    def repeated_frames(self) -> int:
        """How many frames showed the picture before them again.

        A frame is lost when the encoder cannot keep up: the frame
        still happens and still counts - so the recording keeps its
        length and the sound still lines up with it - but it shows the
        picture before it again.

        The number is here so that the loss can be reported rather
        than passed over in silence.
        """
        return self._repeated

    def has_sound(self) -> bool:
        """Whether the recording will have any sound in it.

        A recording may begin before the music does - that is how the
        awakening is caught - and if the music never starts, the
        recording is saved without a sound.  The caller is told, so
        that it can say so rather than leave a silent file behind.

        The rune sounds count too: a recording made while the relic
        was dormant, with runes pressed in it, has the taps in it
        even though it has no music.
        """
        return self.has_music() or bool(self._events)

    def has_music(self) -> bool:
        """Whether the recording has any music in it."""
        return self._music_start_position is not None

    def events(self) -> list[SoundEvent]:
        """The sounds that were heard while the recording was running."""
        return list(self._events)

    def notes(self) -> list[str]:
        """The things that happened that the recording cannot show.

        A recording that is not quite what was heard says so rather
        than passing for one that is.
        """
        return list(self._notes)

    def note_problem(self, text: str) -> None:
        """Something happened that the recording cannot show.

        The note is kept and given to the caller with the finished
        recording.
        """
        if not self._recording:
            return
        message = str(text).strip()
        if message and message not in self._notes:
            self._notes.append(message)

    def add_event(
        self,
        name: str,
        volume: float = 1.0,
        duration: Optional[float] = None,
    ) -> None:
        """Note a sound that was heard while the recording was running.

        The sound is placed on the recording's own clock, so that the
        tap and the picture the player was looking at when they heard
        it are the same moment.

        ``duration`` is how long the sound lasted, when it is not the
        whole of the file: a cinematic's soundtrack can be cut short.
        """
        if not self._recording:
            return
        self._events.append(
            SoundEvent(
                str(name),
                self.video_time(),
                max(0.0, min(1.0, float(volume))),
                None if duration is None else max(0.0, float(duration)),
            )
        )

    def cut_event(self, name: str, at: float) -> None:
        """A sound was stopped before it had finished.

        The last sound of that name is shortened to end at ``at``, so
        that the recording stops with the sound.
        """
        for index in range(len(self._events) - 1, -1, -1):
            event = self._events[index]
            if event.name != name:
                continue
            length = at - event.time
            if length > 0.0 and (
                event.duration is None or length < event.duration
            ):
                self._events[index] = replace(event, duration=length)
            return

    # ---- What a cinematic does to the music -------------------------------

    def note_music_fading_out(self, fade: float = 0.0) -> None:
        """A cinematic has begun fading the music out.

        The fade is put at the end of the music's stretch in the
        recording, so that it fades over the last of the *music* and
        not over the last of the recording.

        The fade is announced rather than watched for: a recorder
        that polls the music's position cannot see a fade that is
        happening, only one that has happened.
        """
        if not self._recording or not self._spans:
            return
        span = self._spans[-1]
        self._spans[-1] = replace(span, fade_out=max(0.0, float(fade)))

    def note_music_paused(self) -> None:
        """A cinematic has faded the music out and stopped it.

        The music's stretch in the recording ends here.  The
        recording goes on the wall clock from now on, so that it keeps
        its length while the music is away.
        """
        if not self._recording:
            return
        at = self.video_time()
        self._paused = True
        if self._spans:
            span = self._spans[-1]
            self._spans[-1] = replace(span, end=at)
        # Where the music was left, so that the recorder can tell the
        # difference between a music that is still stopped and one the
        # player has started again.
        self._paused_position = self._engine.position()
        # The music is not expected to move on while it is stopped.
        self._last_position = None
        self._last_capture = None

    def note_music_fade_abandoned(self) -> None:
        """The fade was abandoned: the music carries on at full level.

        A cinematic that was cancelled while the music was fading puts
        the gain back.  The recording cannot show that - the fade
        would have to be a dip that does not reach silence, and there
        is no such thing in the filter graph - so the fade is taken
        out again and the recording says that it is not quite what was
        heard.
        """
        if not self._recording:
            return
        if self._spans:
            span = self._spans[-1]
            self._spans[-1] = replace(span, fade_out=0.0)
        self.note_problem(
            "the awakening was cancelled while the music was fading, "
            "so the dip in the music is not in the recording"
        )

    def note_music_resumed(self, position: float, fade: float = 0.0) -> None:
        """A cinematic has put the music back.

        ``position`` is where in the track it was put back, so that
        the recording has the right part of the music.
        """
        if not self._recording:
            return
        at = self.video_time()
        if self._music_start_position is None:
            # The recording began while the music was away - in the
            # middle of an awakening, say.  The music joins the
            # recording here, and the frames before it are the
            # silence that came first.
            self._playing = True
            self._music_start_position = float(position)
            self._music_start_frame = self._submitted
        self._paused = False
        # The music's clock is joined again where the recording has
        # got to, so that the recording does not jump when the music
        # comes back.
        self._anchor_time = at
        self._anchor_position = float(position)
        source = self._track_path or Path()
        self._spans.append(
            MusicSpan(
                source=source,
                source_start=float(position),
                start=at,
                fade_in=max(0.0, float(fade)),
            )
        )
        self._last_position = None
        self._last_capture = None

    def video_time(self) -> float:
        """When 'now' is, in the recording being made.

        The recording's timeline is the frame grid.  Before the music
        joins, the frames are on the wall clock, so the wall clock is
        the timeline.  Once the music is playing, the frames are on
        the music's clock - and the music itself is delayed by the
        frames that came before it, so the music's clock is the
        timeline as well.

        The two agree at the handover to within a frame, which is as
        close as the frame grid can tell them apart.

        A cinematic that pauses the music is the third case: the
        music's clock stops with it, and the recording goes on the
        wall clock, so that the recording does not stop as well.  The
        music's clock is joined again where it left off when the music
        comes back.
        """
        if self._paused:
            return max(0.0, self._clock() - self._start_time)
        if self._playing and self._music_start_position is not None:
            position = self._engine.position()
            return (
                self._anchor_time
                + max(0.0, position - self._anchor_position)
            )
        return max(0.0, self._clock() - self._start_time)

    # ---- The recording ---------------------------------------------------

    def start(self) -> None:
        """Begin recording.

        The music does not have to be playing yet. A recording may
        begin while the relic is dormant: the dormant skull is
        recorded, and the music joins the recording when it starts, at
        the point in the video where it really began.

        Raises :class:`RecordingError` - with a message meant for the
        user - when it cannot: no FFmpeg, no music, or a file that is
        not there.
        """
        if self._recording:
            raise RecordingError("A recording is already running.")

        ffmpeg = find_ffmpeg(self._ffmpeg_path)
        if ffmpeg is None:
            raise RecordingError(
                missing_ffmpeg_reason(self._ffmpeg_path)
            )

        track = self._engine.current_track()
        if track is None:
            raise RecordingError("There is no music to record.")
        source = Path(track.path)
        if not source.is_file():
            raise RecordingError(
                "The recording needs a music file on this computer, and "
                "there is not one."
            )
        # The track the recording is of.  A different track part way
        # through ends the recording, because the part of the music
        # that would be cut out of it would be the wrong part.
        self._track_path = source

        self._temporary = Path(
            os.environ.get("TEMP") or os.environ.get("TMP") or "."
        ) / f"oldskul-demo-{int(time.time() * 1000)}.mp4"

        command = [
            str(ffmpeg),
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{self._framing.width}x{self._framing.height}",
            "-r", str(FRAME_RATE),
            "-i", "pipe:0",
            "-an",
            "-c:v", "libx264",
            "-preset", "veryfast",
            "-crf", "20",
            "-pix_fmt", "yuv420p",
            str(self._temporary),
        ]
        logger.info("Recording to %s", self._temporary)
        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except OSError as exc:
            self._temporary = None
            raise RecordingError(f"FFmpeg could not be started: {exc}") from exc

        # A fresh queue for every recording.  The one from the last
        # recording was closed when that recording ended, and a closed
        # queue takes nothing - so a recording made after another one
        # would have no pictures in it at all.
        self._frames = _FrameQueue()
        self._writer = _FrameWriter(self._process, self._frames, self._framing)
        self._writer.start()
        self._recording = True
        self._start_time = self._clock()
        self._last_position = None
        self._submitted = 0
        self._paintings.clear()
        self._current_picture = None
        self._last_capture = None
        self._broken = None
        # The dormant phase.
        self._playing = False
        self._music_start_frame = 0
        self._music_start_position = None
        self._dormant_picture = None
        self._dormant_position = None
        self._written = 0
        self._repeated = 0
        self._events = []
        self._spans = []
        self._paused = False
        self._anchor_time = 0.0
        self._anchor_position = 0.0
        self._paused_position = None
        self._mixed = None
        self._notes = []

    def capture(self, picture: QImage) -> None:
        """Take the picture the window has just painted.

        The frames are on the music's clock rather than on the
        painting's: every frame of the recording covers a thirtieth of
        a second of the music, and shows the relic as it was at that
        moment. That is what keeps the picture and the sound together
        - they are on one timeline, not two.

        Before the music starts there is nothing to be in step with, so
        the dormant frames are on the clock instead, and the music
        joins the recording at the frame where it began.
        """
        if not self._recording:
            return
        now = self._clock()
        position = self._engine.position()
        state = self._engine.playback_state()

        if self._paused and state == "playing":
            # The music has come back on its own.  A cinematic says so
            # when it puts the music back, so this is only reached when
            # the player did it - pressed play after cancelling an
            # awakening, or pressed play while one was running.
            if (
                self._paused_position is None
                or position > self._paused_position + POSITION_EPSILON
            ):
                self.note_music_resumed(position, 0.0)

        if not self._playing:
            # The relic is dormant. The frames are on the clock, and
            # the picture is whatever is on the screen now.
            self._dormant_picture = picture.copy()
            if not self._music_started(state, position):
                self._emit_dormant_frames(now)
                return
            # The music has started: it joins the recording here.
            self._begin_music(now, position)
        else:
            if (
                not self._paused
                and self._last_position is not None
                and self._last_capture is not None
            ):
                # The music should have moved on by the time that has
                # passed. If it did not, it was seeked - and a recording
                # of a seeked track has sound that does not match it.
                expected = self._last_position + (now - self._last_capture)
                if abs(position - expected) > SEEK_TOLERANCE:
                    self._broken = "the music was seeked"
                    return
            self._last_capture = now
            self._last_position = position

        # The picture is copied, because the window paints into the
        # same image every time and the next paint would overwrite it.
        # It is tagged with the recording's own clock, which is the
        # music's clock while the music plays and the wall clock while
        # a cinematic has it stopped.
        self._paintings.append((self.video_time(), picture.copy()))

        # Every frame whose moment has come is made now.  The frames
        # are on the recording's clock, so the recording keeps its
        # length even while the music is stopped.
        now_time = self.video_time()
        while self._submitted / FRAME_RATE <= now_time + POSITION_EPSILON:
            self._emit_frame(self._submitted / FRAME_RATE)

    def _music_started(self, state: str, position: float) -> bool:
        """Whether the music has begun.

        The player says so with its state, but the state is not always
        prompt: a player that has just been told to play may take a
        moment to say that it is playing, and a recording that waits
        for the state alone would miss the beginning of the song -
        and with it the awakening, which is the moment the music
        starts.

        So the position is watched as well.  A position that has moved
        on from where it was is a position that is being played, and
        that is a music that has begun.
        """
        if state == "playing":
            return True
        if self._dormant_position is None:
            self._dormant_position = position
            return False
        return position > self._dormant_position + POSITION_EPSILON

    def _begin_music(self, now: float, position: float) -> None:
        """The music joins the recording.

        The music starts at the frame the recording is already at, so
        the frames before it are the leading silence - and the music's
        delay in the finished video is exactly those frames.
        """
        self._playing = True
        self._music_start_frame = self._submitted
        self._music_start_position = position
        self._anchor_time = self._music_start_frame / FRAME_RATE
        self._anchor_position = position
        self._spans.append(
            MusicSpan(
                source=self._track_path or Path(),
                source_start=position,
                start=self._anchor_time,
            )
        )
        self._paintings.clear()
        self._current_picture = self._dormant_picture
        self._last_position = position
        self._last_capture = now

    def _emit_dormant_frames(self, now: float) -> None:
        """The frames of the dormant relic, on the clock.

        There is no music to be in step with, so the frames are a
        thirtieth of a second apart on the wall clock. The count is
        what matters: it is the length of the silence that comes
        before the music.
        """
        due = int((now - self._start_time) * FRAME_RATE + 1e-9) + 1
        while self._submitted < due:
            self._submit(self._dormant_picture)
            self._submitted += 1

    def _emit_frame(self, moment: float) -> None:
        """Make one frame: the relic as it was at that moment."""
        # The picture that was on the screen then is the last one
        # taken before then.
        while (
            self._paintings
            and self._paintings[0][0] <= moment + POSITION_EPSILON
        ):
            self._current_picture = self._paintings.popleft()[1]
        self._submit(self._current_picture)
        self._submitted += 1

    def _submit(self, picture: Optional[QImage]) -> None:
        """Hand one frame to the writer, without ever waiting for it."""
        if picture is not None and self._frames.room_for(picture.sizeInBytes()):
            self._frames.put(picture)
            return
        # The encoder is behind and there is no room for the picture.
        # The frame still happens and still counts, but it shows the
        # picture before it again: the recording keeps its length, and
        # so the sound still lines up with it.
        self._frames.put(REPEAT)
        self._repeated += 1

    def stop(self, allow_silent: bool = False) -> Optional[Path]:
        """Finish the recording and return the file it made.

        The picture is muxed with the part of the music that was
        playing while it was made. ``None`` means there was nothing to
        record.

        ``allow_silent`` says that a recording without sound is
        wanted.  Without it, a recording that has no music in it is
        refused: a file that looks like a demo and has nothing to
        hear is not what the user asked for, and they are asked
        whether they want it rather than being handed it.
        """
        if not self._recording:
            return None
        self._recording = False
        writer = self._writer
        self._writer = None
        if writer is not None:
            # No more frames are coming; the writer finishes the ones
            # it has and then stops.
            self._frames.close()
            writer.join(timeout=30.0)
        # How many pictures the encoder actually got.  A recording
        # whose pictures never reached the encoder has no video in it,
        # and saying so is better than letting FFmpeg's complaint
        # about it stand.
        self._written = writer.written() if writer is not None else 0
        if self._repeated:
            logger.info(
                "%d of the %d frames showed the picture before them again: "
                "the encoder could not keep up.  The recording keeps its "
                "length, so the sound still lines up with it.",
                self._repeated, self._submitted,
            )

        if self._written <= 0:
            # Nothing ever reached the encoder, so there is no picture
            # in the file.  FFmpeg's own complaint about it is a
            # puzzle; this is what it means.
            #
            # This is not the usual cause any more.  The relic is
            # drawn for the recording whether it is on the screen or
            # not, so a recording made with the skull in the tray
            # keeps working.  Something else has gone wrong.
            self.cancel()
            raise RecordingError(
                "The recording produced no pictures: nothing was ever "
                "drawn for the encoder to record.\n\n"
                "The relic is drawn for the recording whether it is on "
                "the screen or not, so this is not because the skull "
                "was hidden.  The machine may have been too busy to "
                "keep up - close whatever else is running and record "
                "again."
            )

        if not allow_silent and not self.has_sound():
            # The user has not said they want a recording with no
            # sound in it, so there is nothing to finish.  The frames
            # that were made are thrown away with the rest.
            self.cancel()
            raise RecordingError(
                "The recording has no sound, because the music was not "
                "playing while it was being made.\n\n"
                "Press play first, and then record - the music is taken "
                "from the file that is playing, so it has to be playing."
            )

        process = self._process
        self._process = None
        error = writer.error() if writer is not None else None
        if process is not None:
            try:
                _, stderr = process.communicate(timeout=60.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.communicate()
                stderr = b""
            if error is None and stderr:
                error = stderr.decode("utf-8", "replace").strip()
            if process.returncode not in (0, None):
                error = error or f"FFmpeg exited with {process.returncode}."

        try:
            return self._finish(error)
        finally:
            self._clean_up()

    def _finish(self, error: Optional[str]) -> Optional[Path]:
        """Mux the picture, the music and the sounds together."""
        temporary = self._temporary
        self._temporary = None
        if temporary is None or not temporary.is_file():
            raise RecordingError(
                "FFmpeg did not write the recording"
                + (f": {error}" if error else ".")
            )
        if error:
            raise RecordingError(f"FFmpeg failed: {error}")

        output = self._output or default_output_path()
        ffmpeg = find_ffmpeg(self._ffmpeg_path)
        if ffmpeg is None:  # pragma: no cover - it was there a moment ago
            raise RecordingError("FFmpeg went away while recording.")

        if self._written < MIN_FRAMES:
            # A handful of frames is not a recording; it is the space
            # between pressing the button and letting go.
            raise RecordingError(
                "The recording was too short to keep: it was "
                f"{self._written / FRAME_RATE:.1f} seconds long.\n\n"
                "Hold on for a moment before stopping it."
            )

        # The music, if there is any.  There may be more than one
        # stretch of it: a cinematic stops the music and puts it back,
        # and the recording has to say where the music was and where it
        # went.
        spans: list[MusicSpan] = []
        if self._music_start_position is not None:
            track = self._engine.current_track()
            source = Path(track.path) if track is not None else None
            if source is None or not source.is_file():
                raise RecordingError(
                    "The music file went away while the recording was running."
                )
            for span in self._spans:
                end = span.end
                if end is None:
                    # The music was still playing when the recording
                    # ended: it runs to the end of the picture.
                    end = self._written / FRAME_RATE
                if end > span.start:
                    spans.append(replace(span, source=source, end=end))
            if not spans:
                # The music did not get any further into the track
                # while the recording was being made, so there is no
                # part of it to put beside the picture.
                raise RecordingError(
                    "The recording was too short to keep: the music did "
                    "not get any further into the track while it was "
                    "being recorded.\n\n"
                    "Let the music play for a moment before stopping "
                    "the recording."
                )

        # The length of the picture, which is the length of the sound.
        length = self._written / FRAME_RATE

        # The sounds, and the ones that do not belong in the picture.
        events, dropped = self._events_in_range(length)
        self._dropped = len(dropped)
        if dropped:
            logger.info(
                "%d of the %d rune sounds fall outside the recording and "
                "are not in it",
                len(dropped), len(self._events),
            )

        command = self._mix_command(
            ffmpeg, temporary, output, spans, events, length
        )
        if spans:
            logger.info(
                "Muxing %s with %d stretch(es) of %s and %d sounds",
                temporary, len(spans), spans[0].source, len(events),
            )
        elif events:
            logger.info(
                "Muxing %s with %d rune sounds and no music",
                temporary, len(events),
            )
        else:
            logger.info("Muxing %s with no sound", temporary)
        try:
            result = subprocess.run(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                timeout=120.0,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired as exc:
            self._discard_output(output)
            raise RecordingError("FFmpeg took too long to finish.") from exc
        except OSError as exc:
            self._discard_output(output)
            raise RecordingError(f"FFmpeg could not be started: {exc}") from exc
        if result.returncode != 0:
            message = result.stderr.decode("utf-8", "replace").strip()
            # FFmpeg may have made half a file before it gave up.  A
            # file that cannot be played is worse than no file, so it
            # is taken away rather than left to be found later.
            self._discard_output(output)
            raise RecordingError(f"FFmpeg could not finish the file: {message}")

        if not output.is_file() or output.stat().st_size <= 0:
            self._discard_output(output)
            raise RecordingError(
                "FFmpeg finished, but wrote nothing that can be played."
            )

        logger.info("Recorded %s", output)
        return output

    @staticmethod
    def _discard_output(output: Path) -> None:
        """Take away a file that was made but is not playable."""
        try:
            if output.is_file():
                output.unlink()
        except OSError:
            pass

    # ---- Putting the sound together ---------------------------------------

    def _events_in_range(
        self, length: float
    ) -> tuple[list[SoundEvent], list[SoundEvent]]:
        """The sounds that belong in the recording, and those that do not.

        A sound that was heard after the last frame has no picture to
        go with.  It is left out rather than moved back into the
        recording: a sound in the wrong place is worse than a sound
        that is not there, and the recording's length is not changed
        to make room for it.

        A sound that has a length - a cinematic's soundtrack - is cut
        to the end of the recording when the recording ends in the
        middle of it, so that it is only in the recording for as long
        as it was heard.
        """
        kept: list[SoundEvent] = []
        dropped: list[SoundEvent] = []
        for event in self._events:
            if not 0.0 <= event.time < length:
                dropped.append(event)
                continue
            if event.duration is None:
                kept.append(event)
                continue
            heard = min(float(event.duration), length - float(event.time))
            kept.append(replace(event, duration=max(0.0, heard)))
        return kept, dropped

    def _mix_command(
        self,
        ffmpeg: Path,
        temporary: Path,
        output: Path,
        spans: list[MusicSpan],
        events: list[SoundEvent],
        length: float,
    ) -> list[str]:
        """The FFmpeg command that puts the recording together.

        The picture is copied; the sound is built.  The sound is the
        music, the rune sounds, the cinematic's soundtrack, or any of
        them together.

        The music may be in more than one piece.  A cinematic fades it
        out, stops it, and puts it back, and each piece is an input of
        its own so that it can be delayed to where it belongs and
        faded at its ends.
        """
        command = [
            str(ffmpeg),
            "-hide_banner",
            "-loglevel", "error",
            "-y",
            "-i", str(temporary),
        ]

        branches: list[str] = []
        mixed_in: list[str] = []
        number = 1

        for index, span in enumerate(spans):
            # Each piece of music is an input of its own, taken from
            # where it was in the track and for as long as it lasted.
            command += [
                "-ss", f"{span.source_start:.3f}",
                "-t", f"{span.length():.3f}",
                "-i", str(span.source),
            ]
            # The music joins the recording where it really began: the
            # frames before it are the silence that came first, and the
            # sound is delayed by exactly those frames.
            #
            # The delay is a filter rather than a timestamp offset,
            # because the delay has to be *in* the samples: a stream
            # that simply starts later is a stream that a player may
            # trim away. The audio is made stereo first, because
            # ``adelay`` takes one delay per channel and an older
            # FFmpeg has no way of saying "all of them" - a one-entry
            # list would delay the left channel and leave the right
            # where it was.
            delay_ms = int(round(span.start * 1000.0))
            branches.append(
                f"[{number}:a]aformat=channel_layouts=stereo"
                f"{self._fades(span)},"
                f"adelay={delay_ms}|{delay_ms}{self._pad(length)}[m{index}]"
            )
            mixed_in.append(f"[m{index}]")
            number += 1

        if events:
            if len(events) > MAX_EVENTS:
                # Too many sounds for FFmpeg to be given an input
                # each.  They are mixed into one file here instead,
                # so that none of them is left out of the recording.
                mixed = self._mix_events(events, length)
                if mixed is None:
                    raise RecordingError(
                        "The rune sounds could not be mixed into the "
                        "recording."
                    )
                command += ["-i", str(mixed)]
                branches.append(
                    f"[{number}:a]aformat=channel_layouts=stereo"
                    f"{self._pad(length)}[e]"
                )
                mixed_in.append("[e]")
            else:
                for index, event in enumerate(events):
                    path = self._event_file(event)
                    if path is None:
                        logger.warning(
                            "The sound %r is not there to be mixed in",
                            event.name,
                        )
                        continue
                    delay_ms = int(round(event.time * 1000.0))
                    branches.append(
                        f"[{number}:a]aformat=channel_layouts=stereo,"
                        f"adelay={delay_ms}|{delay_ms},"
                        f"volume={event.volume:.4f}{self._pad(length)}[e{index}]"
                    )
                    mixed_in.append(f"[e{index}]")
                    if event.duration is not None:
                        # The sound was cut short: only the part that
                        # was heard goes in.
                        command += ["-t", f"{event.duration:.3f}"]
                    command += ["-i", str(path)]
                    number += 1

        if not mixed_in:
            # There is no sound at all: the file has no sound track.
            command += [
                "-c:v", "copy",
                "-an",
                "-movflags", "+faststart",
                str(output),
            ]
            return command

        # The mixer divides by the number of things it is mixing, so
        # the result is multiplied back up: the music keeps the level
        # it had, and the sounds keep theirs.
        #
        # Every branch is padded to the length of the picture, so every
        # one of them is playing for the whole of it - the silence
        # between the pieces of music is silence *in* a branch, and
        # not a branch that has stopped.  That is what makes the
        # division the same for the whole recording.
        #
        # The limiter is only there for the peaks: two taps together
        # can be louder than one, and the file must not fall apart
        # when they are.  It does not turn anything down that is
        # within range.
        count = len(mixed_in)
        parts = list(branches)
        parts.append(
            "".join(mixed_in)
            + f"amix=inputs={count}:duration=longest:dropout_transition=0,"
            f"volume={count},alimiter=limit=0.95:level=disabled,"
            f"atrim=0:{length:.3f},asetpts=N/SR/TB[a]"
        )
        graph = ";".join(parts)
        command += [
            "-filter_complex", graph,
            "-map", "0:v:0",
            "-map", "[a]",
            "-c:v", "copy",
            "-c:a", "aac",
            "-b:a", "192k",
            "-ac", "2",
            "-movflags", "+faststart",
            str(output),
        ]
        logger.debug("The FFmpeg command is: %s", " ".join(command))
        return command

    @staticmethod
    def _fades(span: MusicSpan) -> str:
        """The fades at the ends of a piece of music.

        The fade is in the samples and not in the level of the branch,
        so that it happens at the right moment *in the piece of
        music* - the source is cut with ``-ss`` before it is read, so
        the piece of music starts at zero and the fade's start is
        counted from there.

        The curve is a raised cosine, which is within a hundredth of
        the smoothstep the cinematic fades the music with: the two
        are the same shape to the ear.
        """
        out = ""
        if span.fade_in > 0.0:
            out += f",afade=t=in:st=0:d={span.fade_in:.3f}:curve=hsin"
        if span.fade_out > 0.0:
            start = max(0.0, span.length() - span.fade_out)
            out += (
                f",afade=t=out:st={start:.3f}:d={span.fade_out:.3f}"
                ":curve=hsin"
            )
        return out

    @staticmethod
    def _pad(length: float) -> str:
        """Pad a branch to the length of the picture, and cut it there.

        Every branch has to be as long as the picture.  If one of them
        runs out early the mixer renormalises, and the music swells
        up at that moment - which is exactly the sort of thing a
        recording must not do.
        """
        return f",apad,atrim=0:{length:.3f},asetpts=N/SR/TB"

    @staticmethod
    def _event_file(event: SoundEvent) -> Optional[Path]:
        """The file a sound is in."""
        from . import rune_sounds

        return rune_sounds.sample_file(event.name)

    def _mix_events(
        self, events: list[SoundEvent], length: float
    ) -> Optional[Path]:
        """Mix the sounds into one file, when there are too many for FFmpeg."""
        from . import rune_sounds

        mixed = rune_sounds.mix_events(
            [
                (event.name, event.time, event.volume, event.duration)
                if event.duration is not None
                else (event.name, event.time, event.volume)
                for event in events
            ],
            length,
        )
        self._mixed = mixed
        return mixed

    def cancel(self) -> None:
        """Give up on the recording and throw away what was made."""
        self._recording = False
        writer = self._writer
        self._writer = None
        if writer is not None:
            self._frames.close()
            writer.join(timeout=5.0)
        process = self._process
        self._process = None
        if process is not None:
            try:
                if process.stdin is not None:
                    process.stdin.close()
            except OSError:
                pass
            process.kill()
            try:
                process.wait(timeout=5.0)
            except subprocess.TimeoutExpired:  # pragma: no cover - defensive
                pass
        self._clean_up()

    def _clean_up(self) -> None:
        """Remove the temporary files, whatever happened."""
        temporary = self._temporary
        self._temporary = None
        if temporary is not None:
            try:
                temporary.unlink()
            except OSError:
                pass
        mixed = self._mixed
        self._mixed = None
        if mixed is not None:
            try:
                mixed.unlink()
            except OSError:
                pass

    # ---- Watching the playback -------------------------------------------

    def playback_broke(self) -> Optional[str]:
        """Why the recording cannot continue, if it cannot.

        A recording of a track that has been seeked, paused, changed or
        stopped would have sound that does not match its picture, so the
        recording ends instead.
        """
        if not self._recording:
            return None
        if self._broken:
            return self._broken
        if self._engine.playback_state() != "playing":
            if self._playing and not self._paused:
                return "the music stopped"
            # The music has not started yet, or a cinematic has
            # stopped it on purpose: neither is a broken recording.
            return None
        # A different track is a different piece of music: the part
        # that would be cut out of it would be the wrong part.  A
        # track change usually moves the position and is caught as a
        # seek, but it need not, and the sound is worth more here
        # than the picture is.
        track = self._engine.current_track()
        path = Path(track.path) if track is not None else None
        if path != self._track_path:
            return "the track changed"
        rate = getattr(self._engine.player(), "playbackRate", lambda: 1.0)()
        if abs(float(rate) - 1.0) > 0.01:
            return "the playback speed changed"
        # An encoder that has fallen this far behind cannot catch up,
        # and a recording whose picture is seconds behind its music is
        # worse than no recording.
        if self._frames.pending() / FRAME_RATE > MAX_LAG_SECONDS:
            return "the encoder could not keep up"
        if self.elapsed() >= MAX_SECONDS:
            return "the recording reached its maximum length"
        return None


def default_output_path(folder: Optional[Path] = None) -> Path:
    """Where a recording is saved.

    The user's Videos folder, and a name that will not collide with a
    recording made a moment ago.
    """
    if folder is None:
        where = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.MoviesLocation
        )
        folder = Path(where) if where else Path.home()
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    candidate = root / f"oldskul-demo-{stamp}.mp4"
    number = 2
    while candidate.exists():
        candidate = root / f"oldskul-demo-{stamp}-{number}.mp4"
        number += 1
    return candidate


class RecordingIndicator(QWidget):
    """A small label beside the skull: it is recording, and for how long.

    It is a window of its own, so that it is never part of the
    recording - the recording is the skull, and only the skull.
    """

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setFixedSize(132, 34)
        self._elapsed = 0.0

    def set_elapsed(self, seconds: float) -> None:
        """Show how long the recording has been running."""
        self._elapsed = max(0.0, float(seconds))
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt API)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)
        painter.setBrush(QColor(0, 0, 0, 190))
        painter.setPen(QColor(0xE0, 0x40, 0x40))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 8, 8)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(0xE0, 0x40, 0x40))
        painter.drawEllipse(10, 12, 10, 10)
        painter.setPen(QColor(240, 240, 240))
        painter.drawText(
            self.rect().adjusted(28, 0, 0, 0),
            Qt.AlignVCenter | Qt.AlignLeft,
            f"REC {int(self._elapsed) // 60}:{int(self._elapsed) % 60:02d}",
        )
        painter.end()
