"""Folder scan for audio files.

Discovers .mp3 / .wav / .flac files under a given directory and turns
each into a :class:`oldskul.audio.player.Track`.

Recursive scans use :func:`pathlib.Path.rglob`. Returns tracks in a
deterministic order (sorted by path). The metadata read is
best-effort - any file that cannot be opened is skipped with a log
line rather than raising.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, Iterator, List, Optional

from oldskul.audio.player import Track

logger = logging.getLogger(__name__)

_AUDIO_SUFFIXES = {".mp3", ".wav", ".flac"}

#: The suffixes the player will accept.
AUDIO_SUFFIXES = frozenset(_AUDIO_SUFFIXES)


def is_audio_file(path) -> bool:
    """Whether a path looks like a file of music the player can read."""
    return Path(path).suffix.lower() in _AUDIO_SUFFIXES


def _iter_audio_files(root: Path, recursive: bool) -> Iterator[Path]:
    if recursive:
        yield from (p for p in root.rglob("*") if p.suffix.lower() in _AUDIO_SUFFIXES)
    else:
        yield from (
            p for p in root.iterdir() if p.is_file() and p.suffix.lower() in _AUDIO_SUFFIXES
        )


def scan_folder(
    root: Path,
    *,
    recursive: bool = False,
    cancelled: Optional[Callable[[], bool]] = None,
) -> List[Track]:
    """Return a sorted list of :class:`Track`s under ``root``.

    Skips unreadable files. Symlinks are followed by rglob.

    ``cancelled`` is asked between files, and the scan stops when it
    says yes - so that a scan of a very large folder can be given up
    on. What has been found by then is still returned.
    """
    root = Path(root)
    if not root.exists():
        raise FileNotFoundError(root)
    if not root.is_dir():
        raise NotADirectoryError(root)

    paths = sorted(_iter_audio_files(root, recursive), key=lambda p: str(p).lower())
    tracks: List[Track] = []
    for index, p in enumerate(paths):
        if cancelled is not None and index % 32 == 0 and cancelled():
            logger.info("The scan of %s was stopped early", root)
            break
        try:
            tracks.append(Track.from_file(p))
        except Exception as exc:
            logger.debug("scan_folder: skipping %s (%s)", p, exc)
            continue
    return tracks
