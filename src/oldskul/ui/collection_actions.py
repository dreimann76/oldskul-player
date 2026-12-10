"""The things that can be done to the collections.

Everything here is a *command*: something the user asked for.  None of
it happens by itself, and none of it happens because a collection was
looked at.

The rules that matter:

* **Favorites cannot be renamed or deleted.** They are the one
  permanent collection, and they are not a list that is managed - they
  are marks that are put on and taken off.
* **A saved collection does not hold the same file twice.** The queue
  in front of the player may repeat itself; a saved collection does
  not.
* **A saved collection keeps its id.** Renaming it does not make a new
  one.
* **Replacing the queue is explicit.** :meth:`CollectionActions.play_current`
  is the only thing here that touches the queue, and it does not start
  the music.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional

from oldskul.collections.paths import normalize_path, path_of
from oldskul.collections.playlists import SavedPlaylist

from .collections import (
    KIND_FAVORITES,
    KIND_NOW_PLAYING,
    KIND_PLAYLIST,
    CollectionBrowser,
    Collections,
)

logger = logging.getLogger(__name__)


class CollectionActions:
    """The commands that act on the collections."""

    def __init__(
        self,
        collections: Collections,
        playlist_actions=None,
    ) -> None:
        self._collections = collections
        self._browser: CollectionBrowser = collections.browser
        self._playlists = collections.playlists
        self._favorites = collections.favorites
        # The service that already knows how to take tracks out of the
        # queue, and what happens to the music when the track that is
        # playing is one of them.
        self._playlist_actions = playlist_actions

    # ---- The browser ------------------------------------------------------

    @property
    def browser(self) -> CollectionBrowser:
        """The browser: which collection is being shown."""
        return self._browser

    @property
    def collections(self) -> Collections:
        """The player's collections."""
        return self._collections

    # ---- The user's own playlists -----------------------------------------

    def create_playlist(self, name: str) -> SavedPlaylist:
        """Make a new named playlist and say what it is."""
        return self._playlists.create(name)

    def rename_playlist(self, playlist_id: str, name: str) -> bool:
        """Give a playlist a new name.  Its id does not change."""
        return self._playlists.rename(playlist_id, name)

    def delete_playlist(self, playlist_id: str) -> bool:
        """Throw a playlist away.

        The favourites are not touched: they are a collection of their
        own.
        """
        return self._playlists.delete(playlist_id)

    def add_selected_to_playlist(self, playlist_id: str, rows) -> int:
        """Put the selected tracks of the list into a playlist.

        Says how many were added.  A file that is already in the
        playlist is not added again.
        """
        playlist = self._browser.display_playlist()
        tracks = [
            playlist[row]
            for row in rows
            if 0 <= row < len(playlist)
        ]
        if not tracks:
            return 0
        return self._playlists.add_tracks(playlist_id, tracks)

    def add_tracks_to_playlist(self, playlist_id: str, tracks) -> int:
        """Put tracks into a playlist.  Says how many were added."""
        return self._playlists.add_tracks(playlist_id, list(tracks))

    # ---- Putting tracks into a collection ----------------------------------

    def add_tracks_to_current(self, tracks) -> int:
        """Put tracks into the collection being shown.

        For the queue the tracks are appended - a queue may hold the
        same file twice.  For a saved playlist they are written down,
        and a file that is already in it is not added again.  The
        favorites cannot be added to: they are marks put on tracks,
        not a list.

        Says how many tracks were added.
        """
        return self.add_tracks_to(self._browser.current(), tracks)

    def add_tracks_to(self, ref, tracks) -> int:
        """Put tracks into a given collection.

        Says how many tracks were added.  A saved collection holds each
        file once, so a file that is already in it is not added again;
        the queue may repeat itself, and does.
        """
        tracks = list(tracks)
        if not tracks:
            return 0
        if ref.kind == KIND_NOW_PLAYING:
            self._browser.queue.extend(tracks)
            return len(tracks)
        if ref.kind == KIND_PLAYLIST:
            return self._playlists.add_tracks(ref.key, tracks)
        # The favorites are marks on tracks; there is no list to add to.
        return 0

    def count_present(self, paths) -> int:
        """How many of these files are already in the queue.

        The queue may hold the same file twice - that is a queue, and a
        queue may repeat itself - so this says how many of the given
        files it already has.
        """
        if self._playlist_actions is not None:
            return self._playlist_actions.count_present(paths)
        present = {
            normalize_path(track.path) for track in self._browser.queue
        }
        return sum(
            1
            for path in paths
            if normalize_path(path_of(path)) in present
        )

    # ---- The collection being shown ---------------------------------------

    def remove_tracks(self, rows) -> int:
        """Take tracks out of the collection being shown.

        For the queue this is the rule the player has always used: the
        track that is playing is taken out, the music stops, and the
        cursor is cleared.  For a saved collection the tracks are
        taken out of the collection and nothing else is touched.  For
        the favourites, taking a track out means unmarking it.

        Says how many were taken out.
        """
        ref = self._browser.current()
        if ref.kind == KIND_NOW_PLAYING:
            if self._playlist_actions is not None:
                return self._playlist_actions.remove(rows)
            return self._remove_from_queue(rows)
        if ref.kind == KIND_FAVORITES:
            removed = 0
            for row in rows:
                track = self._browser.track_at(row)
                if track is not None and self._favorites.remove(track.path):
                    removed += 1
            return removed
        playlist = self._browser.display_playlist()
        paths = [
            str(playlist[row].path)
            for row in rows
            if 0 <= row < len(playlist)
        ]
        return self._playlists.remove_tracks(ref.key, paths)

    def _remove_from_queue(self, rows) -> int:
        """Take tracks out of the queue, stopping the music if need be."""
        from .playlist_actions import PlaylistActions

        actions = self._playlist_actions
        if actions is None:
            actions = PlaylistActions(
                self._browser.queue, self._browser.engine
            )
            self._playlist_actions = actions
        return actions.remove(rows)

    def clear(self) -> int:
        """Empty the collection being shown.

        The favourites are not emptied: each mark is removed on its
        own, so that the track that was playing is still the track
        that is playing.  Says how many tracks were taken out.
        """
        ref = self._browser.current()
        if ref.kind == KIND_NOW_PLAYING:
            if self._playlist_actions is not None:
                return self._playlist_actions.clear()
            return self._clear_queue()
        if ref.kind == KIND_FAVORITES:
            return 0
        paths = [
            str(track.path)
            for track in self._browser.display_playlist().tracks
        ]
        return self._playlists.remove_tracks(ref.key, paths)

    def _clear_queue(self) -> int:
        """Empty the queue, stopping the music."""
        from .playlist_actions import PlaylistActions

        actions = self._playlist_actions
        if actions is None:
            actions = PlaylistActions(
                self._browser.queue, self._browser.engine
            )
            self._playlist_actions = actions
        return actions.clear()

    # ---- The queue's repeated copies ---------------------------------------

    def remove_duplicates(self) -> int:
        """Take the repeated copies out of the queue.

        A saved collection cannot hold the same file twice - that is
        what the collection service is for - but the queue can, and a
        file that is in it twice by accident is not what anyone meant.

        The track that is playing stays the track that is playing.

        Says how many were taken out.
        """
        if self._playlist_actions is None:
            return 0
        return self._playlist_actions.remove_duplicates()

    # ---- The favourites ----------------------------------------------------

    def toggle_favorite(self, row: int) -> bool:
        """Mark the track at a row as a favourite, or unmark it.

        Says whether it is a favourite afterwards.
        """
        track = self._browser.track_at(row)
        if track is None:
            return False
        return self._favorites.toggle(track.path, track.title, track.artist)

    def is_favorite(self, row: int) -> bool:
        """Whether the track at a row is a favourite."""
        track = self._browser.track_at(row)
        if track is None:
            return False
        return self._favorites.is_favorite(track.path)

    # ---- Looking at a track ------------------------------------------------

    def track(self, row: int):
        """The track at a row of the collection being shown."""
        return self._browser.track_at(row)

    def open_folder(self, row: int) -> bool:
        """Open the folder a track is in."""
        from .playlist_actions import open_folder_for

        return open_folder_for(self._browser.track_at(row))

    def properties_text(self, row: int) -> str:
        """What is known about a track, in words."""
        from .playlist_actions import properties_text_for

        return properties_text_for(self._browser.track_at(row))

    def play_track(self, row: int) -> bool:
        """Play the track at a row.

        For the queue this is what it has always done: the cursor
        moves there and the music starts.

        For a saved collection the track is played **without the queue
        being touched**.  Replacing the queue is a separate, explicit
        thing - *Play this collection* - and a double-click should
        never do it by surprise.
        """
        track = self._browser.track_at(row)
        if track is None:
            return False
        engine = self._browser.engine
        if engine is None:
            return False
        if self._browser.is_now_playing():
            queue = self._browser.queue
            try:
                queue.set_current(row)
            except IndexError:
                return False
        engine.load(track.path)
        engine.play()
        return True

    # ---- Putting a collection into the queue --------------------------------

    def play_current(self) -> int:
        """Put the collection being shown into the queue, and start it.

        This is the one command that replaces what is playing, and it
        has to be asked for.

        * The queue becomes the collection's tracks, in the collection's
          order.
        * The first track is loaded and **the music starts**.
        * The music that was playing stops, because its track is no
          longer in the queue. The place in it is lost with it: there
          is nothing to go back to.
        * Shuffle and the loop mode are kept - they are modes, not
          queue - but the shuffle history is forgotten, because the
          tracks it points at have moved.

        Says how many tracks went into the queue.
        """
        count = self.load_current()
        engine = self._browser.engine
        if engine is not None:
            engine.play()
        return count

    def load_current(self) -> int:
        """Put the collection being shown into the queue, ready to play.

        The same as :meth:`play_current`, except that **the music does
        not start**.  The queue is filled and the first track is
        loaded; the user presses play.

        Says how many tracks went into the queue.
        """
        tracks = self._browser.tracks()
        queue = self._browser.queue
        engine = self._browser.engine

        queue.clear()
        queue.extend(tracks)

        if engine is not None:
            engine.clear_track()
            if tracks:
                first = tracks[0]
                if Path(first.path).is_file():
                    engine.load(Path(first.path))
        logger.info(
            "Loaded %d track(s) from %s", len(tracks), self._browser.current().name
        )
        return len(tracks)

    # ---- Putting the tracks in a different order ----------------------------

    def reorder(self, rows) -> bool:
        """Put the collection's tracks in a new order.

        ``rows`` is the collection's own numbering, in the order the
        tracks should be in.  For the queue the tracks move in the
        queue, and the track that is playing stays the track that is
        playing.  For a saved collection the order is written down.

        The favourites keep the order they were marked in.

        Says whether the order was changed.
        """
        ref = self._browser.current()
        if ref.kind == KIND_NOW_PLAYING:
            return self._reorder_queue(rows)
        if ref.kind == KIND_PLAYLIST:
            playlist = self._browser.display_playlist()
            paths = []
            for row in rows:
                if not (0 <= row < len(playlist)):
                    return False
                paths.append(str(playlist[row].path))
            return self._playlists.reorder(ref.key, paths)
        return False

    def _reorder_queue(self, rows) -> bool:
        """Put the queue's tracks in a new order.

        The track that is playing stays the track that is playing: the
        cursor follows it to wherever it has moved to.
        """
        queue = self._browser.queue
        count = len(queue)
        order = [int(row) for row in rows]
        if sorted(order) != list(range(count)):
            return False

        playing = None
        engine = self._browser.engine
        if engine is not None:
            track = engine.current_track()
            if track is not None:
                playing = track.path

        tracks = list(queue.tracks)
        ordered = [tracks[row] for row in order]

        queue.clear()
        queue.extend(ordered)

        index = -1
        if playing is not None:
            for position, track in enumerate(ordered):
                if track.path == playing:
                    index = position
                    break
        if index < 0:
            # Nothing is playing, or the track that was is gone; the
            # cursor follows the track that used to be current.
            previous = queue.current_index
            if 0 <= previous < count and previous in order:
                index = order.index(previous)
        if index >= 0:
            try:
                queue.set_current(index)
            except IndexError:  # pragma: no cover - defensive
                queue.current_index = -1
        return True

    # ---- M3U -----------------------------------------------------------------

    def import_m3u_as_playlist(self, path, name: str = "") -> SavedPlaylist:
        """Read an M3U file into a new named playlist.

        The queue in front of the player is not touched: this makes a
        collection, it does not replace what is playing.
        """
        from oldskul.playlist.m3u import import_m3u

        path = Path(path)
        tracks = import_m3u(path)
        playlist_name = name or path.stem
        playlist = self._playlists.create(playlist_name)
        self._playlists.add_tracks(playlist.id, tracks)
        logger.info(
            "Imported %d track(s) from %s into %r",
            len(tracks),
            path.name,
            playlist_name,
        )
        return playlist

    def export_current(self, path) -> None:
        """Write the collection being shown to an M3U file.

        The queue in front of the player is not touched.
        """
        from oldskul.playlist.m3u import export_m3u

        export_m3u(Path(path), self._browser.tracks(), relative=True)

    # ---- The names ----------------------------------------------------------

    def playlist_name_for(self, playlist_id: str) -> str:
        """The name of a playlist, or an empty string."""
        playlist = self._playlists.playlist(playlist_id)
        return playlist.name if playlist is not None else ""

    def unique_name(self, wanted: str) -> str:
        """A name that no playlist has yet.

        The user is asked for a name; if it is one that is already
        taken, the name is made a little different rather than the
        playlist being refused.
        """
        wanted = (wanted or "").strip()
        if not wanted:
            wanted = "New playlist"
        taken = {p.name.casefold() for p in self._playlists.playlists()}
        if wanted.casefold() not in taken:
            return wanted
        for number in range(2, 100):
            candidate = f"{wanted} ({number})"
            if candidate.casefold() not in taken:
                return candidate
        return wanted
