"""Playback loop modes for :class:`oldskul.playlist.model.Playlist`.

- ``OFF``  - sequential; stops at the end (Phase 3 default).
- ``ALL``  - sequential with wrap-around at the end.
- ``ONE``  - repeat the current track. ``next_track`` /
  ``previous_track`` both return the current track without
  advancing the cursor. Actual end-of-track looping is the
  audio engine's job.

The enum values are stored as plain strings so they survive JSON
serialisation without an enum-aware codec.
"""

from __future__ import annotations

import enum


class LoopMode(enum.Enum):
    OFF = "off"
    ALL = "all"
    ONE = "one"


#: String set used by Settings validation.
VALID_LOOP_MODES: frozenset[str] = frozenset(m.value for m in LoopMode)


def parse_loop_mode(raw: str) -> LoopMode:
    """Coerce a string to a LoopMode; unknown values default to OFF."""
    try:
        return LoopMode(raw)
    except ValueError:
        return LoopMode.OFF
