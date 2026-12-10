"""The player's place in the Windows media controls.

Windows has a transport layer of its own: the System Media Transport
Controls (SMTC).  An app that joins it can show what it is playing in
the media flyout, and Windows will ask it to play, pause, skip and so
on.

This module is the seam.  Everything Windows-specific lives behind a
small protocol - :class:`MediaBackend` - so that the behaviour can be
tested anywhere, without Windows and without a desktop.

The Windows implementation is in :mod:`oldskul.winrt_backend`, and is
only imported when a session is actually wanted.  Nothing here imports
a Windows package, so this module loads on any platform, and
:func:`create_media_integration` returns ``None`` rather than failing
when Windows is not there.

Two rules the backend must keep:

* **The session is a window, not a player.**  The ``MediaPlayer`` that
  owns it is never given a source, so it opens no audio device and
  cannot compete with Qt for the sound card.  Qt Multimedia remains the
  only thing that plays music.
* **Commands are marshalled.**  Windows calls back on a thread of its
  choosing, so a command is handed to Qt as a signal and delivered on
  the GUI thread, rather than being acted on where it arrived.
"""

from __future__ import annotations

import logging
import sys
import time
from typing import Callable, Optional, Protocol

from PySide6.QtCore import QObject, Qt, Signal

logger = logging.getLogger(__name__)

#: The commands Windows can ask for.
PLAY = "play"
PAUSE = "pause"
PLAY_PAUSE = "play_pause"
NEXT = "next"
PREVIOUS = "previous"
STOP = "stop"
SEEK = "seek"

#: How often the position is published, in seconds.
#:
#: Windows does not need it at the rate the playhead moves, and a
#: session that tells Windows where it is thirty times a second is a
#: session that keeps the shell awake.
POSITION_INTERVAL_SECONDS = 1.0

#: How long two identical commands from *different* sources are treated
#: as one, in seconds.
#:
#: A media key can reach the player twice: once as a Windows media
#: command, and once as a key event for the window that has the focus.
#: Both would do the same thing, so the second is dropped.  Two
#: commands from the *same* source are two commands - a user pressing
#: Next twice means two tracks.
DUPLICATE_WINDOW_SECONDS = 0.35

#: Where a command came from.
SOURCE_WINDOWS = "windows"
SOURCE_KEYBOARD = "keyboard"


class MediaBackend(Protocol):
    """What the integration needs from a Windows media session."""

    def set_now_playing(self, title: str, artist: str, album: str) -> None:
        """Publish what is playing."""

    def set_state(self, state: str) -> None:
        """Publish whether the music is playing, paused or stopped."""

    def set_position(self, seconds: float, duration: float) -> None:
        """Publish where the playhead is, and how long the track is."""

    def set_enabled(self, enabled: bool) -> None:
        """Show the session, or take it off the screen."""

    def set_command_handler(
        self, handler: Callable[[str], None]
    ) -> None:
        """Ask for commands to be handed to ``handler``."""

    def set_seek_handler(
        self, handler: Callable[[float], None]
    ) -> None:
        """Ask for seek requests to be handed to ``handler``."""

    def close(self) -> None:
        """Release the session."""


class MediaIntegration(QObject):
    """Publishes what is playing, and asks for commands.

    The backend does the talking to Windows; this object decides what
    is worth saying, when, and what to do with what comes back.

    The public signals are the commands.  The host connects them to its
    own transport methods, in the same way it connects the tray's.
    """

    #: Windows asked for the music to start.
    play_requested = Signal()

    #: Windows asked for the music to stop.
    pause_requested = Signal()

    #: Windows asked for the music to be toggled.
    play_pause_requested = Signal()

    #: Windows asked for the next track.
    next_requested = Signal()

    #: Windows asked for the track before this one.
    previous_requested = Signal()

    #: Windows asked for the music to stop entirely.
    stop_requested = Signal()

    #: Windows asked for the playhead to be moved, to this many seconds.
    seek_requested = Signal(float)

    #: A command arrived.  Emitted by the backend, on whatever thread
    #: Windows called us on; delivered on the GUI thread.
    _command_arrived = Signal(str, str)

    #: A seek was asked for.  Emitted by the backend; delivered on the
    #: GUI thread.
    _seek_arrived = Signal(float)

    def __init__(
        self,
        backend: MediaBackend,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._backend = backend
        self._duration = 0.0
        self._last_position_at = 0.0
        self._last_command = ""
        self._last_command_source = ""
        self._last_command_at = 0.0

        # Queued, so that a command that arrives on a thread of
        # Windows' choosing is acted on in the GUI thread - where the
        # engine and the windows live.
        self._command_arrived.connect(
            self._on_command, Qt.ConnectionType.QueuedConnection
        )
        self._seek_arrived.connect(
            self._on_seek, Qt.ConnectionType.QueuedConnection
        )

        backend.set_command_handler(self._command_from_windows)
        backend.set_seek_handler(self._seek_from_windows)

    # ---- What is playing -------------------------------------------------

    def publish_track(self, track) -> None:
        """Publish the track that has been loaded."""
        title = getattr(track, "title", "") or ""
        artist = getattr(track, "artist", "") or ""
        album = getattr(track, "album", "") or ""
        self._backend.set_now_playing(title, artist, album)
        # The new track starts at the beginning, so the position is
        # worth saying straight away rather than a second from now.
        self._last_position_at = 0.0

    def publish_duration(self, duration: float) -> None:
        """Publish how long the track is."""
        self._duration = max(0.0, float(duration))

    def publish_state(self, state: str) -> None:
        """Publish whether the music is playing, paused or stopped."""
        self._backend.set_state(state)

    def publish_position(self, seconds: float) -> None:
        """Publish where the playhead is.

        About once a second: often enough for the flyout to look alive,
        not so often that the shell is kept busy.
        """
        now = time.monotonic()
        if now - self._last_position_at < POSITION_INTERVAL_SECONDS:
            return
        self._last_position_at = now
        self._backend.set_position(max(0.0, float(seconds)), self._duration)

    # ---- What Windows asks for -------------------------------------------

    def _command_from_windows(self, command: str) -> None:
        """A command from Windows, on whatever thread it arrived on."""
        self._command_arrived.emit(command, SOURCE_WINDOWS)

    def _seek_from_windows(self, seconds: float) -> None:
        """A seek request from Windows, on whatever thread it arrived on."""
        self._seek_arrived.emit(float(seconds))

    def deliver_command(
        self, command: str, source: str = SOURCE_KEYBOARD
    ) -> None:
        """A command from somewhere other than Windows.

        A media key can reach the player twice - once as a Windows
        media command and once as a key event for the focused window.
        This is how the second one is offered, so that the two can be
        recognised as the same request.
        """
        self._command_arrived.emit(command, source)

    def _on_command(self, command: str, source: str) -> None:
        """A command, now on the GUI thread."""
        now = time.monotonic()
        if (
            command == self._last_command
            and source != self._last_command_source
            and now - self._last_command_at < DUPLICATE_WINDOW_SECONDS
        ):
            logger.info(
                "Ignoring a second %r command: %s and %s both asked",
                command,
                self._last_command_source,
                source,
            )
            return
        self._last_command = command
        self._last_command_source = source
        self._last_command_at = now

        if command == PLAY:
            self.play_requested.emit()
        elif command == PAUSE:
            self.pause_requested.emit()
        elif command == PLAY_PAUSE:
            self.play_pause_requested.emit()
        elif command == NEXT:
            self.next_requested.emit()
        elif command == PREVIOUS:
            self.previous_requested.emit()
        elif command == STOP:
            self.stop_requested.emit()

    def _on_seek(self, seconds: float) -> None:
        """A seek request, now on the GUI thread."""
        self.seek_requested.emit(max(0.0, float(seconds)))

    # ---- The end ---------------------------------------------------------

    def close(self) -> None:
        """Take the session off the screen and let it go."""
        try:
            self._backend.set_enabled(False)
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Could not take the media session down: %s", exc)
        try:
            self._backend.close()
        except Exception as exc:  # pragma: no cover - defensive
            logger.warning("Could not release the media session: %s", exc)


def create_media_integration(
    parent: Optional[QObject] = None,
) -> Optional[MediaIntegration]:
    """The Windows media integration, or ``None`` if there is not one.

    A missing package, a Windows that is too old, a session Windows
    will not give us - none of them are errors.  The player simply
    carries on without joining the media controls.
    """
    if sys.platform != "win32":
        return None
    try:
        from .winrt_backend import WinRtMediaBackend
    except Exception as exc:
        logger.info(
            "The Windows media integration is not available (%s); "
            "the player carries on without it",
            exc,
        )
        return None
    try:
        backend = WinRtMediaBackend()
    except Exception as exc:
        logger.warning(
            "Could not join the Windows media controls (%s); the player "
            "carries on without them",
            exc,
        )
        return None
    logger.info("Joined the Windows media controls")
    return MediaIntegration(backend, parent)
