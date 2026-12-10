"""Audio playback engine.

Wraps ``QMediaPlayer`` + ``QAudioOutput`` behind a small, signal-based API
so the UI layer does not depend on Qt Multimedia directly.

Signals (all in seconds / strings / Track objects, not Qt units):
    - ``position_changed(float)``  - current playhead, in seconds
    - ``duration_changed(float)``  - track length, in seconds
    - ``state_changed(str)``       - "playing" | "paused" | "stopped"
    - ``track_changed(object)``    - :class:`Track` or ``None``
    - ``error_occurred(str)``      - human-readable error message
    - ``playlist_exhausted()``     - emitted when :meth:`next_track`
      reaches the end of a playlist without loop mode
"""

from __future__ import annotations

import logging
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Iterator, Optional

from PySide6.QtCore import QObject, QUrl, Signal
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

from oldskul.audio import silent
from oldskul.audio.analyzer import AudioAnalyzer

if TYPE_CHECKING:  # avoid runtime import cycle (playlist imports track from here)
    from oldskul.playlist.model import Playlist

# The audio tag reader.  TinyTag is MIT licensed, pure Python, and
# reads the tags of every container the player opens; it is imported
# at module level so that the tests can stand in for it.
#
# It was Mutagen until Release 1: that library is GPL, and a copyleft
# library inside the shipped executable would make the whole of the
# player a GPL work.  TinyTag gives the same six fields - the title,
# the artist, the album, the length, the bitrate and the channel
# count - for every format the player plays.
try:
    from tinytag import TinyTag as _TinyTag
except ImportError:  # pragma: no cover - tinytag is a hard dep
    _TinyTag = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Track:
    """Lightweight metadata for the currently loaded track."""

    path: Path
    title: str = ""
    artist: str = ""
    album: str = ""
    duration: float = 0.0  # seconds
    bitrate: int = 0       # kbps
    channels: int = 0     # 1 = mono, 2 = stereo, 0 = unknown
    format: str = ""      # container/codec name, e.g. "MP3"

    @staticmethod
    def from_file(path: Path) -> "Track":
        """Best-effort metadata read using TinyTag.

        Falls back to the file stem as the title if tags are missing or the
        file is not a recognised audio container. Never raises.
        """
        path = Path(path)
        title = path.stem
        artist = ""
        album = ""
        duration = 0.0
        bitrate = 0
        channels = 0
        container = path.suffix.lstrip(".").upper()

        if _TinyTag is not None and container in ("MP3", "FLAC"):
            try:
                # TinyTag picks its reader by the file's extension and
                # falls back to the magic bytes, so a file that is
                # misnamed is still read.
                tag = _TinyTag.get(path)
                duration = float(tag.duration or 0.0)
                # TinyTag's bitrate is already in kbit/s.
                if tag.bitrate:
                    bitrate = int(tag.bitrate)
                channels = int(tag.channels or 0)
                if tag.title:
                    title = tag.title
                if tag.artist:
                    artist = tag.artist
                if tag.album:
                    album = tag.album
            except Exception as exc:
                logger.debug("Could not read the tags of %s: %s", path, exc)
                # Fall back to filename; keep duration/bitrate as 0.

        if not channels and container == "WAV":
            try:
                import wave

                with wave.open(str(path), "rb") as handle:
                    channels = int(handle.getnchannels() or 0)
                    rate = handle.getframerate() or 0
                    frames = handle.getnframes() or 0
                    if rate:
                        duration = float(frames) / float(rate)
            except Exception as exc:
                logger.debug("Could not read WAV metadata for %s: %s", path, exc)

        return Track(
            path=path, title=title, artist=artist, album=album,
            duration=duration, bitrate=bitrate, channels=channels,
            format=container,
        )


class AudioEngine(QObject):
    """Signal-based wrapper around ``QMediaPlayer``."""

    position_changed = Signal(float)
    duration_changed = Signal(float)
    state_changed = Signal(str)
    track_changed = Signal(object)  # Track | None
    error_occurred = Signal(str)
    playlist_exhausted = Signal()  # emitted by next_track at end of playlist
    #: Emitted when the player asks for something - "play", "pause",
    #: "stop", "next", "previous" - so that a cinematic can step aside.
    #:
    #: It is **not** emitted for the engine's own operations: a
    #: cinematic pauses and resumes the music itself, and it must not
    #: cancel itself when it does.  Anything done inside
    #: :meth:`internal` is the engine's own business.
    command_issued = Signal(str)

    DEFAULT_VOLUME = 80

    #: How many tracks the engine will try before it gives up on a
    #: queue that plays nothing.
    #:
    #: A file that cannot be decoded, or that has gone from under the
    #: player, must not stop the queue - but a queue of nothing but
    #: broken files must not spin for ever either. Every failure counts
    #: against this budget, and the budget is restored when a track
    #: really does play.
    MAX_SKIP_ATTEMPTS = 20

    def __init__(self, parent: Optional[QObject] = None) -> None:
        super().__init__(parent)

        self._player = QMediaPlayer(parent)
        self._audio = QAudioOutput(parent)
        self._player.setAudioOutput(self._audio)
        self._audio.setVolume(silent.volume(self.DEFAULT_VOLUME / 100.0))
        # The analysis of this player's audio.  There is one of them,
        # and it belongs to the engine: see :meth:`analyzer`.
        self._analyzer: Optional[AudioAnalyzer] = None

        self._current: Optional[Track] = None
        self._muted = False
        self._pre_mute_volume = self.DEFAULT_VOLUME / 100.0
        # A temporary gain on top of the listening level.  It is what a
        # cinematic fades the music with, and it never touches the
        # level the player chose.
        self._gain = 1.0
        # How deep the engine is inside one of its own operations.
        self._internal = 0
        # How many commands are nested inside one another.
        self._command_depth = 0
        self._playlist = None
        # A play asked for before the media was ready.
        self._play_pending = False
        # A seek asked for before the media was ready.
        self._seek_pending: Optional[float] = None
        # How many tracks have failed in a row.
        self._skips = 0
        # Set while the engine is moving on from a broken track, so
        # that the error it reports does not start another round of
        # skips.
        self._skipping = False

        # Qt position / duration are milliseconds; we emit seconds.
        self._player.positionChanged.connect(self._emit_position)
        self._player.durationChanged.connect(self._emit_duration)
        self._player.playbackStateChanged.connect(self._emit_state)
        self._player.mediaStatusChanged.connect(self._on_media_status)
        self._player.errorOccurred.connect(self._on_error)

    def set_playlist(self, playlist: Optional["Playlist"]) -> None:
        """Attach the playlist, so the engine can move on by itself.

        The engine does not *own* the playlist - the host keeps that,
        and the navigation methods still take it as an argument - but
        it needs a reference to advance when a track plays to its end.
        """
        self._playlist = playlist

    # ---- Loading ---------------------------------------------------------

    def load(self, path: Path) -> bool:
        """Load a file. Returns True on success, False on a missing path."""
        path = Path(path)
        if not path.is_file():
            self.error_occurred.emit(f"File not found: {path}")
            return False

        track = Track.from_file(path)
        url = QUrl.fromLocalFile(str(path.resolve()))
        # A new track has not been seeked in yet.
        self._seek_pending = None
        self._player.setSource(url)
        self._current = track
        self.track_changed.emit(track)
        logger.info("Loaded %s (%s, %.1fs, %d kbps)",
                    track.title, path.suffix, track.duration, track.bitrate)
        return True

    # ---- Transport -------------------------------------------------------

    def play(self) -> None:
        """Start (or request) playback.

        ``QMediaPlayer`` drops a play request for a source that has not
        finished loading, which is exactly the state a track is in
        straight after it is loaded. The request is therefore remembered
        and honoured as soon as the media is ready - see
        :meth:`_on_media_status`.
        """
        if self._player.source().isEmpty():
            return
        self._play_pending = True
        self._player.play()
        if self._media_is_ready():
            # The media is already there, so the request was taken
            # as-is.  Asking for ``LoadedMedia`` alone would miss a
            # track that is playing - which is ``BufferedMedia`` - and
            # leave the request pending for a status that will never
            # come.
            self._play_pending = False
        self._command("play")

    def pause(self) -> None:
        self._play_pending = False
        self._player.pause()
        self._command("pause")

    def stop(self) -> None:
        self._play_pending = False
        self._player.stop()
        self._command("stop")

    def clear_track(self) -> None:
        """Stop, and forget the track that was playing.

        Used when the track that is playing is taken out of the
        playlist: the player stops, and nothing is left pointing at a
        file that is no longer in the queue.
        """
        self.stop()
        self._current = None
        self.track_changed.emit(None)

    def toggle(self) -> None:
        if self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.pause()
        else:
            self.play()

    # ---- Playlist navigation -------------------------------------------

    def next_track(self, playlist: "Playlist") -> Optional[Track]:
        """Advance the playlist cursor and load the resolved track.

        Returns the resolved Track (now loaded) or ``None`` if the
        playlist is exhausted. On exhaustion, calls :meth:`stop` and
        emits :attr:`playlist_exhausted`.

        The engine stays engine-only here: the caller (typically
        ``MainWindow``) owns the :class:`Playlist` instance and passes
        it in. The engine does not retain a playlist reference.
        """
        with self._command_scope("next"):
            return self._advance(playlist)

    def _advance(self, playlist: "Playlist") -> Optional[Track]:
        """Advance the playlist without announcing it.

        A track that reaches its end advances by itself, and that is
        not the player asking for anything.
        """
        from oldskul.playlist.model import Playlist  # runtime import to dodge cycle

        if not isinstance(playlist, Playlist):
            raise TypeError("next_track requires a Playlist instance")
        if not playlist.tracks:
            return None

        attempts = 0
        while True:
            resolved = playlist.next_track()
            if resolved is None:
                self.stop()
                self.playlist_exhausted.emit()
                return None
            if self._load_and_play(resolved):
                return resolved
            attempts += 1
            self._skips += 1
            logger.warning(
                "Skipping %s: it could not be played", resolved.path
            )
            if self._skips >= self.MAX_SKIP_ATTEMPTS or attempts >= len(
                playlist.tracks
            ):
                logger.error(
                    "No playable track left after %d attempt(s)", attempts
                )
                self.stop()
                self.playlist_exhausted.emit()
                return None

    def previous_track(self, playlist: "Playlist") -> Optional[Track]:
        """Rewind the playlist cursor and load the resolved track.

        Returns the resolved Track or ``None`` if the cursor is already
        at the first item.
        """
        with self._command_scope("previous"):
            return self._rewind(playlist)

    def _rewind(self, playlist: "Playlist") -> Optional[Track]:
        """Rewind the playlist without announcing it."""
        from oldskul.playlist.model import Playlist  # runtime import to dodge cycle

        if not isinstance(playlist, Playlist):
            raise TypeError("previous_track requires a Playlist instance")
        if not playlist.tracks:
            return None

        attempts = 0
        while True:
            resolved = playlist.previous_track()
            if resolved is None:
                return None
            if self._load_and_play(resolved):
                return resolved
            attempts += 1
            self._skips += 1
            logger.warning(
                "Skipping %s: it could not be played", resolved.path
            )
            if self._skips >= self.MAX_SKIP_ATTEMPTS or attempts >= len(
                playlist.tracks
            ):
                logger.error(
                    "No playable track left after %d attempt(s)", attempts
                )
                self.stop()
                return None

    def seek(self, seconds: float) -> None:
        """Move the playhead.

        The seek is clamped to the track: past the end would run into
        the next one, and before the start is nothing. A seek that
        arrives before the media has loaded is remembered and carried
        out as soon as it is ready, so that the bar and the sound
        agree.

        A seek of a track that is *already* playing is the ordinary
        case - the user dragging the slider - and is carried out at
        once.  Only a seek of a track that is not there yet is
        remembered.
        """
        target = max(0.0, float(seconds))
        duration = self.duration()
        if duration > 0.0:
            # A hair short of the end: seeking exactly to the end
            # would run straight into the next track.
            target = min(target, max(0.0, duration - 0.05))
        if not self._media_is_ready():
            self._seek_pending = target
            return
        self._player.setPosition(int(target * 1000))

    def _media_is_ready(self, status=None) -> bool:
        """Whether the media is present, and can be seeked in.

        A track that is playing is ``BufferedMedia`` - not
        ``LoadedMedia``, which is only the moment before it.  Asking
        for ``LoadedMedia`` alone would mean that every seek of a
        playing track was treated as a seek of a track that was not
        there yet: remembered, and then never carried out.

        ``LoadingMedia`` and ``NoMedia`` are the states in which the
        media is not there yet, and a seek asked for in those is
        remembered instead.

        The statuses are looked up through ``QMediaPlayer`` as they are
        needed rather than kept in a constant, because that is the
        class the player is really using.
        """
        if status is None:
            status = self._player.mediaStatus()
        ready = {
            QMediaPlayer.MediaStatus.LoadedMedia,
            QMediaPlayer.MediaStatus.StalledMedia,
            QMediaPlayer.MediaStatus.BufferingMedia,
            QMediaPlayer.MediaStatus.BufferedMedia,
            QMediaPlayer.MediaStatus.EndOfMedia,
        }
        return status in ready

    # ---- Position / duration (seconds) -----------------------------------

    def position(self) -> float:
        return self._player.position() / 1000.0

    def duration(self) -> float:
        return self._player.duration() / 1000.0

    # ---- Volume / mute ---------------------------------------------------

    def set_volume(self, volume_0_100: int) -> None:
        v = max(0, min(100, int(volume_0_100))) / 100.0
        self._pre_mute_volume = v
        self._apply_output_volume()

    def volume(self) -> int:
        return int(round(self._audio.volume() * 100))

    def listening_level(self) -> int:
        """The level the player chose, 0 to 100.

        This is the level the *volume dial* shows and the level a
        volume key moves.  It is not the level coming out of the
        speakers: a cinematic that is fading the music out must not
        make the dial jump, and the mute must still show as a mute.
        """
        return int(round(self._pre_mute_volume * 100))

    def volume_setting(self) -> int:
        """The volume level to remember between sessions.

        The audio output's own volume is zero while the player is
        muted, so reading *that* would save silence as the player's
        volume - and the player would come up silent next time. This is
        the level the user chose, mute or no mute.
        """
        return int(round(self._pre_mute_volume * 100))

    def set_muted(self, muted: bool) -> None:
        self._muted = bool(muted)
        # ``_pre_mute_volume`` is kept in sync by ``set_volume`` (and the
        # constructor), so we always restore from it - never read from the
        # underlying audio output (which may have been muted already).
        self._apply_output_volume()

    def is_muted(self) -> bool:
        return self._muted

    # ---- The temporary gain -----------------------------------------------

    def set_gain(self, gain: float) -> None:
        """A temporary gain on top of the listening level.

        This is what a cinematic fades the music with.  It is a
        multiplier, not a level: the level the player chose is not
        touched, so nothing has to be put back afterwards and the
        volume dial does not move.
        """
        self._gain = max(0.0, min(1.0, float(gain)))
        self._apply_output_volume()

    def gain(self) -> float:
        """The temporary gain, from 0 (silent) to 1 (the whole level)."""
        return self._gain

    def _apply_output_volume(self) -> None:
        """Put the listening level, the mute and the gain on the output.

        The mute wins: a muted player stays silent whatever the gain
        is doing.
        """
        level = 0.0 if self._muted else self._pre_mute_volume
        self._audio.setVolume(silent.volume(level * self._gain))

    # ---- State -----------------------------------------------------------

    def player(self) -> QMediaPlayer:
        """The underlying ``QMediaPlayer``.

        Exposed so consumers can attach to the player's decoded audio
        stream - :class:`oldskul.audio.analyzer.AudioAnalyzer` registers a
        ``QAudioBufferOutput`` on it for the spectrum visualiser.
        """
        return self._player

    def analyzer(self) -> AudioAnalyzer:
        """The analysis of this player's audio.

        There is **one** analyser per player, and it belongs to the
        engine rather than to a window.  A ``QMediaPlayer`` has one
        audio buffer output and no more: a second analyser takes the
        tap on the decoded stream away from the first, and the one
        that is destroyed takes the player's tap away altogether.  That
        is what left the conventional interface's visualiser dead, and
        what left the relic's music lighting dead after a switch
        between the two presentations.

        Both presentations borrow this one.  It outlives whichever
        window is up, and each window connects to it and is
        disconnected when it is destroyed.
        """
        if self._analyzer is None:
            analyzer = AudioAnalyzer(self)
            analyzer.attach_player(self._player)
            self._analyzer = analyzer
        return self._analyzer

    def current_track(self) -> Optional[Track]:
        return self._current

    # ---- Internal helpers -------------------------------------------------

    @contextmanager
    def internal(self) -> Iterator[None]:
        """Mark what happens inside as the engine's own doing.

        A cinematic pauses the music and plays it again when it is
        finished.  Those are not the player asking for anything, and
        they must not be announced as such - or the cinematic would
        cancel itself.
        """
        self._internal += 1
        try:
            yield
        finally:
            self._internal -= 1

    @contextmanager
    def _command_scope(self, name: str) -> Iterator[None]:
        """Announce a command, and swallow the ones it causes.

        Changing track loads the track and plays it, and the play is
        part of the change rather than a separate request - so only the
        outermost command is announced.
        """
        self._command_depth += 1
        try:
            if self._command_depth == 1 and not self._internal:
                self.command_issued.emit(name)
            yield
        finally:
            self._command_depth -= 1

    def _command(self, name: str) -> None:
        """Announce a command, if it is one the player asked for."""
        if self._internal or self._command_depth:
            return
        self.command_issued.emit(name)

    def _load_and_play(self, track) -> bool:
        """Load a track and start it.

        False when the file could not be loaded at all - it has gone
        from under the player, or it is not there. The caller decides
        what to do about it.
        """
        if not self.load(track.path):
            return False
        self.play()
        return True

    # ---- Internal signal adapters ---------------------------------------

    def _emit_position(self, ms: int) -> None:
        self.position_changed.emit(ms / 1000.0)

    def _emit_duration(self, ms: int) -> None:
        self.duration_changed.emit(ms / 1000.0)

    def _emit_state(self, state: QMediaPlayer.PlaybackState) -> None:
        self.state_changed.emit(self._state_name(state))

    def _state_name(self, state) -> str:
        """A playback state as ``"playing"``, ``"paused"`` or ``"stopped"``."""
        if state == QMediaPlayer.PlaybackState.PlayingState:
            return "playing"
        if state == QMediaPlayer.PlaybackState.PausedState:
            return "paused"
        return "stopped"

    def playback_state(self) -> str:
        """The current state: ``"playing"``, ``"paused"`` or ``"stopped"``.

        A presentation can be created while a track is already loaded
        and playing - the player is switched between presentations at
        runtime - and by then the state signal has already fired. This
        lets a new presentation ask what the state is, rather than
        wait to be told.
        """
        return self._state_name(self._player.playbackState())

    def _on_media_status(self, status) -> None:
        """Honour a pending play and a pending seek, and move on when
        a track ends.

        ``LoadedMedia`` is when a play request that arrived too early
        can be carried out. ``EndOfMedia`` is the only status that
        means the track finished rather than failed, so it is the one
        that starts the next one.

        A seek that was asked for before the media was there is
        carried out as soon as the media *is* there - which is not
        only ``LoadedMedia``: the media may arrive as ``BufferedMedia``
        without ever passing through the other, and a seek left waiting
        for a status that does not come would never happen at all.
        """
        if status == QMediaPlayer.MediaStatus.LoadedMedia:
            # The media is ready, so the skip budget is restored: a
            # track that really plays is a sign that the queue is
            # healthy.
            self._skips = 0
            if self._play_pending:
                self._play_pending = False
                self._player.play()
        if self._seek_pending is not None and self._media_is_ready(status):
            pending, self._seek_pending = self._seek_pending, None
            # The media is ready now, so the length is known: a
            # position beyond the end of the track would be no
            # position at all.
            duration = self.duration()
            if duration > 0.0:
                pending = min(pending, max(0.0, duration - 0.05))
            self._player.setPosition(int(pending * 1000))
        if status != QMediaPlayer.MediaStatus.EndOfMedia:
            return
        playlist = self._playlist
        if playlist is None or not playlist.tracks:
            return
        logger.info("Track finished; advancing")
        # A track that ends advances by itself.  The player did not ask
        # for it, so it is not announced.
        self._advance(playlist)

    def _on_error(self, error: QMediaPlayer.Error, error_string: str = "") -> None:
        # Fall back to the enum name if Qt didn't give us a message.
        if not error_string:
            error_string = (
                f"Playback error ({error.name if hasattr(error, 'name') else error})"
            )
        logger.warning("QMediaPlayer error: %s", error_string)
        self.error_occurred.emit(error_string)

        # A file that cannot be decoded must not stop the queue. The
        # engine moves on to the next track - within a budget, so that
        # a queue of nothing but broken files ends rather than spins.
        if error in (QMediaPlayer.Error.NoError, QMediaPlayer.Error.NoMedia):
            return
        if self._skipping:
            return
        playlist = self._playlist
        if playlist is None or not playlist.tracks:
            return
        self._skips += 1
        if self._skips >= self.MAX_SKIP_ATTEMPTS:
            logger.error("Too many playback errors; stopping")
            self.stop()
            self.playlist_exhausted.emit()
            return
        self._skipping = True
        try:
            self.next_track(playlist)
        finally:
            self._skipping = False
