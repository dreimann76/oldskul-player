"""Playlist data model (Phase 4: loop modes + shuffle).

:class:`Playlist` is an ordered collection of :class:`Track` objects
with a single "currently playing" cursor and optional playback modes.

Playback modes (Phase 4):
- :attr:`loop_mode` (``LoopMode.OFF`` / ``ALL`` / ``ONE``)
- :attr:`shuffle` (bool, plays the tracks in a random order - each one
  once before the queue ends, unless the loop is on, in which case a new
  cycle begins).

Shuffle keeps a **history** of what has been played, so that Previous
walks back through it rather than picking something at random. The
history and the "already played" list belong to a shuffle cycle: they
are cleared when shuffle is turned on or off, and when the playlist is
altered in a way that moves the tracks around.

The audio engine consults :meth:`next_track` / :meth:`previous_track`
to resolve playback transitions.
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from typing import Iterable, Iterator, List, Optional

from oldskul.audio.player import Track

from .loop_mode import LoopMode

logger = logging.getLogger(__name__)


@dataclass
class Playlist:
    """An ordered, mutable playlist with a current-track cursor."""

    tracks: List[Track] = field(default_factory=list)
    current_index: int = -1
    loop_mode: LoopMode = LoopMode.OFF
    shuffle: bool = False

    #: The indices visited in this shuffle cycle, oldest first. The
    #: current track is the last one.
    _history: List[int] = field(default_factory=list, repr=False, compare=False)
    #: The indices already played in this shuffle cycle.
    _played: List[int] = field(default_factory=list, repr=False, compare=False)
    #: Whether the shuffle bookkeeping matches the shuffle flag.
    _shuffle_on: bool = field(default=False, repr=False, compare=False)
    #: Where in the history the current track is.
    _history_pos: int = field(default=-1, repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.current_index < -1 or self.current_index >= len(self.tracks):
            if self.tracks:
                self.current_index = 0
            else:
                self.current_index = -1

    # ---- Mutation ------------------------------------------------------

    def append(self, track: Track) -> None:
        self.tracks.append(track)
        if self.current_index == -1:
            self.current_index = 0

    def extend(self, tracks: Iterable[Track]) -> None:
        new_tracks = list(tracks)
        if not new_tracks:
            return
        self.tracks.extend(new_tracks)
        if self.current_index == -1:
            self.current_index = 0

    def insert(self, index: int, track: Track) -> None:
        """Insert ``track`` at ``index``. Cursor adjusts accordingly."""
        was_empty = len(self.tracks) == 0
        self.tracks.insert(index, track)
        if was_empty:
            self.current_index = 0
        elif self.current_index >= index:
            self.current_index += 1
        # The tracks moved, so the shuffle bookkeeping no longer points
        # at the right ones.
        self._reset_shuffle_state()

    def remove_at(self, index: int) -> None:
        """Remove the track at ``index``. Cursor adjusts accordingly."""
        if index < 0 or index >= len(self.tracks):
            raise IndexError(f"playlist index {index} out of range")
        del self.tracks[index]
        if not self.tracks:
            self.current_index = -1
        elif index < self.current_index:
            self.current_index -= 1
        elif index == self.current_index:
            if self.current_index >= len(self.tracks):
                self.current_index = len(self.tracks) - 1
        # The tracks moved, so the shuffle bookkeeping no longer points
        # at the right ones.
        self._reset_shuffle_state()

    def clear(self) -> None:
        self.tracks.clear()
        self.current_index = -1
        self._reset_shuffle_state()

    # ---- Cursor --------------------------------------------------------

    def current_track(self) -> Optional[Track]:
        if 0 <= self.current_index < len(self.tracks):
            return self.tracks[self.current_index]
        return None

    def set_current(self, index: int) -> Track:
        if index < 0 or index >= len(self.tracks):
            raise IndexError(f"playlist index {index} out of range")
        self.current_index = index
        self._sync_shuffle()
        self._remember(index)
        return self.tracks[index]

    # ---- Shuffle bookkeeping ---------------------------------------------

    def _reset_shuffle_state(self) -> None:
        """Forget the shuffle history and the tracks already played."""
        self._history.clear()
        self._played.clear()
        self._history_pos = -1
        self._shuffle_on = self.shuffle

    def _sync_shuffle(self) -> None:
        """Keep the shuffle bookkeeping in step with the shuffle flag.

        Turning shuffle on or off starts a new cycle: what has been
        played says nothing about what should be played next.
        """
        if self._shuffle_on == self.shuffle:
            return
        self._reset_shuffle_state()

    def _remember(self, index: int) -> None:
        """Record a track as visited, when shuffle is on.

        A new track cuts the history short: what came after it is no
        longer the way forward, so stepping back and then on again
        returns to where the user was.
        """
        if not self.shuffle:
            return
        del self._history[self._history_pos + 1:]
        self._history.append(index)
        self._history_pos = len(self._history) - 1
        if index not in self._played:
            self._played.append(index)

    def _pick_unplayed(self, count: int) -> Optional[int]:
        """A random index that has not been played in this cycle.

        The current track is avoided where there is a choice, but it is
        not excluded outright: a queue of one track would otherwise
        have nothing to play.
        """
        unplayed = [i for i in range(count) if i not in self._played]
        if not unplayed:
            return None
        pool = [i for i in unplayed if i != self.current_index]
        if not pool:
            pool = unplayed
        return random.choice(pool)

    def pick_random(self) -> Optional[Track]:
        """Choose a track at random and make it the current one.

        Unlike :meth:`next_track`, this can pick *any* track, including
        the one that is already current - which is what shuffle means
        when the player starts and there is no track to step away from.
        """
        if not self.tracks:
            return None
        self._sync_shuffle()
        self.current_index = random.randrange(len(self.tracks))
        self._remember(self.current_index)
        return self.tracks[self.current_index]

    def next_track(self) -> Optional[Track]:
        """Return the next track and advance the cursor.

        Behaviour by mode:
        - ``OFF``: sequential, stops at end (returns ``None``).
        - ``ALL``: sequential, wraps to index 0 at the end.
        - ``ONE``: returns the current track without advancing.

        With ``shuffle=True`` the tracks are played in a random order,
        each one once. When they have all been played the queue ends -
        unless the loop is on, in which case a new cycle begins.
        """
        if not self.tracks:
            return None
        self._sync_shuffle()

        if self.loop_mode == LoopMode.ONE:
            if self.current_index < 0:
                self.current_index = 0
            return self.tracks[self.current_index]

        if self.current_index < 0:
            self.current_index = 0
            self._remember(0)
            return self.tracks[0]

        n = len(self.tracks)
        if self.shuffle and n > 1:
            # Forward through the history first: if the user has stepped
            # back, Next returns to where they came from.
            if self._history_pos < len(self._history) - 1:
                self._history_pos += 1
                index = self._history[self._history_pos]
                self.current_index = index
                return self.tracks[index]
            index = self._pick_unplayed(n)
            if index is None:
                # Every track has been played. With the loop off the
                # queue ends; with the loop on, a new cycle begins.
                if self.loop_mode != LoopMode.ALL:
                    logger.info("Shuffle cycle finished; the queue ends")
                    return None
                self._played.clear()
                index = self._pick_unplayed(n)
                if index is None:
                    return None
            self.current_index = index
            self._remember(index)
            return self.tracks[index]

        nxt = self.current_index + 1
        if nxt >= n:
            if self.loop_mode == LoopMode.ALL:
                nxt = 0
            else:
                return None
        self.current_index = nxt
        return self.tracks[nxt]

    def previous_track(self) -> Optional[Track]:
        """Return the previous track and rewind the cursor.

        Behaviour by mode:
        - ``OFF``: walk back; ``None`` at the first track.
        - ``ALL``: walk back; wraps to the last track at index 0.
        - ``ONE``: returns the current track (same as :meth:`next_track`).

        With ``shuffle=True`` it walks back through the history of what
        has been played, rather than picking something at random: the
        track before this one is the one that was playing before it.
        """
        if not self.tracks:
            return None
        self._sync_shuffle()

        if self.loop_mode == LoopMode.ONE:
            if self.current_index < 0:
                self.current_index = 0
            return self.tracks[self.current_index]

        n = len(self.tracks)

        if self.shuffle and n > 1:
            # Back through what has been played.
            if self._history_pos > 0:
                self._history_pos -= 1
                index = self._history[self._history_pos]
                self.current_index = index
                return self.tracks[index]
            if self.loop_mode == LoopMode.ALL:
                index = self._pick_unplayed(n)
                if index is not None:
                    self.current_index = index
                    self._remember(index)
                    return self.tracks[index]
            return None

        if self.current_index <= 0:
            if self.loop_mode == LoopMode.ALL:
                self.current_index = n - 1
                return self.tracks[self.current_index]
            return None

        self.current_index -= 1
        return self.tracks[self.current_index]

    # ---- Inspection ----------------------------------------------------

    def __len__(self) -> int:
        return len(self.tracks)

    def __iter__(self) -> Iterator[Track]:
        return iter(self.tracks)

    def __getitem__(self, index: int) -> Track:
        return self.tracks[index]
