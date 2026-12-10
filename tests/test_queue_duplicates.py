"""Tests for the queue's repeated copies.

The queue may hold the same file twice - that is a queue, and a queue
may repeat itself.  But a file that is in it twice by accident is not
what anyone meant, and it should not be a mystery either.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.audio.player import Track
from oldskul.playlist.model import Playlist
from oldskul.ui.playlist_actions import PlaylistActions

FIXTURE = Path(__file__).parent / "fixtures" / "tone_1khz.wav"
OTHER = Path(__file__).parent / "fixtures" / "envelope_1khz.wav"


def a_track(path, title="A song"):
    """A track, as the player holds one."""
    return Track(path=Path(path), title=title)


@pytest.fixture
def engine(fake_qt):
    """A real engine over a mocked player."""
    from oldskul.audio.player import AudioEngine

    fake_player, _ = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False
    return AudioEngine()


@pytest.fixture
def queue():
    """A queue with one track in it."""
    playlist = Playlist()
    playlist.append(a_track(FIXTURE))
    return playlist


# ---- Saying so ------------------------------------------------------------


def test_the_queue_says_how_many_were_already_there(queue, engine):
    """Adding a folder that is already in the queue is worth saying."""
    actions = PlaylistActions(queue, engine)

    assert actions.count_present([FIXTURE]) == 1
    assert actions.count_present([OTHER]) == 0
    assert actions.count_present([FIXTURE, OTHER]) == 1


def test_the_same_file_in_two_ways_counts_as_one(queue, engine):
    """The count is by the file, not by how it was written down."""
    actions = PlaylistActions(queue, engine)

    assert actions.count_present([str(FIXTURE).replace("\\", "/")]) == 1


def test_an_empty_path_is_not_in_the_queue(queue, engine):
    """Nothing is not something."""
    actions = PlaylistActions(queue, engine)

    assert actions.count_present([""]) == 0


# ---- The repeated copies ----------------------------------------------------


def test_the_repeated_copies_are_found(queue, engine):
    """The rows that hold a file the queue already holds."""
    actions = PlaylistActions(queue, engine)
    queue.append(a_track(FIXTURE))  # the same file, again
    queue.append(a_track(OTHER))

    assert actions.duplicate_rows() == [1]


def test_the_first_copy_is_the_one_that_is_kept(queue, engine):
    """Taking the duplicates out leaves one of each file."""
    actions = PlaylistActions(queue, engine)
    queue.append(a_track(FIXTURE))
    queue.append(a_track(OTHER))
    queue.append(a_track(FIXTURE))

    removed = actions.remove_duplicates()

    assert removed == 2
    assert [t.path for t in queue] == [FIXTURE, OTHER]


def test_removing_the_duplicates_keeps_the_music_playing(queue, engine):
    """The track that is playing stays the track that is playing.

    The first copy of the file is still there, so the music does not
    stop - and the cursor follows the track.
    """
    actions = PlaylistActions(queue, engine)
    queue.append(a_track(FIXTURE))
    queue.append(a_track(OTHER))
    engine.load(FIXTURE)

    actions.remove_duplicates()

    assert engine.current_track().path == FIXTURE
    assert engine.current_track() is not None
    assert queue.current_index == 0


def test_a_queue_with_no_duplicates_is_left_alone(queue, engine):
    """Nothing to do is nothing done."""
    actions = PlaylistActions(queue, engine)
    queue.append(a_track(OTHER))

    assert actions.remove_duplicates() == 0
    assert len(queue) == 2


def test_the_same_file_twice_may_be_wanted(queue, engine):
    """The queue may repeat itself; it is only the accident that is
    cleaned up, and only when the user asks.
    """
    actions = PlaylistActions(queue, engine)
    queue.append(a_track(FIXTURE))

    # Nothing has asked for the duplicates to be taken out.
    assert len(queue) == 2
    assert actions.duplicate_rows() == [1]
