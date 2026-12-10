"""Remembering the session: what was playing, and where it got to.

The player writes down what it was doing - the queue, the modes, the
volume - and, when it is closed, what it was playing and how far into
the track the music had got.  This module is the small part of that
which has to get the *track* right: which row of the queue was playing,
and where in it the music was.

Two things make that harder than it looks:

* the same file can be in the queue more than once, so the path alone
  does not say which copy was playing; and
* the file may have gone - moved, renamed, deleted - and the queue is
  restored from the paths that are still there.

So the track is identified by its path, with its row used to pick
between the copies of it and to fall back on when there is no path to
go by.

The writer at the end of this module is what keeps the settings file
up to date: it writes the session out after a change, writes the place
in the music down now and then while the music plays, and writes it
out once more on the way out.  It is all done on the GUI thread, so
there is only ever one writer and no two of them can be halfway
through the file at once.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, NamedTuple, Optional

from PySide6.QtCore import QObject, QTimer

from oldskul.audio.player import Track
from oldskul.playlist.model import Playlist

logger = logging.getLogger(__name__)


class SavedTrack(NamedTuple):
    """Where the track that was playing is to be found.

    ``row`` is the row of the queue, or -1 when the track is not in
    the queue at all.  ``by_path`` says whether it was found by its
    path: only then is it certainly the same file, and only then is the
    saved position any use.
    """

    row: int
    by_path: bool


def find_saved_track(playlist: Playlist, path: str, index: int) -> SavedTrack:
    """Find the track that was playing in the queue.

    The path says which file it was.  The row says which copy of it,
    when the queue holds the same file twice - and it is the only
    thing there is to go by when there is no path.

    A path that is not in the queue any more means the file has been
    taken out of it, or has gone from under the player.  If it is still
    on disk it can still be played; if it is not, there is nothing to
    go back to, and the player comes up with the queue as it was.

    The row is deliberately *not* used when the path is known but has
    gone: the queue is rebuilt from the paths that still exist, so the
    row it held may well be a different track by now.
    """
    if path:
        matches = [
            row for row, track in enumerate(playlist) if str(track.path) == path
        ]
        if matches:
            # The same file twice: the row says which copy it was.
            if index in matches:
                return SavedTrack(index, True)
            return SavedTrack(matches[0], True)
        if Path(path).is_file():
            # Still on disk, just not in the queue any more.
            return SavedTrack(-1, True)
        logger.info(
            "The track that was playing is not there any more: %s", path
        )
        return SavedTrack(-1, False)
    # No path to go by: the row is all there is.
    if 0 <= index < len(playlist):
        return SavedTrack(index, False)
    return SavedTrack(-1, False)


def row_of(playlist: Playlist, path: str, preferred: int = -1) -> int:
    """Which row of the queue holds the file at ``path``.

    ``preferred`` is the row the track is most likely at - the queue's
    own cursor, or the row it was saved at - and is preferred when it
    holds the file in question.  Otherwise the first row that does is
    used, which is what makes the answer the same every time.
    """
    matches = [
        row for row, track in enumerate(playlist) if str(track.path) == path
    ]
    if not matches:
        return -1
    if preferred in matches:
        return preferred
    return matches[0]


def capture_session(engine, playlist: Playlist, settings) -> None:
    """Write down what is playing, and where in it the music is."""
    track = engine.current_track()
    if track is None:
        settings.current_track_path = ""
        settings.current_track_index = -1
        settings.playback_position = 0.0
        return

    path = str(track.path)
    settings.current_track_path = path
    # The queue's own cursor is the best guess at which copy of the
    # file was playing; the row it was saved at is the next best.
    settings.current_track_index = row_of(
        playlist, path, preferred=playlist.current_index
    )
    try:
        position = float(engine.position())
    except Exception:  # pragma: no cover - the engine always has one
        position = 0.0
    settings.playback_position = max(0.0, position)


def restore_current_track(
    engine, playlist: Playlist, settings
) -> Optional[Track]:
    """Put the track that was playing back on the player.

    The track is loaded but *not* started: the player comes up paused,
    ready to resume, and the music begins again only when the user
    says so.  The queue's cursor is moved onto the track, so that the
    list shows what is loaded.

    Returns the track, or ``None`` when there was nothing to go back
    to.  A file that has gone is not an error: the player simply comes
    up with the queue as it was, paused.
    """
    saved = find_saved_track(
        playlist, settings.current_track_path, settings.current_track_index
    )

    if saved.row >= 0:
        track = playlist.tracks[saved.row]
        try:
            # ``set_current`` rather than moving the cursor by hand:
            # it also tells the shuffle that this track has been
            # played, so that pressing Next does not hand the user the
            # track they were just listening to.
            playlist.set_current(saved.row)
        except IndexError:  # pragma: no cover - the row was just checked
            return None
        if not engine.load(track.path):
            return None
        if saved.by_path:
            _seek_to(engine, settings.playback_position)
        return track

    path = settings.current_track_path
    if path and Path(path).is_file():
        # The track was playing but is not in the queue any more.  It
        # can still be loaded, though nothing is highlighted.
        if not engine.load(Path(path)):
            return None
        _seek_to(engine, settings.playback_position)
        return engine.current_track()

    return None


def _seek_to(engine, position: float) -> None:
    """Move the playhead to where the music had got to.

    The seek is remembered by the engine if the media has not loaded
    yet, and carried out as soon as it is ready - so the position is
    right whether the track was loaded a moment ago or a moment from
    now.
    """
    try:
        target = max(0.0, float(position))
    except (TypeError, ValueError):
        return
    if target <= 0.0:
        return
    engine.seek(target)


class SessionWriter(QObject):
    """Keeps the settings file up to date.

    Three things are written:

    * the session, after a change - debounced, so that dragging a
      slider writes the file once rather than on every frame;
    * the place in the music, now and then while the music plays, so
      that a player that is killed rather than closed comes back to
      roughly where it was; and
    * the whole of it, on the way out.

    Everything is written on the GUI thread, so there is only ever one
    writer and the file is never half-replaced.
    """

    #: How long after a change the session is written out.
    DEBOUNCE_MS = 500

    #: How often the place in the music is written down while it plays.
    CHECKPOINT_MS = 5000

    #: The smallest move in the music worth writing down.
    CHECKPOINT_EPSILON = 1.0

    def __init__(
        self,
        write: Callable[[], None],
        checkpoint: Optional[Callable[[], None]] = None,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._write = write
        self._checkpoint = checkpoint

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(self.DEBOUNCE_MS)
        self._debounce.timeout.connect(self._on_debounce)

        self._ticker = QTimer(self)
        self._ticker.setInterval(self.CHECKPOINT_MS)
        self._ticker.timeout.connect(self._on_tick)

    # ---- Public API ----------------------------------------------------

    def notify(self) -> None:
        """Something worth remembering has changed."""
        self._debounce.start()

    def start(self) -> None:
        """Start writing the place in the music down."""
        self._ticker.start()

    def stop(self) -> None:
        """Stop writing the place in the music down.

        The debounced write is left alone: a change that has not been
        written out yet still wants to be.
        """
        self._ticker.stop()

    def flush(self) -> None:
        """Write the session out now, and stop writing it out again."""
        self._debounce.stop()
        self._ticker.stop()
        self._write()

    # ---- Internal ------------------------------------------------------

    def _on_debounce(self) -> None:
        """The changes have settled; write them out."""
        self._write()

    def _on_tick(self) -> None:
        """The music has moved on; write down where it is."""
        if self._checkpoint is not None:
            self._checkpoint()
