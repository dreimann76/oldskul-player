"""How a file is identified, so that the same track is the same track.

A track is named by its path, but a path is written down in more than
one way: ``C:\\Music\\Song.mp3`` and ``c:/music/song.mp3`` are the same
file on Windows, and the same file can sit in the queue twice.  So
every path has an *identity* - a key that two paths are compared by -
which is what the favourites and the saved playlists are keyed on.

The identity is computed the way the platform itself names files:
case-insensitively on Windows, exactly on the systems whose filesystems
are case-sensitive.  A collection written on one system and read on
another is therefore matched by that system's own rules, which is the
best that can be done - the paths themselves name different files.

The path that is *stored* is always the one that was given, so that
the file can be found again, and so that a collection still reads
sensibly when the drive it points at is not connected.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Union

PathLike = Union[str, "os.PathLike[str]"]


def normalize_path(path: PathLike) -> str:
    """The identity of a file: the key two paths are compared by.

    An empty path has no identity, and is given one here so that it
    never matches anything.
    """
    text = os.fspath(path)
    if not text:
        return ""
    text = os.path.expanduser(text)
    try:
        text = os.path.abspath(text)
    except (OSError, ValueError):  # pragma: no cover - defensive
        pass
    text = os.path.normpath(text)
    # On Windows this lower-cases the name and turns the slashes the
    # right way round; elsewhere it leaves the name alone, which is
    # what a case-sensitive filesystem wants.
    return os.path.normcase(text)


def same_path(left: PathLike, right: PathLike) -> bool:
    """Whether two paths name the same file."""
    if not left or not right:
        return False
    return normalize_path(left) == normalize_path(right)


def display_path(path: PathLike) -> str:
    """The path as it is shown and as it is stored.

    This is the path that was given, tidied up a little: a relative
    path is made absolute, so that a collection still means the same
    thing wherever it is read from.
    """
    text = os.fspath(path)
    if not text:
        return ""
    try:
        return str(Path(text).expanduser().absolute())
    except (OSError, ValueError):  # pragma: no cover - defensive
        return text


def repeated_rows(items) -> list:
    """The rows whose file the list holds more than once.

    The first copy of each file is the one that is kept, so the rows
    returned are the *later* copies.  An item may be the player's own
    track or a plain path.
    """
    seen: set[str] = set()
    rows = []
    for index, item in enumerate(items):
        key = normalize_path(path_of(item))
        if not key:
            continue
        if key in seen:
            rows.append(index)
        else:
            seen.add(key)
    return rows


def path_of(track) -> str:
    """The file of a track, however the track was given.

    A track may be the player's own track, with a path and a title, or
    it may be a plain path.  A plain path is all that is needed to put
    a file into a collection, so the collections take either.
    """
    path = getattr(track, "path", None)
    if path is None:
        path = track
    try:
        return os.fspath(path)
    except TypeError:  # pragma: no cover - defensive
        return ""
