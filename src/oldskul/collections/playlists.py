"""The named playlists: collections the user makes.

A named playlist has an id of its own, a name that can be changed, and
an ordered list of tracks.  The id does not change when the name does,
so that anything holding on to a playlist - the player's own state, a
menu, a row in a list of collections - keeps pointing at the same one.

**The policy on duplicates.**  The queue in front of the player may
hold the same file twice: that is a queue, and a queue is allowed to
repeat itself.  A *saved* playlist may not: a file is either in it or
it is not.  So a track that is added twice is added once, and adding
a file that is already in the playlist says so rather than doing it
again.

**Loading is explicit.**  Nothing here loads a playlist into the
queue by itself; there is one command that does it, and it does not
start the music.  Looking at a saved collection never disturbs what
is playing.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable, Optional, Sequence

from .paths import normalize_path
from .store import CollectionStore, SavedPlaylist, SavedTrack

logger = logging.getLogger(__name__)


class PlaylistService:
    """The named playlists, and what can be done to them."""

    def __init__(self, store: CollectionStore, *, autoload: bool = True) -> None:
        self._store = store
        if autoload:
            self.reload()

    # ---- The store -------------------------------------------------------

    @property
    def store(self) -> CollectionStore:
        """The file the playlists are kept in."""
        return self._store

    def reload(self) -> bool:
        """Read the playlists back from disk."""
        return self._store.load_playlists()

    # ---- Looking ---------------------------------------------------------

    def playlists(self) -> list[SavedPlaylist]:
        """The named playlists, in the order they were made."""
        return self._store.playlists

    def count(self) -> int:
        """How many named playlists there are."""
        return len(self._store.playlists)

    def playlist(self, playlist_id: str) -> Optional[SavedPlaylist]:
        """The playlist with an id, if there is one."""
        return self._store.playlist(playlist_id)

    def find_by_name(self, name: str) -> Optional[SavedPlaylist]:
        """The playlist with a name, if there is one.

        The name is compared exactly, and only as a convenience: the
        id is the real way of naming a playlist.
        """
        if not name:
            return None
        for playlist in self._store.playlists:
            if playlist.name == name:
                return playlist
        return None

    def members(self, playlist_id: str) -> list[SavedTrack]:
        """The tracks of a playlist, in order."""
        playlist = self._store.playlist(playlist_id)
        if playlist is None:
            return []
        return list(playlist.tracks)

    def member_paths(self, playlist_id: str) -> list[str]:
        """The files of a playlist, in order."""
        return [track.path for track in self.members(playlist_id)]

    # ---- Changing --------------------------------------------------------

    def create(self, name: str) -> SavedPlaylist:
        """Make a new named playlist and say what it is."""
        playlist = self._store.create_playlist(name)
        self._store.save()
        logger.info("Made the playlist %r", name)
        return playlist

    def rename(self, playlist_id: str, name: str) -> bool:
        """Give a playlist a new name.  Its id does not change."""
        renamed = self._store.rename_playlist(playlist_id, name)
        if renamed:
            self._store.save()
        return renamed

    def delete(self, playlist_id: str) -> bool:
        """Throw a playlist away.

        The favourites are not touched: they are a collection of their
        own, and a track that was in a playlist that has been deleted
        may still be a favourite.
        """
        deleted = self._store.delete_playlist(playlist_id)
        if deleted:
            self._store.save()
        return deleted

    def add_tracks(self, playlist_id: str, tracks: Iterable) -> int:
        """Add tracks to a playlist.

        A file that is already in the playlist is not added twice.
        Says how many were added.
        """
        added = self._store.add_tracks(playlist_id, list(tracks))
        if added:
            self._store.save()
        return added

    def remove_tracks(self, playlist_id: str, paths: Iterable) -> int:
        """Take tracks out of a playlist.  Says how many were taken out."""
        removed = self._store.remove_tracks(playlist_id, list(paths))
        if removed:
            self._store.save()
        return removed

    def reorder(self, playlist_id: str, order: Iterable) -> bool:
        """Put a playlist's tracks in a new order.

        ``order`` is the files, in the order they should be in.  A file
        that is not in the playlist is ignored, and a track that is not
        mentioned keeps its place at the end.
        """
        reordered = self._store.reorder_tracks(playlist_id, list(order))
        if reordered:
            self._store.save()
        return reordered

    # ---- The queue --------------------------------------------------------

    def load_into_now_playing(
        self,
        playlist_id: str,
        playlist,
        engine=None,
    ) -> list:
        """Put a playlist into the queue, and say what went in.

        This is the one command that replaces what is playing, and it
        has to be asked for: nothing else in this module touches the
        queue.

        **The music does not start.**  The queue is filled, the first
        track is loaded so that the player is ready, and the user is
        left to press play.

        A file that cannot be found is still put in the queue, with the
        title and the artist that were remembered for it: a drive that
        is not connected should not empty the playlist.
        """
        members = self.members(playlist_id)
        tracks = [_track_for(member) for member in members]

        # The queue is replaced, so the cursor goes with it.
        playlist.clear()
        playlist.extend(tracks)

        if engine is not None:
            # Whatever was playing is not in the queue any more.
            engine.clear_track()
            if tracks:
                first = tracks[0]
                if Path(first.path).is_file():
                    engine.load(Path(first.path))
        logger.info(
            "Loaded %d track(s) from the playlist %s",
            len(tracks),
            playlist_id,
        )
        return tracks

    # ---- Convenience -------------------------------------------------------

    def tracks_of(self, playlist_id: str) -> list:
        """The tracks of a playlist, as the player understands them."""
        return [_track_for(member) for member in self.members(playlist_id)]


def _track_for(member: SavedTrack):
    """The player's own track for a saved one.

    A file that is there is read, so that its tags are the ones on
    display.  A file that is not there keeps the title and the artist
    that were remembered for it, so that the collection still reads
    sensibly while the drive is disconnected.
    """
    from oldskul.audio.player import Track

    path = Path(member.path)
    if path.is_file():
        return Track.from_file(path)
    return Track(
        path=path,
        title=member.title or path.stem,
        artist=member.artist,
    )


def order_of(paths: Sequence) -> list[str]:
    """The identities of some paths, in order.

    Used to build the order a reorder call wants, when the order is
    given as the files themselves.
    """
    return [normalize_path(path) for path in paths if path]
