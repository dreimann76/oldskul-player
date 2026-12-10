"""The saved collections: the favourites and the named playlists.

They live in their own file, beside the settings rather than inside
them.  The settings are the player's own business - the volume, the
window's place on the screen - and they are written often.  The
collections are the user's own work, and they are worth keeping safe:
a file that is written atomically, and that has a known-good copy
beside it, can be read back after anything at all.

The file holds both kinds of collection, because they are the same
kind of thing - a list of tracks the user has chosen to keep - and
because keeping them together means one file to back up.

    {
        "schema_version": 1,
        "favorites": [
            {"path": "...", "title": "...", "artist": "...",
             "added": "2026-11-14T09:15:00"}
        ],
        "playlists": [
            {"id": "pl_3f2a...", "name": "Late night", "created": "...",
             "tracks": [{"path": "...", "title": "...", "artist": "..."}]}
        ]
    }

The favourites are one permanent collection, so they are a plain list.
The named playlists are a list of objects, each with an id of its own
that does not change when it is renamed.

Writing is atomic: the file is written beside itself under another
name and then moved into place, so a file that is half-written can
never be the one that is read.  The last file that was written
successfully is kept beside it as ``.good``, and is what a corrupt
file falls back on.
"""

from __future__ import annotations

import json
import logging
import os
import shutil
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .paths import display_path, normalize_path, path_of

logger = logging.getLogger(__name__)

#: The version of the file this code writes.
SCHEMA_VERSION = 1

#: The name of the file the collections are kept in.
COLLECTIONS_FILENAME = "collections.json"

#: The suffix of the copy that is known to be good.
GOOD_SUFFIX = ".good"


@dataclass
class SavedTrack:
    """A track the user has kept, and what is known about it.

    ``path`` is the file.  The title and the artist are remembered so
    that a collection still reads sensibly when the file cannot be
    read - when the drive is not connected, or the file has been moved.
    """

    path: str
    title: str = ""
    artist: str = ""


@dataclass
class FavoriteTrack(SavedTrack):
    """A track in the favourites."""

    added: str = ""


@dataclass
class SavedPlaylist:
    """A named playlist: an id, a name, and an ordered list of tracks.

    The id does not change when the playlist is renamed, so that
    anything holding on to it - the player's own state, a menu - keeps
    pointing at the same playlist.
    """

    id: str
    name: str
    created: str = ""
    tracks: list[SavedTrack] = field(default_factory=list)


def new_playlist_id() -> str:
    """A new identifier for a playlist.

    It is a name and not a number, so that two playlists made in the
    same moment cannot collide.
    """
    return f"pl_{uuid.uuid4().hex[:12]}"


class CollectionStore:
    """The saved collections, and the file they are kept in.

    The store is the only thing that knows about the file.  Everything
    above it works with the favourites and the playlists as objects.
    """

    def __init__(self, path: Optional[Path] = None) -> None:
        self._file = Path(path) if path else default_collections_path()
        # Only one writer at a time: the file is replaced whole, and
        # two writers must not be halfway through it.
        self._lock = threading.Lock()
        self._favorites: list[FavoriteTrack] = []
        self._playlists: list[SavedPlaylist] = []

    # ---- Where the file is -----------------------------------------------

    @property
    def path(self) -> Path:
        return self._file

    @property
    def good_path(self) -> Path:
        """Where the last known-good copy is kept.

        It is beside the file itself, and is only ever written from a
        file that was written successfully - so a file that has been
        corrupted can never become the known-good copy.
        """
        return self._file.with_name(self._file.name + GOOD_SUFFIX)

    # ---- Reading ----------------------------------------------------------

    def load(self) -> bool:
        """Read the collections from disk.

        A missing file leaves the collections empty.  A file that
        cannot be read is set aside and the known-good copy is read
        instead; if that cannot be read either, the collections start
        empty.  Nothing here raises: a broken file must never stop the
        player from starting.
        """
        with self._lock:
            data = self._read_file()
            self._favorites = []
            self._playlists = []
            if data is None:
                return False
            self._favorites = _read_favorites(data.get("favorites"))
            self._playlists = _read_playlists(data.get("playlists"))
            logger.info(
                "Read %d favourite(s) and %d playlist(s) from %s",
                len(self._favorites),
                len(self._playlists),
                self._file,
            )
            return True

    def load_favorites(self) -> bool:
        """Read only the favourites.

        The two kinds of collection are read apart, so that reading one
        of them cannot lose the other from memory.
        """
        with self._lock:
            data = self._read_file()
            self._favorites = []
            if data is None:
                return False
            self._favorites = _read_favorites(data.get("favorites"))
            return True

    def load_playlists(self) -> bool:
        """Read only the named playlists."""
        with self._lock:
            data = self._read_file()
            self._playlists = []
            if data is None:
                return False
            self._playlists = _read_playlists(data.get("playlists"))
            return True

    def _read_file(self) -> Optional[dict]:
        """The contents of the file, or the known-good copy.

        Returns ``None`` when there is nothing to read: no file, a file
        that cannot be read, or a file from a version this player does
        not know.  A file that cannot be read is set aside first, so
        that it is not lost.
        """
        if not self._file.is_file():
            logger.info(
                "No collections file at %s; starting empty", self._file
            )
            return None

        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(
                "Collections file unreadable (%s); setting it aside", exc
            )
            self._backup_corrupt()
            return self._recover()

        if not isinstance(data, dict):
            logger.warning(
                "Collections file is not a table; setting it aside"
            )
            self._backup_corrupt()
            return self._recover()

        version = data.get("schema_version", 0)
        if not isinstance(version, int) or version > SCHEMA_VERSION:
            logger.warning(
                "Collections schema version %r is not one this "
                "player knows; setting the file aside",
                version,
            )
            self._backup_corrupt()
            return self._recover()
        return data

    def _recover(self) -> Optional[dict]:
        """Read the known-good copy, if there is one."""
        good = self.good_path
        if not good.is_file():
            logger.warning(
                "No known-good collections to recover from; starting empty"
            )
            return None
        try:
            data = json.loads(good.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning(
                "The known-good collections could not be read either (%s); "
                "starting empty",
                exc,
            )
            return None
        if not isinstance(data, dict):
            logger.warning(
                "The known-good collections are not a table; starting empty"
            )
            return None
        logger.info("Recovered the collections from %s", good)
        return data

    def _backup_corrupt(self) -> None:
        """Set a file that could not be read aside, rather than losing it."""
        if not self._file.is_file():
            return
        backup = self._file.with_name(self._file.name + ".bak")
        try:
            shutil.copy2(self._file, backup)
            logger.info("Set the unreadable collections aside at %s", backup)
        except OSError as exc:
            logger.warning("Could not set the collections aside: %s", exc)

    # ---- Writing ----------------------------------------------------------

    def save(self) -> bool:
        """Write the collections out.

        The write is atomic, and the known-good copy is written from
        the file that was written successfully.  Returns whether the
        write worked; the collections are still in memory either way,
        so a disk that is full does not lose them.
        """
        with self._lock:
            data = {
                "schema_version": SCHEMA_VERSION,
                "favorites": [
                    {
                        "path": track.path,
                        "title": track.title,
                        "artist": track.artist,
                        "added": track.added,
                    }
                    for track in self._favorites
                ],
                "playlists": [
                    {
                        "id": playlist.id,
                        "name": playlist.name,
                        "created": playlist.created,
                        "tracks": [
                            {
                                "path": track.path,
                                "title": track.title,
                                "artist": track.artist,
                            }
                            for track in playlist.tracks
                        ],
                    }
                    for playlist in self._playlists
                ],
            }
            try:
                text = json.dumps(data, indent=2, ensure_ascii=False)
            except (TypeError, ValueError) as exc:  # pragma: no cover
                logger.error("Could not write the collections: %s", exc)
                return False

            if not self._write_text(self._file, text):
                return False
            # The file on disk is good, so it is worth keeping.
            self._write_text(self.good_path, text)
            return True

    def _write_text(self, target: Path, text: str) -> bool:
        """Write a file atomically, and say whether it worked."""
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            tmp = target.with_name(target.name + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            # os.replace is atomic on Windows and on POSIX, so the
            # file that is read is never half-written.
            os.replace(tmp, target)
            return True
        except Exception as exc:
            # OSError (disk full, permission), ValueError (bad path).
            # Logging is enough; the app must keep running.
            logger.error("Could not write %s: %s", target, exc)
            return False

    # ---- The favourites ---------------------------------------------------

    @property
    def favorites(self) -> list[FavoriteTrack]:
        """The favourites, in the order they were added."""
        return list(self._favorites)

    def is_favorite(self, path) -> bool:
        """Whether a file is in the favourites.

        The file may be given as the player's own track, or as a plain
        path.
        """
        key = normalize_path(path_of(path))
        if not key:
            return False
        return any(
            normalize_path(track.path) == key for track in self._favorites
        )

    def add_favorite(
        self, path, title: str = "", artist: str = ""
    ) -> bool:
        """Put a file in the favourites.

        Says whether it was added: a file that is already a favourite
        is not added twice.
        """
        key = normalize_path(path_of(path))
        if not key:
            return False
        for track in self._favorites:
            if normalize_path(track.path) == key:
                return False
        self._favorites.append(
            FavoriteTrack(
                path=display_path(path_of(path)),
                title=title,
                artist=artist,
                added=datetime.now(timezone.utc).isoformat(
                    timespec="seconds"
                ),
            )
        )
        return True

    def remove_favorite(self, path) -> bool:
        """Take a file out of the favourites.

        Says whether it was there to be taken out.
        """
        key = normalize_path(path_of(path))
        if not key:
            return False
        for index, track in enumerate(self._favorites):
            if normalize_path(track.path) == key:
                del self._favorites[index]
                return True
        return False

    def toggle_favorite(
        self, path, title: str = "", artist: str = ""
    ) -> bool:
        """Put a file in the favourites, or take it out.

        Says whether it is a favourite now.
        """
        if self.is_favorite(path):
            self.remove_favorite(path)
            return False
        self.add_favorite(path, title, artist)
        return True

    # ---- The named playlists ----------------------------------------------

    @property
    def playlists(self) -> list[SavedPlaylist]:
        """The named playlists, in the order they were made."""
        return list(self._playlists)

    def playlist(self, playlist_id: str) -> Optional[SavedPlaylist]:
        """The playlist with an id, if there is one."""
        for playlist in self._playlists:
            if playlist.id == playlist_id:
                return playlist
        return None

    def create_playlist(self, name: str, created: str = "") -> SavedPlaylist:
        """Make a new named playlist and say what it is."""
        if not created:
            created = datetime.now(timezone.utc).isoformat(timespec="seconds")
        playlist = SavedPlaylist(
            id=new_playlist_id(), name=name, created=created, tracks=[]
        )
        self._playlists.append(playlist)
        return playlist

    def rename_playlist(self, playlist_id: str, name: str) -> bool:
        """Give a playlist a new name.  Its id does not change."""
        playlist = self.playlist(playlist_id)
        if playlist is None:
            return False
        playlist.name = name
        return True

    def delete_playlist(self, playlist_id: str) -> bool:
        """Throw a playlist away."""
        for index, playlist in enumerate(self._playlists):
            if playlist.id == playlist_id:
                del self._playlists[index]
                return True
        return False

    def add_tracks(self, playlist_id: str, tracks) -> int:
        """Add tracks to a playlist.

        A file that is already in the playlist is not added twice: a
        saved playlist holds each file once, even though the queue in
        front of the player may hold it twice.

        A track may be given as the player's own track, or as a plain
        path; the file is what matters either way.

        Says how many were added.
        """
        playlist = self.playlist(playlist_id)
        if playlist is None:
            return 0
        present = {normalize_path(track.path) for track in playlist.tracks}
        added = 0
        for track in tracks:
            path = path_of(track)
            key = normalize_path(path)
            if not key or key in present:
                continue
            present.add(key)
            playlist.tracks.append(
                SavedTrack(
                    path=display_path(path),
                    title=_title_of(track),
                    artist=getattr(track, "artist", "") or "",
                )
            )
            added += 1
        return added

    def remove_tracks(self, playlist_id: str, paths) -> int:
        """Take tracks out of a playlist.  Says how many were taken out."""
        playlist = self.playlist(playlist_id)
        if playlist is None:
            return 0
        wanted = {normalize_path(path_of(path)) for path in paths}
        wanted.discard("")
        if not wanted:
            return 0
        before = len(playlist.tracks)
        playlist.tracks = [
            track
            for track in playlist.tracks
            if normalize_path(track.path) not in wanted
        ]
        return before - len(playlist.tracks)

    def reorder_tracks(self, playlist_id: str, order) -> bool:
        """Put a playlist's tracks in a new order.

        ``order`` is the paths of the tracks, in the order they should
        be in.  A path that is not in the playlist is ignored, and a
        track that is not mentioned keeps its place at the end.
        """
        playlist = self.playlist(playlist_id)
        if playlist is None:
            return False
        by_key: dict[str, SavedTrack] = {}
        for track in playlist.tracks:
            by_key.setdefault(normalize_path(track.path), track)
        wanted = [
            key
            for key in (normalize_path(path_of(path)) for path in order)
            if key in by_key
        ]
        seen: set[str] = set()
        ordered: list[SavedTrack] = []
        for key in wanted:
            if key in seen:
                continue
            seen.add(key)
            ordered.append(by_key[key])
        # Anything the order did not mention keeps its place at the end.
        for track in playlist.tracks:
            key = normalize_path(track.path)
            if key not in seen:
                seen.add(key)
                ordered.append(track)
        playlist.tracks = ordered
        return True


# ---- Reading the file ------------------------------------------------------


def _as_text(value) -> str:
    """A piece of text, or nothing."""
    return value if isinstance(value, str) else ""


def _title_of(track) -> str:
    """A track's title, falling back on its file's name.

    A track that carries no title of its own is still worth keeping:
    the name of the file is what the player would have shown.
    """
    title = getattr(track, "title", "") or ""
    if title:
        return title
    path = path_of(track)
    if not path:
        return ""
    try:
        return Path(path).stem
    except (TypeError, ValueError):  # pragma: no cover - defensive
        return ""


def _read_favorites(value) -> list[FavoriteTrack]:
    """The favourites in a file, skipping anything that is not one."""
    if not isinstance(value, list):
        return []
    favorites: list[FavoriteTrack] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            continue
        path = _as_text(item.get("path"))
        key = normalize_path(path)
        if not key or key in seen:
            continue
        seen.add(key)
        favorites.append(
            FavoriteTrack(
                path=path,
                title=_as_text(item.get("title")),
                artist=_as_text(item.get("artist")),
                added=_as_text(item.get("added")),
            )
        )
    return favorites


def _read_playlists(value) -> list[SavedPlaylist]:
    """The named playlists in a file, skipping anything that is not one."""
    if not isinstance(value, list):
        return []
    playlists: list[SavedPlaylist] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict):
            continue
        playlist_id = _as_text(item.get("id"))
        name = _as_text(item.get("name"))
        if not playlist_id or playlist_id in seen:
            continue
        seen.add(playlist_id)
        tracks: list[SavedTrack] = []
        track_keys: set[str] = set()
        raw_tracks = item.get("tracks")
        if isinstance(raw_tracks, list):
            for track in raw_tracks:
                if not isinstance(track, dict):
                    continue
                path = _as_text(track.get("path"))
                key = normalize_path(path)
                if not key or key in track_keys:
                    continue
                track_keys.add(key)
                tracks.append(
                    SavedTrack(
                        path=path,
                        title=_as_text(track.get("title")),
                        artist=_as_text(track.get("artist")),
                    )
                )
        playlists.append(
            SavedPlaylist(
                id=playlist_id,
                name=name,
                created=_as_text(item.get("created")),
                tracks=tracks,
            )
        )
    return playlists


# ---- Where the file lives --------------------------------------------------


def default_collections_path() -> Path:
    """Resolve the platform-appropriate collections path.

    Windows: ``%APPDATA%\\OldSkulPlayer\\collections.json``.
    Other: ``~/.config/OldSkulPlayer/collections.json`` (fallback only).

    ``OLDSKUL_CONFIG_DIR`` overrides the folder, so that a portable
    install - or a test that must not touch the real collections -
    can say where the file is.
    """
    override = os.environ.get("OLDSKUL_CONFIG_DIR")
    if override:
        return Path(override) / COLLECTIONS_FILENAME
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "OldSkulPlayer" / COLLECTIONS_FILENAME
    return Path.home() / ".config" / "OldSkulPlayer" / COLLECTIONS_FILENAME


def collections_path_for(config_path) -> Path:
    """The collections file that belongs beside a settings file.

    The collections are kept in a file of their own, but in the same
    folder as the settings, so that the two travel together and a
    portable install is one folder.
    """
    return Path(config_path).with_name(COLLECTIONS_FILENAME)
