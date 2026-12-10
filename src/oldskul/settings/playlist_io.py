"""Playlist <-> list-of-paths conversion for persistence.

The settings store persists the current playlist as a simple list of
absolute file paths. We don't try to be clever about relative-vs-
absolute (the user could move their music folder and stale paths
just become a no-op restore). Files that no longer exist are
silently dropped on load.
"""

from __future__ import annotations

import logging
from typing import List

from oldskul.audio.player import Track
from oldskul.playlist.model import Playlist

logger = logging.getLogger(__name__)


def serialize_playlist(playlist: Playlist) -> List[str]:
    """Return a list of ``str(path)`` for every track in the playlist."""
    return [str(t.path) for t in playlist]


def deserialize_playlist(paths: List[str]) -> List[Track]:
    """Build Tracks for the given paths. Missing files are silently skipped.

    Returns an empty list if no paths resolve. Order matches input order.
    """
    from pathlib import Path

    tracks: List[Track] = []
    for raw in paths:
        p = Path(raw)
        if not p.is_file():
            logger.debug("Skipping missing playlist path: %s", p)
            continue
        tracks.append(Track.from_file(p))
    return tracks


def load_playlist_into(playlist: Playlist, paths: List[str]) -> int:
    """Clear ``playlist`` and repopulate it from ``paths``.

    Returns the number of tracks successfully loaded.
    """
    playlist.clear()
    new_tracks = deserialize_playlist(paths)
    playlist.extend(new_tracks)
    return len(new_tracks)
