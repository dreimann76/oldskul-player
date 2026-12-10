"""The saved collections: the favourites and the named playlists.

Three things are kept apart, and this package is where they are told
apart:

* **Now Playing** is the queue in front of the player. It is not
  saved here; it belongs to the session, and it is not a collection
  the user has made.
* **Favorites** is one permanent collection. It cannot be renamed and
  it cannot be deleted; tracks go into it and come out of it.
* **Named Playlists** are collections the user makes. Each has an id
  of its own that does not change when it is renamed.

Everything in this package knows nothing about the windows. The two
presentations - the conventional one and the Skull Relic - both talk
to the same controller, so a track marked as a favourite in one is a
favourite in the other.
"""

from __future__ import annotations

from .favorites import FavoritesController
from .paths import display_path, normalize_path, same_path
from .playlists import PlaylistService
from .store import (
    COLLECTIONS_FILENAME,
    SCHEMA_VERSION,
    CollectionStore,
    FavoriteTrack,
    SavedPlaylist,
    SavedTrack,
    default_collections_path,
    new_playlist_id,
)

__all__ = [
    "COLLECTIONS_FILENAME",
    "CollectionStore",
    "FavoriteTrack",
    "FavoritesController",
    "PlaylistService",
    "SCHEMA_VERSION",
    "SavedPlaylist",
    "SavedTrack",
    "default_collections_path",
    "display_path",
    "new_playlist_id",
    "normalize_path",
    "same_path",
]
