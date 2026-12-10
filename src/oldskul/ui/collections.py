"""The collections the player can show, and which one is being shown.

The player has three collections, and they are not the same thing:

* **Now Playing** is the queue in front of the player. It is the only
  one the music plays from.
* **Favorites** is the one permanent collection. It cannot be renamed
  and it cannot be deleted.
* **Named Playlists** are the collections the user makes. Each has an
  id of its own that does not change when it is renamed.

This module is the **browser**: it says which collection is being
shown and what its tracks are. It knows nothing about windows.

**Looking is not playing.** Selecting a collection changes what the
list shows and nothing else: the queue is not touched, the music does
not stop, and the place in the music does not move. Replacing the
queue is a separate, explicit thing - see
:mod:`oldskul.ui.collection_actions`.

A saved collection is shown from what is *remembered* about its tracks
- the path, the title and the artist - rather than from reading the
files again. A collection of a thousand tracks can then be shown at
once, and a collection whose drive is not connected still reads
sensibly.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from oldskul.audio.player import Track
from oldskul.collections.favorites import FavoritesController
from oldskul.collections.paths import normalize_path, repeated_rows
from oldskul.collections.playlists import PlaylistService
from oldskul.playlist.model import Playlist

logger = logging.getLogger(__name__)

#: The key of the queue in front of the player.
NOW_PLAYING = "now-playing"

#: The key of the permanent collection.
FAVORITES = "favorites"

#: The kinds of collection, and what may be done to each.
KIND_NOW_PLAYING = "now-playing"
KIND_FAVORITES = "favorites"
KIND_PLAYLIST = "playlist"

#: The commands the collection menu carries.  They are named here so
#: that the pane, the windows and the tests all speak the same names.
COMMAND_NEW_PLAYLIST = "new_playlist"
COMMAND_RENAME_PLAYLIST = "rename_playlist"
COMMAND_DELETE_PLAYLIST = "delete_playlist"
COMMAND_CLEAR = "clear"
COMMAND_PLAY_COLLECTION = "play_collection"
COMMAND_IMPORT_M3U = "import_m3u"
COMMAND_EXPORT_M3U = "export_m3u"
COMMAND_REMOVE_DUPLICATES = "remove_duplicates"


@dataclass(frozen=True)
class CollectionRef:
    """A collection the player can show.

    ``key`` is how it is asked for: ``now-playing``, ``favorites``, or
    the id of a named playlist.  ``kind`` is what it *is*, which is
    what decides what may be done to it.
    """

    key: str
    name: str
    kind: str

    @property
    def is_builtin(self) -> bool:
        """Whether this is one of the two collections that are always there."""
        return self.kind in (KIND_NOW_PLAYING, KIND_FAVORITES)

    @property
    def can_be_renamed(self) -> bool:
        """Only the user's own playlists can be renamed."""
        return self.kind == KIND_PLAYLIST

    @property
    def can_be_deleted(self) -> bool:
        """Only the user's own playlists can be deleted."""
        return self.kind == KIND_PLAYLIST

    @property
    def can_be_emptied(self) -> bool:
        """Now Playing can be emptied; the favourites are not a list
        that is cleared but a set of marks that are removed one by one.
        """
        return self.kind in (KIND_NOW_PLAYING, KIND_PLAYLIST)

    @property
    def can_be_reordered(self) -> bool:
        """The favourites keep the order they were marked in."""
        return self.kind in (KIND_NOW_PLAYING, KIND_PLAYLIST)


def track_from_saved(saved) -> Track:
    """A track for the list, from what is remembered about a file.

    The file is not read: the title and the artist that were kept with
    it are used instead, so that a collection of any size can be shown
    at once and a collection whose drive is not connected still reads
    sensibly.
    """
    path = Path(str(saved.path))
    title = getattr(saved, "title", "") or path.stem
    artist = getattr(saved, "artist", "") or ""
    return Track(path=path, title=title, artist=artist)


class CollectionBrowser:
    """Which collection is being shown, and what is in it."""

    def __init__(
        self,
        playlists: PlaylistService,
        favorites: FavoritesController,
        queue: Playlist,
        engine=None,
    ) -> None:
        self._playlists = playlists
        self._favorites = favorites
        self._queue = queue
        self._engine = engine
        self._key = NOW_PLAYING
        # The list of a saved collection.  It is a plain playlist, so
        # that the same view and model can show it.
        self._display = Playlist()

    # ---- What there is ---------------------------------------------------

    def collections(self) -> list[CollectionRef]:
        """Every collection the player can show, in order.

        The queue comes first, then the favourites, then the user's own
        playlists in the order they were made.
        """
        refs = [
            CollectionRef(NOW_PLAYING, "Now Playing", KIND_NOW_PLAYING),
            CollectionRef(FAVORITES, "Favorites", KIND_FAVORITES),
        ]
        for playlist in self._playlists.playlists():
            refs.append(
                CollectionRef(playlist.id, playlist.name, KIND_PLAYLIST)
            )
        return refs

    def current(self) -> CollectionRef:
        """The collection being shown."""
        for ref in self.collections():
            if ref.key == self._key:
                return ref
        # The collection that was showing is gone - it was deleted, or
        # it was never one.  The queue is always there.
        self._key = NOW_PLAYING
        return self.collections()[0]

    def select(self, key: str) -> CollectionRef:
        """Show a collection.

        The music is not touched.  The queue is not touched.  Only the
        list changes.
        """
        known = {ref.key for ref in self.collections()}
        if key not in known:
            key = NOW_PLAYING
        self._key = key
        self._rebuild()
        return self.current()

    def _rebuild(self) -> None:
        """Fill the display list with the collection's tracks."""
        if self.is_now_playing():
            # The queue is shown as it is; there is no copy of it.
            return
        tracks = self._saved_tracks()
        self._display.clear()
        self._display.extend(tracks)

    def _saved_tracks(self) -> list[Track]:
        """The tracks of the collection being shown."""
        ref = self.current()
        if ref.kind == KIND_FAVORITES:
            return [
                track_from_saved(entry) for entry in self._favorites.favorites()
            ]
        if ref.kind == KIND_PLAYLIST:
            return [
                track_from_saved(entry)
                for entry in self._playlists.members(ref.key)
            ]
        return []

    # ---- What is being shown ----------------------------------------------

    def is_now_playing(self) -> bool:
        """Whether the queue itself is being shown."""
        return self.current().kind == KIND_NOW_PLAYING

    def is_favorites(self) -> bool:
        """Whether the favourites are being shown."""
        return self.current().kind == KIND_FAVORITES

    def is_named_playlist(self) -> bool:
        """Whether one of the user's own playlists is being shown."""
        return self.current().kind == KIND_PLAYLIST

    def display_playlist(self) -> Playlist:
        """The list the view should show.

        For the queue it is the queue itself, so that what the user
        does to the list is done to the music's queue.  For a saved
        collection it is a copy, and the changes are written back to
        the collection.
        """
        if self.is_now_playing():
            return self._queue
        return self._display

    def tracks(self) -> list[Track]:
        """The tracks of the collection being shown."""
        return list(self.display_playlist().tracks)

    def track_at(self, row: int) -> Optional[Track]:
        """The track at a row of the collection being shown."""
        playlist = self.display_playlist()
        if not (0 <= row < len(playlist)):
            return None
        return playlist[row]

    def rows_of(self, tracks) -> list[int]:
        """The rows of the given tracks in the collection being shown."""
        wanted = {normalize_path(track.path) for track in tracks}
        playlist = self.display_playlist()
        return [
            index
            for index, track in enumerate(playlist.tracks)
            if normalize_path(track.path) in wanted
        ]

    # ---- The music ---------------------------------------------------------

    @property
    def queue(self) -> Playlist:
        """The queue in front of the player."""
        return self._queue

    @property
    def engine(self):
        """The audio engine, when there is one."""
        return self._engine

    def current_path(self) -> Optional[str]:
        """The file that is playing, if there is one."""
        if self._engine is None:
            return None
        track = self._engine.current_track()
        if track is None:
            return None
        return str(track.path)

    def refresh(self) -> None:
        """Show the collection again, in case it has changed."""
        self._rebuild()

    # ---- The queue's repeated copies ---------------------------------------

    def duplicate_count(self) -> int:
        """How many files the queue holds more than once.

        The queue may hold the same file twice - that is a queue, and a
        queue may repeat itself - and a file that is in it twice by
        accident is not what anyone meant.  A saved collection cannot
        hold the same file twice, so it has none.
        """
        if not self.is_now_playing():
            return 0
        return len(repeated_rows(self._queue))


class Collections:
    """The player's collections, and the browser that shows them.

    The host owns one of these, so that the two presentations are
    looking at the same collections and the same collection is being
    shown in both.
    """

    def __init__(
        self,
        playlists: PlaylistService,
        favorites: FavoritesController,
        queue: Playlist,
        engine=None,
    ) -> None:
        self.playlists = playlists
        self.favorites = favorites
        self.browser = CollectionBrowser(playlists, favorites, queue, engine)
