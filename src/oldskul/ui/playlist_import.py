"""Bringing files and folders into the playlist.

Both presentations use this: the conventional window's playlist dock
and the Skull Relic's floating playlist window.  The dialogs, the scan
and the counting are here, so that the two do the same thing in the
same way.

**A folder is scanned recursively.**  The scan runs away from the GUI
thread, because reading the metadata of a thousand files takes a
second or two and the window must not stop dead while it happens.

**The tracks go into the collection that is being shown** - the queue
in front of the player, or one of the user's own playlists.  Never the
favourites: those are marks put on tracks, not a list that things can
be added to.  Which collection it is is decided when the import is
*started*, so that the tracks land where the user was looking when
they asked for them, whatever they do to the list while the scan runs.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QFileDialog, QWidget

from oldskul.audio.player import AudioEngine
from oldskul.collections.paths import normalize_path
from oldskul.playlist.model import Playlist

from .collections import (
    KIND_FAVORITES,
    KIND_NOW_PLAYING,
    NOW_PLAYING,
    CollectionRef,
)
from .playlist_scan import FolderScanner

logger = logging.getLogger(__name__)

#: What the file dialog offers.
AUDIO_FILTER = "Audio files (*.mp3 *.wav *.flac);;MP3 (*.mp3);;All files (*)"

#: What the importer is being asked to do.
IMPORT_FILES = "files"
IMPORT_FOLDER = "folder"


class PlaylistImporter(QObject):
    """Adds files and folders to the collection being shown.

    Parameters
    ----------
    queue
        The queue in front of the player.  It is where the tracks go
        when the collection being shown is *Now Playing*.
    engine
        The audio engine.  It is used to start the music when the
        queue has just been given something to play and nothing was
        playing.
    actions
        The collection commands, when the player has any collections.
        Without them there is only the queue.
    parent
        The window the dialogs belong to.
    last_directory
        The folder the file dialogs open in.
    """

    #: How many tracks were added.
    added = Signal(int)

    #: The scan is over, whether or not anything was found.
    scanned = Signal()

    #: Something for the user to be told.
    message = Signal(str)

    #: The scan could not be done.
    failed = Signal(str)

    def __init__(
        self,
        queue: Playlist,
        engine: Optional[AudioEngine] = None,
        parent: Optional[QWidget] = None,
        actions=None,
        last_directory: str = "",
    ) -> None:
        super().__init__(parent)
        self._queue = queue
        self._engine = engine
        self._parent = parent
        self._actions = actions
        self._last_directory = str(last_directory or "")
        self._scanner = FolderScanner(self)
        self._scanner.finished.connect(self.add_scanned_tracks)
        self._scanner.failed.connect(self._on_failed)
        # The collection the tracks are going into.  It is settled when
        # the import is started, so that the user's answer to "where
        # should these go?" is the one they gave.
        self._target: Optional[CollectionRef] = None

    # ---- The folder the dialogs open in ----------------------------------

    @property
    def last_directory(self) -> str:
        """The folder the last file was chosen from."""
        return self._last_directory

    def set_last_directory(self, path) -> None:
        """Choose the folder the dialogs open in."""
        self._last_directory = str(path or "")

    def _remember(self, path) -> None:
        """Note the folder a file was chosen from."""
        self._last_directory = str(Path(path).parent)

    # ---- Choosing what to import -----------------------------------------

    def choose_files(self) -> None:
        """Ask for files, and import them."""
        paths, _ = QFileDialog.getOpenFileNames(
            self._parent,
            "Add files",
            self._last_directory,
            AUDIO_FILTER,
        )
        if not paths:
            return
        self._remember(paths[0])
        self.import_paths([Path(path) for path in paths])

    def choose_folder(self) -> None:
        """Ask for a folder, and import what is in it."""
        path = QFileDialog.getExistingDirectory(
            self._parent, "Add folder", self._last_directory
        )
        if not path:
            return
        self._last_directory = path
        self.import_paths([Path(path)])

    # ---- Importing --------------------------------------------------------

    def import_paths(self, paths) -> None:
        """Scan the given files and folders, and add what is found.

        A folder is scanned recursively.  The tracks go into the
        collection that is being shown now.
        """
        paths = [Path(path) for path in paths if path]
        if not paths:
            return
        target = self._current_target()
        if target is None:
            self.message.emit(
                "The favorites are marks on tracks, not a list - "
                "open a playlist to add to it"
            )
            return
        self._target = target
        self._scanner.scan(paths, recursive=True)
        self.message.emit("Scanning %d item(s)…" % len(paths))

    def cancel(self) -> None:
        """Give up on a scan that is running."""
        self._scanner.cancel()

    def is_running(self) -> bool:
        """Whether a scan is running."""
        return self._scanner.is_running()

    # ---- Internal ---------------------------------------------------------

    def _current_target(self) -> Optional[CollectionRef]:
        """The collection the tracks should go into.

        ``None`` when there is nowhere they can go - which is the case
        when the favourites are being shown.
        """
        if self._actions is None:
            # No collections: the queue is all there is.
            return CollectionRef(NOW_PLAYING, "Now Playing", KIND_NOW_PLAYING)
        ref = self._actions.browser.current()
        if ref.kind == KIND_FAVORITES:
            return None
        return ref

    def _add(self, ref: CollectionRef, tracks) -> int:
        """Put the tracks into the collection.  Says how many went in."""
        tracks = list(tracks)
        if not tracks:
            return 0
        if self._actions is not None:
            return self._actions.add_tracks_to(ref, tracks)
        self._queue.extend(tracks)
        return len(tracks)

    def add_scanned_tracks(self, tracks) -> None:
        """Add the tracks a scan found.

        This is where the scan ends and the tracks go in.  They go into
        the collection the import was started for, or - when there was
        no import - into the collection being shown now.  It is public
        so that it can be used - and tested - on its own.
        """
        ref = self._target or self._current_target()
        self._target = None
        if ref is None:
            self.message.emit(
                "The favorites are marks on tracks, not a list - "
                "open a playlist to add to it"
            )
            self.scanned.emit()
            return
        tracks = list(tracks)
        if not tracks:
            self.message.emit("No audio files found")
            self.scanned.emit()
            return

        # How many of these were already in the queue.  The queue may
        # hold the same file twice - that is a queue - but a folder
        # that is added twice by accident is worth saying so about.
        already = self._already_present(tracks) if ref.kind == KIND_NOW_PLAYING else 0

        added = self._add(ref, tracks)
        if ref.kind == KIND_NOW_PLAYING:
            self._start_if_idle()

        message = "Added %d item(s) to %s" % (added, ref.name)
        if already:
            message += "; %d were already in it" % already
        elif added < len(tracks):
            # A saved playlist holds each file once, so the ones that
            # were already in it were not added again.
            message += "; %d were already in it" % (len(tracks) - added)
        self.message.emit(message)
        self.added.emit(added)
        self.scanned.emit()
        logger.info("%s", message)

    def _already_present(self, tracks) -> int:
        """How many of these files are already in the queue."""
        if self._actions is not None:
            return self._actions.count_present(tracks)
        present = {normalize_path(track.path) for track in self._queue}
        return sum(
            1
            for track in tracks
            if normalize_path(track.path) in present
        )

    def _on_failed(self, message: str) -> None:
        """The scan could not be done."""
        self._target = None
        self.failed.emit(message)
        self.scanned.emit()

    def _start_if_idle(self) -> None:
        """Start the music when the queue has just been given something.

        A player that has been given a queue and is playing nothing is
        a player that is waiting to be told what to do.  This is the
        one case where it is told without being asked.
        """
        engine = self._engine
        if engine is None:
            return
        if engine.current_track() is not None:
            return
        first = self._queue.current_track()
        if first is None:
            return
        engine.load(first.path)
        engine.play()
