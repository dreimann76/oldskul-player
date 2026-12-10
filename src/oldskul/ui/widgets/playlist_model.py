"""Qt model adapters for :class:`oldskul.playlist.model.Playlist`.

Two models, in two layers:

* :class:`PlaylistModel` is a thin ``QAbstractListModel`` over a
  Playlist. It holds the tracks in the order the playlist holds them -
  the order the music plays in.
* :class:`PlaylistProxyModel` is the list as the user sees it:
  filtered and sorted. It changes only the *view*. Everything that goes
  back to the player is translated through it, so the track that is
  playing stays the track that is playing however the list is sorted or
  filtered.

Roles:
- ``Qt.DisplayRole``         - track title (or filename stem if no title)
- ``Qt.ToolTipRole``         - "artist - title (path)"
- ``Qt.DecorationRole``      - a small heart, for a favourite
- ``CurrentTrackRole`` (User+1) - True for the row at
  ``playlist.current_index``, False otherwise (used by the view to
  highlight the now-playing row)
- ``ArtistRole`` (User+2)    - the artist, for sorting by it
- ``DurationRole`` (User+3)  - the length, for sorting by it
- ``FileNameRole`` (User+4)  - the file's name, for finding it
- ``FavoriteRole`` (User+6)  - whether the track is a favourite
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QSortFilterProxyModel,
    Qt,
)
from PySide6.QtGui import QColor

from oldskul.collections.paths import normalize_path
from oldskul.playlist.model import Playlist
from oldskul.ui.icons import heart_icon

# Custom role - the view consumes this for current-row highlighting.
CurrentTrackRole = Qt.UserRole + 1

#: The artist, so that the list can be sorted by it.
ArtistRole = Qt.UserRole + 2

#: The length of the track, so that the list can be sorted by it.
DurationRole = Qt.UserRole + 3

#: The name of the file, so that it can be found by it.
FileNameRole = Qt.UserRole + 4

#: The row's own number, so that the list can be put back in the
#: order the playlist holds.
SourceOrderRole = Qt.UserRole + 5

#: Whether the track is one of the favourites.
FavoriteRole = Qt.UserRole + 6


class PlaylistModel(QAbstractListModel):
    """Adapts a Playlist to QAbstractListModel for QListView."""

    def __init__(self, playlist: Playlist, parent=None, favorites=None) -> None:
        super().__init__(parent)
        self._playlist = playlist
        self._tracks: list = list(playlist.tracks)
        # The favourites, when the list is showing them.  They are
        # asked about rather than copied, so that a track marked
        # anywhere in the player is marked here too.
        self._favorites = favorites
        # The file that is playing.  When it is set, the row holding
        # it is the current one - which is what a saved collection
        # needs, because its own cursor means nothing.
        self._current_path: Optional[str] = None
        # The colour of the little heart.
        self._favorite_colour = "#e05a6d"
        # The colour of the row that is playing.  It is what says
        # *this one* in a list of a hundred.
        self._current_colour = ""

    # ---- Read access ----------------------------------------------------

    @property
    def playlist(self) -> Playlist:
        return self._playlist

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:  # noqa: N802 (Qt API)
        if parent.isValid():
            return 0
        return len(self._tracks)

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole):
        if not index.isValid():
            return None
        row = index.row()
        if row < 0 or row >= len(self._tracks):
            return None
        track = self._tracks[row]
        if role == Qt.DisplayRole:
            return track.title or track.path.stem
        if role == Qt.ToolTipRole:
            label = f"{track.artist} - {track.title}" if track.artist else track.title
            return f"{label}\n{track.path}"
        if role == Qt.DecorationRole:
            # A small heart, so that the favourites can be seen in the
            # list without reading every title.
            if self._is_favorite(track):
                return heart_icon(self._favorite_colour)
            return None
        if role == CurrentTrackRole:
            return row == self.current_row()
        if role == Qt.ForegroundRole:
            # The track that is playing is drawn in the accent colour,
            # so that it can be found in the list without hunting for
            # the cursor.
            if self._current_colour and row == self.current_row():
                return QColor(self._current_colour)
            return None
        if role == ArtistRole:
            return track.artist or ""
        if role == DurationRole:
            return float(track.duration or 0.0)
        if role == FileNameRole:
            return track.path.name
        if role == SourceOrderRole:
            return row
        if role == FavoriteRole:
            return self._is_favorite(track)
        return None

    def _is_favorite(self, track) -> bool:
        """Whether a track is one of the favourites."""
        if self._favorites is None:
            return False
        try:
            return bool(self._favorites.is_favorite(track.path))
        except Exception:  # pragma: no cover - defensive
            return False

    # ---- Which row is the current one -------------------------------------

    def current_row(self) -> int:
        """The row of the track that is playing.

        For the queue it is the queue's own cursor.  For a saved
        collection it is the row holding the file that is playing, if
        the collection holds it at all.
        """
        if self._current_path is None:
            return self._playlist.current_index
        wanted = normalize_path(self._current_path)
        for row, track in enumerate(self._tracks):
            if normalize_path(track.path) == wanted:
                return row
        return -1

    def set_current_path(self, path: Optional[str]) -> None:
        """Say which file is playing, for a list that has no cursor.

        ``None`` puts the list back on the playlist's own cursor.
        """
        previous = self.current_row()
        self._current_path = str(path) if path else None
        self.notify_current_changed(previous)

    def current_path(self) -> Optional[str]:
        """The file that is playing, when the list has been told."""
        return self._current_path

    # ---- The favourites ---------------------------------------------------

    def set_favorites(self, favorites) -> None:
        """Show the favourites, and repaint the rows that changed."""
        self._favorites = favorites
        self.refresh_favorites()

    def set_favorite_colour(self, colour: str) -> None:
        """The colour of the little heart."""
        if colour and colour != self._favorite_colour:
            self._favorite_colour = colour
            self.refresh_favorites()

    def set_current_colour(self, colour: str) -> None:
        """The colour of the row that is playing."""
        colour = str(colour or "")
        if colour == self._current_colour:
            return
        self._current_colour = colour
        self.notify_current_changed()

    def refresh_favorites(self) -> None:
        """Tell the view that the favourites may have changed."""
        if not self._tracks:
            return
        first = self.index(0, 0)
        last = self.index(len(self._tracks) - 1, 0)
        self.dataChanged.emit(first, last, [FavoriteRole, Qt.DecorationRole])

    # ---- Write access (Phase 4 polish; no-op here) ----------------------

    def flags(self, index: QModelIndex) -> Qt.ItemFlags:
        if not index.isValid():
            return Qt.NoItemFlags
        return Qt.ItemIsEnabled | Qt.ItemIsSelectable

    # ---- Keeping up with the playlist -----------------------------------

    def sync(self) -> None:
        """Bring the model up to date with the playlist.

        The playlist is a plain list of tracks, and it is changed from
        several places: a file is added, a track is removed, a folder
        is scanned. Rebuilding the model from scratch every time is
        simple and costs a full repaint of the list - which is what
        made adding a folder of a thousand files so slow.

        This does the least work that is correct: it finds the part of
        the list that has not changed, and tells the view only about
        the rows that were added or taken away.
        """
        new = list(self._playlist.tracks)
        old = self._tracks
        if new == old:
            return

        # The longest run at the front that has not changed, and the
        # longest run at the back.
        prefix = 0
        limit = min(len(old), len(new))
        while prefix < limit and old[prefix] == new[prefix]:
            prefix += 1
        suffix = 0
        limit = min(len(old), len(new)) - prefix
        while (
            suffix < limit
            and old[len(old) - 1 - suffix] == new[len(new) - 1 - suffix]
        ):
            suffix += 1

        removed = len(old) - prefix - suffix
        added = len(new) - prefix - suffix

        if removed:
            self.beginRemoveRows(QModelIndex(), prefix, prefix + removed - 1)
            del self._tracks[prefix:prefix + removed]
            self.endRemoveRows()
        if added:
            self.beginInsertRows(QModelIndex(), prefix, prefix + added - 1)
            self._tracks[prefix:prefix] = new[prefix:prefix + added]
            self.endInsertRows()

        self.notify_current_changed()

    def notify_current_changed(self, previous: int | None = None) -> None:
        """Tell the view that the current row may have changed.

        Only the rows that can have changed are repainted: the one that
        was current, and the one that is now.
        """
        rows = {self.current_row()}
        if previous is not None:
            rows.add(previous)
        for row in rows:
            if 0 <= row < len(self._tracks):
                index = self.index(row, 0)
                self.dataChanged.emit(
                    index, index, [CurrentTrackRole, Qt.ForegroundRole]
                )


class PlaylistProxyModel(QSortFilterProxyModel):
    """The list as the user sees it: filtered and sorted.

    The music plays in the order the playlist holds; this model only
    changes the order the rows are *shown* in. A row's place in the
    proxy is not its place in the playlist, so everything that goes
    back to the player has to be translated - and this is where that
    happens.
    """

    #: The ways the list can be sorted. "playlist" is the order the
    #: music plays in.
    SORTS = ("playlist", "title", "artist", "duration")

    #: What each sort shows in the box.
    SORT_LABELS = {
        "playlist": "Playlist order",
        "title": "Title",
        "artist": "Artist",
        "duration": "Duration",
    }

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._filter_text = ""
        self._sort_key = "playlist"
        self._descending = False
        self.setDynamicSortFilter(True)

    # ---- Filtering -------------------------------------------------------

    def filter_text(self) -> str:
        """What the user has typed into the filter box."""
        return self._filter_text

    def set_filter_text(self, text: str) -> None:
        """Show only the tracks that match what has been typed.

        The title, the artist and the file's name are all searched, so
        that a track can be found by any of the three.
        """
        text = (text or "").strip().lower()
        if text == self._filter_text:
            return
        self._filter_text = text
        self.invalidateFilter()

    def filterAcceptsRow(  # noqa: N802 (Qt API)
        self, row: int, parent: QModelIndex
    ) -> bool:
        if not self._filter_text:
            return True
        source = self.sourceModel()
        if source is None:
            return True
        index = source.index(row, 0, parent)
        for role in (Qt.DisplayRole, ArtistRole, FileNameRole):
            value = str(source.data(index, role) or "").lower()
            if self._filter_text in value:
                return True
        return False

    # ---- Sorting ---------------------------------------------------------

    def sort_key(self) -> str:
        """How the list is sorted: one of :attr:`SORTS`."""
        return self._sort_key

    def set_sort_key(self, key: str) -> None:
        """Sort the list by one of :attr:`SORTS`."""
        if key not in self.SORTS:
            key = "playlist"
        self._sort_key = key
        roles = {
            "playlist": SourceOrderRole,
            "title": Qt.DisplayRole,
            "artist": ArtistRole,
            "duration": DurationRole,
        }
        self.setSortRole(roles[key])
        self.sort(0, self.sortOrder())

    def set_descending(self, descending: bool) -> None:
        """Sort the other way round."""
        self._descending = bool(descending)
        self.sort(0, self.sortOrder())

    def descending(self) -> bool:
        """Whether the list is sorted the other way round."""
        return self._descending

    def sortOrder(self) -> Qt.SortOrder:  # noqa: N802 (Qt API)
        return (
            Qt.DescendingOrder if self._descending else Qt.AscendingOrder
        )
