"""The things that can be done to the playlist.

Both presentations use these: the conventional window's playlist dock
and the Skull Relic's floating playlist window. A track can be removed
from either, and it behaves the same way in both.

The rules:

* **Removing the track that is playing stops the playback.** Nothing
  is left pointing at a file that is no longer in the queue, and the
  playlist's cursor is cleared, so nothing is highlighted either.
* **Removing other tracks keeps the playback.** The cursor moves with
  the tracks, so the track that is playing stays the track that is
  playing.
* **The shuffle history is forgotten** when the list changes: the
  tracks it points at have moved.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QWidget

from oldskul.audio.player import AudioEngine, Track
from oldskul.collections.favorites import FavoritesController
from oldskul.collections.paths import normalize_path, path_of, repeated_rows
from oldskul.playlist.model import Playlist


class PlaylistActions:
    """Removing, clearing and inspecting the tracks of a playlist."""

    def __init__(
        self,
        playlist: Playlist,
        engine: AudioEngine,
        parent: Optional[QWidget] = None,
        favorites: Optional[FavoritesController] = None,
    ) -> None:
        self._playlist = playlist
        self._engine = engine
        self._parent = parent
        # The favourites, when there are any.  They are the player's
        # own collection, shared by both presentations, so a track
        # marked here is marked in the Skull Relic too.
        self._favorites = favorites

    # ---- Removing --------------------------------------------------------

    def remove(self, rows) -> int:
        """Take the given rows out of the playlist.

        The rows are the playlist's own numbering, and they are taken
        out from the bottom up, so that the ones still to come keep
        their numbers. Returns how many were removed.
        """
        wanted = sorted({int(row) for row in rows}, reverse=True)
        if not wanted:
            return 0

        playing = self._engine.current_track()
        removed = 0
        stopped = False
        for row in wanted:
            if not (0 <= row < len(self._playlist)):
                continue
            track = self._playlist[row]
            self._playlist.remove_at(row)
            removed += 1
            if playing is not None and track.path == playing.path:
                # The track that was playing has gone. The player stops,
                # and the cursor is cleared: nothing points at a file
                # that is no longer in the queue.
                self._engine.clear_track()
                self._playlist.current_index = -1
                stopped = True
        if stopped:
            self._playlist.current_index = -1
        return removed

    def clear(self) -> int:
        """Empty the playlist. Returns how many tracks were in it."""
        count = len(self._playlist)
        if not count:
            return 0
        self._engine.clear_track()
        self._playlist.clear()
        return count

    # ---- Files that are already there -------------------------------------

    def count_present(self, paths) -> int:
        """How many of these files are already in the queue.

        The queue may hold the same file twice - that is a queue, and a
        queue may repeat itself - so adding a folder that is already in
        it does put it in twice.  This says how many were already
        there, so that the user is not left wondering why a song
        appears twice and no one knows why.
        """
        present = {normalize_path(track.path) for track in self._playlist}
        count = 0
        for path in paths:
            key = normalize_path(path_of(path))
            if key and key in present:
                count += 1
        return count

    def duplicate_rows(self) -> list:
        """The rows that hold a file the queue already holds.

        The first copy of each file is the one that is kept.
        """
        return repeated_rows(self._playlist)

    def remove_duplicates(self) -> int:
        """Take the repeated copies out of the queue.

        A file that is in the queue twice by accident is not what
        anyone meant.  The first copy of each file is kept.

        The track that is playing stays the track that is playing: the
        first copy of the file is still there, so the music carries on
        and the cursor follows it.

        Returns how many were taken out.
        """
        rows = self.duplicate_rows()
        if not rows:
            return 0
        playing = self._engine.current_track()
        for row in sorted(rows, reverse=True):
            self._playlist.remove_at(row)
        if playing is not None:
            for index, track in enumerate(self._playlist):
                if track.path == playing.path:
                    self._playlist.current_index = index
                    break
        return len(rows)

    def confirm_clear(self) -> bool:
        """Ask whether the playlist should be emptied.

        The answer is No unless the user says otherwise, and a playlist
        that is already empty is not worth a question.
        """
        count = len(self._playlist)
        if not count:
            return False
        answer = QMessageBox.question(
            self._parent,
            "Clear the playlist",
            f"Remove all {count} track(s) from the playlist?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        return answer == QMessageBox.Yes

    # ---- Looking at a track ----------------------------------------------

    def track(self, row: int) -> Optional[Track]:
        """The track at a row of the playlist, if there is one."""
        if not (0 <= row < len(self._playlist)):
            return None
        return self._playlist[row]

    # ---- The favourites ---------------------------------------------------

    @property
    def favorites(self) -> Optional[FavoritesController]:
        """The favourites, when there are any."""
        return self._favorites

    def is_favorite(self, row: int) -> bool:
        """Whether the track at a row is a favourite."""
        track = self.track(row)
        if track is None or self._favorites is None:
            return False
        return self._favorites.is_favorite(track.path)

    def toggle_favorite(self, row: int) -> bool:
        """Mark the track at a row as a favourite, or unmark it.

        Says whether it is a favourite afterwards.  Two rows that hold
        the same file share the marking, because the favourites are
        keyed on the file and not on the row.
        """
        track = self.track(row)
        if track is None or self._favorites is None:
            return False
        return self._favorites.toggle(
            track.path, track.title or track.path.stem, track.artist
        )

    def open_folder(self, row: int) -> bool:
        """Open the folder a track is in.

        The folder is opened in whatever the desktop uses for it -
        Explorer, on Windows. Nothing is opened when there is no track.
        """
        return open_folder_for(self.track(row))

    def properties_text(self, row: int) -> str:
        """What is known about a track, in words."""
        return properties_text_for(self.track(row))


def open_folder_for(track: Optional[Track]) -> bool:
    """Open the folder a track is in.

    Nothing is opened when there is no track, or when its folder is
    not there.
    """
    if track is None:
        return False
    folder = track.path.parent
    if not folder.is_dir():
        return False
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
    return True


def properties_text_for(track: Optional[Track]) -> str:
    """What is known about a track, in words."""
    if track is None:
        return ""
    try:
        size = track.path.stat().st_size
    except OSError:
        size = 0
    lines = [
        f"Name: {track.path.name}",
        f"Folder: {track.path.parent}",
        f"Title: {track.title or track.path.stem}",
        f"Artist: {track.artist or '-'}",
        f"Album: {track.album or '-'}",
        f"Format: {track.format or track.path.suffix.lstrip('.').upper()}",
        f"Length: {_length(track.duration)}",
        f"Size: {_size(size)}",
    ]
    if track.bitrate:
        lines.append(f"Bitrate: {track.bitrate} kbps")
    if track.channels:
        lines.append(
            "Channels: " + ("mono" if track.channels == 1 else "stereo")
        )
    return "\n".join(lines)


def _length(seconds: float) -> str:
    """A length of time, in minutes and seconds."""
    seconds = max(0.0, float(seconds or 0.0))
    minutes, rest = divmod(int(seconds), 60)
    return f"{minutes}:{rest:02d}"


def _size(count: int) -> str:
    """A number of bytes, in the largest unit that reads well."""
    value = float(count)
    for unit in ("bytes", "kB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            if unit == "bytes":
                return f"{int(value)} {unit}"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} GB"
