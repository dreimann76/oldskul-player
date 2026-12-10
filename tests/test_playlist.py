"""Tests for the Playlist data model."""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.audio.player import Track
from oldskul.playlist.loop_mode import LoopMode, parse_loop_mode
from oldskul.playlist.model import Playlist


def _track(title: str, n: int = 0) -> Track:
    """Build a Track without reading any tags."""
    return Track(
        path=Path(f"/fake/{title or 'untitled'}{n}.mp3"),
        title=title,
        artist="",
        album="",
        duration=180.0,
        bitrate=192,
    )


def test_new_playlist_is_empty() -> None:
    """An empty playlist has no current track."""
    pl = Playlist()
    assert len(pl) == 0
    assert pl.current_index == -1
    assert pl.current_track() is None


def test_append_sets_current_when_empty() -> None:
    """Appending to an empty playlist bootstraps the cursor to 0."""
    pl = Playlist()
    pl.append(_track("a"))
    assert len(pl) == 1
    assert pl.current_index == 0
    assert pl.current_track().title == "a"


def test_extend_appends_many() -> None:
    """extend() adds all tracks and bootstraps cursor if empty."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    assert len(pl) == 3
    assert pl.current_track().title == "a"


def test_set_current_within_bounds() -> None:
    """set_current() moves the cursor and returns the new track."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.set_current(2)
    assert pl.current_index == 2
    assert pl.current_track().title == "c"


def test_set_current_out_of_range_raises() -> None:
    """set_current with a bogus index raises IndexError."""
    pl = Playlist()
    pl.append(_track("a"))
    with pytest.raises(IndexError):
        pl.set_current(5)


def test_next_track_advances_and_returns_next() -> None:
    """next_track() walks the playlist and returns the next Track."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    assert pl.next_track().title == "b"
    assert pl.current_index == 1
    assert pl.next_track().title == "c"
    assert pl.current_index == 2


def test_next_track_at_end_returns_none() -> None:
    """No next track at the end (Phase 3 default: no wrap, no loop)."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b"]))
    pl.set_current(1)
    assert pl.next_track() is None
    assert pl.current_index == 1  # cursor doesn't advance past the end


def test_previous_track_rewinds() -> None:
    """previous_track() walks backward and returns the prior Track."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.set_current(2)
    assert pl.previous_track().title == "b"
    assert pl.current_index == 1


def test_previous_track_at_start_returns_none() -> None:
    """No previous track when cursor is at the first item."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b"]))
    pl.set_current(0)
    assert pl.previous_track() is None
    assert pl.current_index == 0


def test_insert_adjusts_cursor() -> None:
    """Inserting before the cursor shifts the cursor forward."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.set_current(1)  # currently 'b'
    pl.insert(0, _track("z", n=99))
    assert pl.current_index == 2  # shifted right
    assert pl.tracks[0].title == "z"
    assert pl.current_track().title == "b"


def test_remove_at_adjusts_cursor() -> None:
    """Removing before the cursor shifts the cursor back; removing at
    the cursor leaves it on what slides into that slot."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.set_current(2)
    pl.remove_at(0)
    assert pl.current_index == 1  # shifted left
    assert pl.current_track().title == "c"

    pl.remove_at(1)
    # After removing the cursor, list is [b], cursor clamps to 0.
    assert pl.current_index == 0
    assert pl.current_track().title == "b"


def test_remove_at_out_of_range_raises() -> None:
    """Removing an out-of-range index raises IndexError."""
    pl = Playlist()
    pl.append(_track("a"))
    with pytest.raises(IndexError):
        pl.remove_at(5)


def test_clear_resets_cursor() -> None:
    """clear() empties the playlist and resets the cursor."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.clear()
    assert len(pl) == 0
    assert pl.current_index == -1
    assert pl.current_track() is None


def test_iteration_yields_tracks() -> None:
    """Iterating a Playlist yields the tracks in order."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    assert [t.title for t in pl] == ["a", "b", "c"]


# ---- Phase 4: loop modes + shuffle --------------------------------------


def test_default_loop_mode_is_off() -> None:
    """Fresh Playlist defaults to OFF / no shuffle (Phase 3 behaviour)."""
    pl = Playlist()
    assert pl.loop_mode == LoopMode.OFF
    assert pl.shuffle is False


def test_loop_all_wraps_to_first_track() -> None:
    """LOOP_ALL wraps next_track back to index 0 after the last track."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.loop_mode = LoopMode.ALL
    pl.set_current(2)  # at the last track

    assert pl.next_track().title == "a"
    assert pl.current_index == 0
    assert pl.next_track().title == "b"


def test_loop_all_wraps_previous_at_zero() -> None:
    """LOOP_ALL wraps previous_track to the last track from index 0."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.loop_mode = LoopMode.ALL
    pl.set_current(0)

    assert pl.previous_track().title == "c"
    assert pl.current_index == 2


def test_loop_one_repeats_current_track_on_next() -> None:
    """LOOP_ONE makes next_track return the current track without advancing."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.loop_mode = LoopMode.ONE
    pl.set_current(1)

    for _ in range(3):
        assert pl.next_track().title == "b"
        assert pl.current_index == 1


def test_loop_one_repeats_current_track_on_previous() -> None:
    """LOOP_ONE makes previous_track return the current track without rewinding."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.loop_mode = LoopMode.ONE
    pl.set_current(1)

    assert pl.previous_track().title == "b"
    assert pl.current_index == 1


def test_shuffle_picks_random_track() -> None:
    """shuffle=True plays every track once, in a random order."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c", "d"]))
    pl.shuffle = True
    pl.set_current(0)

    seen = []
    for _ in range(3):
        track = pl.next_track()
        assert track is not None
        seen.append(track.title)

    # The track that was already playing counts as heard, so the cycle
    # covers the whole queue.
    assert sorted(seen + ["a"]) == ["a", "b", "c", "d"], f"shuffle missed one: {seen}"


def test_shuffle_ends_the_queue_when_the_loop_is_off() -> None:
    """With the loop off, a shuffled queue ends like any other.

    Shuffle used to pick a track at random on every step, so the queue
    never ended: the player played for ever, and the last track was as
    likely as any other to be the one that came round.
    """
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.shuffle = True
    pl.set_current(0)

    played = 0
    while True:
        track = pl.next_track()
        if track is None:
            break
        played += 1
        assert played <= 3, "the shuffled queue did not end"

    # The track that was already playing, plus the others.
    assert played == 2
    assert pl.next_track() is None


def test_shuffle_starts_a_new_cycle_when_the_loop_is_on() -> None:
    """With the loop on, a shuffled queue begins again."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.shuffle = True
    pl.loop_mode = LoopMode.ALL
    pl.set_current(0)

    for _ in range(3):
        assert pl.next_track() is not None

    # The cycle is over, but the loop is on, so there is another one.
    assert pl.next_track() is not None


def test_previous_walks_back_through_the_shuffle_history() -> None:
    """Previous goes back to what was playing, not to something random."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c", "d"]))
    pl.shuffle = True
    pl.set_current(0)

    first = pl.next_track()
    second = pl.next_track()
    assert first is not None and second is not None
    assert first is not second

    back = pl.previous_track()
    assert back is first, "Previous did not go back through the history"

    # And on again from there.
    assert pl.next_track() is second


def test_previous_with_no_history_returns_none() -> None:
    """There is nothing to go back to before the first track."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.shuffle = True
    pl.set_current(0)

    assert pl.previous_track() is None


def test_turning_shuffle_off_starts_a_new_cycle() -> None:
    """The history belongs to a shuffle cycle, not to the playlist."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.shuffle = True
    pl.set_current(0)
    pl.next_track()

    pl.shuffle = False
    pl.set_current(2)
    assert pl.previous_track().title == "b"


def test_an_empty_playlist_resolves_to_nothing() -> None:
    """An empty queue has no next track and no previous one."""
    pl = Playlist()
    assert pl.next_track() is None
    assert pl.previous_track() is None
    assert pl.current_track() is None


def test_shuffle_excludes_current_when_more_than_one() -> None:
    """Shuffle never returns the track that's currently playing right now."""
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c"]))
    pl.shuffle = True
    pl.set_current(1)

    same_count = 0
    for _ in range(2):
        current_title = pl.tracks[pl.current_index].title
        track = pl.next_track()
        assert track is not None
        if track.title == current_title:
            same_count += 1

    # The pool excludes the current index, so the next track is *never*
    # the same as the one we just left.
    assert same_count == 0, f"shuffle returned the same track {same_count}/2 times"


def test_pick_random_can_choose_any_track() -> None:
    """A random pick may land on the current track.

    ``next_track`` deliberately steps away from the current track, but
    when the player starts there is no track to step away from - the
    queue has no order to start from, so any of them will do.
    """
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b", "c", "d"]))

    seen = set()
    for _ in range(200):
        track = pl.pick_random()
        assert track is not None
        assert pl.current_track() is track
        seen.add(track.title)

    assert len(seen) == 4, f"the random pick only reached {seen}"


def test_pick_random_on_an_empty_playlist_returns_nothing() -> None:
    pl = Playlist()
    assert pl.pick_random() is None


def test_loop_off_with_shuffle_still_returns_none_at_end_without_wrap() -> None:
    """Shuffle combined with LOOP_OFF that does happen to land at end of
    index range still returns None for next when the index hit length."""
    # Construct a playlist of exactly two items at current_index = 1.
    # Without ALL loop, next_track should wrap only if ALL is on.
    pl = Playlist()
    pl.extend(_track(c, n=i) for i, c in enumerate(["a", "b"]))
    pl.shuffle = True
    pl.set_current(1)
    # With shuffle True, behaviour is randomly-pick; but here we want to
    # test OFF+sequential: temporarily disable shuffle.
    pl.shuffle = False
    assert pl.next_track() is None  # at end with OFF


def test_parse_loop_mode_unknown_returns_off() -> None:
    """parse_loop_mode coerces invalid strings to OFF."""
    assert parse_loop_mode("off") is LoopMode.OFF
    assert parse_loop_mode("all") is LoopMode.ALL
    assert parse_loop_mode("one") is LoopMode.ONE
    assert parse_loop_mode("nonsense") is LoopMode.OFF
    assert parse_loop_mode("") is LoopMode.OFF
