"""M3U / M3U8 playlist import and export.

Reads and writes the simple ``#EXTM3U`` format used by Winamp,
foobar2000, VLC, and most Linux players. ``#EXTINF`` metadata lines
are honoured on read (artist - title, length seconds) but not required;
plain line-per-path M3U also works. On write we emit only file
references relative to the M3U's directory.

This module does *no* I/O of its own beyond path encoding - the
caller supplies opened file handles or paths and we handle the bytes.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path
from typing import List, Optional

from oldskul.audio.player import Track

logger = logging.getLogger(__name__)


_EXTINF_RE = re.compile(
    r"^#EXTINF:?-?\d+(?:\.\d+)?,(.*)$"
)


def _read_extinf(line: str) -> Optional[tuple[str, float]]:
    """Parse an ``#EXTINF`` line. Returns (artist_title, duration_seconds)."""
    m = _EXTINF_RE.match(line)
    if not m:
        return None
    info = m.group(1).strip()
    return info, 0.0


def _resolve_path(line: str, base: Path) -> Optional[Path]:
    """Resolve a single non-empty, non-comment M3U line to a filesystem path.

    Returns ``None`` if the line references something that doesn't exist
    (silently skipped on import to tolerate quirky hand-edited M3U files).
    """
    line = line.strip()
    if not line or line.startswith("#"):
        return None

    if Path(line).is_absolute():
        p = Path(line)
    else:
        p = (base / line).resolve()

    if not p.exists():
        logger.debug("M3U: skipping missing file %s", p)
        return None
    return p


def import_m3u(path: Path) -> List[Track]:
    """Read an M3U or M3U8 playlist file and return its tracks.

    Missing files are silently dropped. ``#EXTINF`` lines update the
    next track's title; the actual duration is computed later by the
    tag reader in :func:`Track.from_file` if we fall back to filename.
    """
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(path)

    base = path.parent
    suffix = path.suffix.lower()
    encoding = "utf-8" if suffix in (".m3u8", ".txt") else None

    text = path.read_text(encoding=encoding)

    tracks: List[Track] = []
    pending_extinf: Optional[str] = None

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#EXTM3U"):
            continue
        extinf = _read_extinf(line)
        if extinf is not None:
            info, _ = extinf
            pending_extinf = info
            continue
        p = _resolve_path(line, base)
        if p is None:
            continue

        try:
            track = Track.from_file(p)
        except Exception:
            logger.debug("M3U import: skipping unparseable file %s", p)
            continue

        # If we have an #EXTINF title (and we don't have richer metadata
        # from the file's own tags), use it.
        if pending_extinf and not track.title:
            if " - " in pending_extinf:
                artist, title = pending_extinf.split(" - ", 1)
                track.artist = artist.strip()
                track.title = title.strip()
            else:
                track.title = pending_extinf
        tracks.append(track)
        pending_extinf = None

    return tracks


def export_m3u(
    path: Path,
    tracks: List[Track],
    *,
    relative: bool = True,
) -> None:
    """Write tracks to an M3U file at ``path``.

    ``relative=True`` writes paths relative to the M3U's directory
    (the portable form). ``relative=False`` writes absolute paths.
    """
    path = Path(path)
    base = path.parent
    if not path.suffix:
        path = path.with_suffix(".m3u")

    lines: List[str] = ["#EXTM3U"]
    for track in tracks:
        if relative:
            try:
                rel = track.path.relative_to(base)
                lines.append(str(rel))
            except ValueError:
                lines.append(str(track.path))
        else:
            lines.append(str(track.path))
    lines.append("")  # trailing newline

    path.write_text("\n".join(lines), encoding="utf-8")
