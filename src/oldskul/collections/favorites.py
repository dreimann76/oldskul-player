"""The favourites: one permanent collection of tracks.

The favourites are the player's own, not the windows'.  Both
presentations ask this controller the same question - "is this track a
favourite?" - and give it the same answer, and it is the controller
that writes it down.

Three things it guarantees:

* **One track, one entry.**  A file is either a favourite or it is
  not; marking it twice does not mark it twice.
* **The same file is the same track.**  Two queue entries that point
  at one file share the marking, because they are compared by the
  file's identity and not by where it sits in the list.
* **The marking outlives the sitting.**  It is written to disk as soon
  as it changes, so it is still there when the player starts again.
"""

from __future__ import annotations

import logging
from typing import Callable, Iterable, Optional

from .paths import normalize_path, path_of
from .store import CollectionStore, FavoriteTrack

logger = logging.getLogger(__name__)


class FavoritesController:
    """The favourites, and what can be done to them.

    It is shared: the conventional window and the Skull Relic both
    hold the same controller, so a track marked in one is marked in
    the other.

    The controller writes the change out as soon as it is made.  A
    favourite is the user's own work, and it should survive a crash
    that happens a second later.
    """

    def __init__(
        self, store: CollectionStore, *, autoload: bool = True
    ) -> None:
        self._store = store
        self._listeners: list[Callable[[], None]] = []
        if autoload:
            self.reload()

    # ---- The store -------------------------------------------------------

    @property
    def store(self) -> CollectionStore:
        """The file the favourites are kept in."""
        return self._store

    def reload(self) -> bool:
        """Read the favourites back from disk."""
        return self._store.load_favorites()

    # ---- Asking ----------------------------------------------------------

    def is_favorite(self, path) -> bool:
        """Whether a file is a favourite.

        The path is compared by its identity, so the same file asked
        about in two different ways gives the same answer.  A track
        may be given as the player's own track, or as a plain path.
        """
        return self._store.is_favorite(path_of(path))

    def favorites(self) -> list[FavoriteTrack]:
        """The favourites, in the order they were marked."""
        return self._store.favorites

    def paths(self) -> list[str]:
        """The files that are favourites, in order."""
        return [track.path for track in self._store.favorites]

    def count(self) -> int:
        """How many favourites there are."""
        return len(self._store.favorites)

    def __len__(self) -> int:
        return self.count()

    def __contains__(self, path) -> bool:
        return self.is_favorite(path)

    # ---- Changing --------------------------------------------------------

    def add(self, path, title: str = "", artist: str = "") -> bool:
        """Mark a file as a favourite.

        Says whether it was marked: a file that is already a favourite
        is not marked twice.
        """
        added = self._store.add_favorite(path_of(path), title, artist)
        if added:
            self._persist()
        return added

    def remove(self, path) -> bool:
        """Unmark a file.

        Says whether it was marked to begin with.  Unmarking a track
        does not take it out of the queue or out of any other
        collection: the favourite list and the queue are separate
        things.
        """
        removed = self._store.remove_favorite(path_of(path))
        if removed:
            self._persist()
        return removed

    def toggle(self, path, title: str = "", artist: str = "") -> bool:
        """Mark a file, or unmark it.

        Says whether it is a favourite afterwards.  This is what the
        Skull's heart does when it is clicked.
        """
        favorite = self._store.toggle_favorite(path_of(path), title, artist)
        self._persist()
        return favorite

    def add_many(self, paths: Iterable) -> int:
        """Mark several files.  Says how many were newly marked."""
        added = 0
        for path in paths:
            if self.add(path):
                added += 1
        return added

    # ---- Telling the others ----------------------------------------------

    def add_listener(self, callback: Callable[[], None]) -> None:
        """Ask to be told when the favourites change.

        The listener is called after the change has been written out,
        so that a listener which reads the state back sees the new
        state.
        """
        if callback not in self._listeners:
            self._listeners.append(callback)

    def remove_listener(self, callback: Callable[[], None]) -> None:
        """Stop telling a listener."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def _notify(self) -> None:
        for callback in list(self._listeners):
            try:
                callback()
            except Exception as exc:  # pragma: no cover - defensive
                logger.warning(
                    "A listener of the favourites failed: %s", exc
                )

    def _persist(self) -> None:
        """Write the change out, and tell the listeners."""
        self._store.save()
        self._notify()

    # ---- Convenience ------------------------------------------------------

    def favorite_for(self, path) -> Optional[FavoriteTrack]:
        """The favourite entry for a file, if there is one."""
        key = normalize_path(path_of(path))
        if not key:
            return None
        for track in self._store.favorites:
            if normalize_path(track.path) == key:
                return track
        return None
