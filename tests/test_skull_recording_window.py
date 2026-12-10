"""Tests for recording from the Skull Relic window.

The recorder is tested on its own elsewhere.  These are about the
window's side of it: that a recording keeps working when the skull is
not on the screen, that a recording with no sound is the user's
decision to keep, and that a second recording works after the first.
"""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from oldskul.skull.recording import FRAME_RATE, RecordingError


@pytest.fixture
def skull(qapp, fake_qt, classic_theme, tmp_path, monkeypatch):
    """A Skull Relic window whose recorder never touches the disk."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    fake_player, fake_audio = fake_qt
    fake_player.source.return_value.isEmpty.return_value = False

    window = SkullPlayerWindow(engine := AudioEngine(), Playlist(),
                                theme=classic_theme)
    window.engine = engine

    # The recorder is replaced with one that keeps its pictures in
    # memory, so that the tests do not need an encoder.
    class MemoryRecorder:
        """A recorder that counts frames and remembers them."""

        def __init__(self) -> None:
            self.frames_seen = 0
            self.recording = False
            self.sound = True
            self.stopped = 0
            self.cancelled = 0
            self.allow_silent = None
            self.dropped = 0
            self.notes_seen: list[str] = []

        def is_recording(self) -> bool:
            return self.recording

        def start(self) -> None:
            self.recording = True
            self.frames_seen = 0

        def capture(self, picture) -> None:
            self.frames_seen += 1

        def has_sound(self) -> bool:
            return self.sound

        def has_music(self) -> bool:
            return self.sound

        def dropped_events(self) -> int:
            return self.dropped

        def notes(self) -> list[str]:
            return list(self.notes_seen)

        def stop(self, allow_silent: bool = False):
            self.recording = False
            self.stopped += 1
            self.allow_silent = allow_silent
            return Path("demo.mp4")

        def cancel(self) -> None:
            self.recording = False
            self.cancelled += 1

        def frames(self) -> int:
            return self.frames_seen

        def elapsed(self) -> float:
            return 1.0

        def playback_broke(self):
            return None

    recorder = MemoryRecorder()
    window._recorder = recorder
    window.recorder = recorder

    # The window's own dialogs are modal, and a test cannot answer
    # one.  They are recorded instead of being shown.
    window.offered = []
    monkeypatch.setattr(
        window,
        "_offer_the_recording",
        lambda path, silent=False, music=True, dropped=0, notes=None:
        window.offered.append((path, silent, music, dropped, notes)),
    )
    yield window
    window.close()


# ---- A hidden skull ---------------------------------------------------------


def test_a_hidden_skull_still_gives_the_recorder_pictures(skull) -> None:
    """A window that is not on the screen is not painted at all.

    The pictures a recording is made of come from the paint event, and
    a hidden window has none - so the picture is asked for instead.
    """
    skull.show()
    skull.recorder.start()
    skull.hide()

    for _ in range(5):
        skull._on_relic_tick()

    assert skull.recorder.frames_seen > 0, "the recording got no pictures"


def test_a_visible_skull_gives_the_recorder_pictures(skull, qapp) -> None:
    """The ordinary case: the window is painted, and the frames come."""
    skull.show()
    skull.recorder.start()

    for _ in range(5):
        skull._on_relic_tick()
        qapp.processEvents()

    assert skull.recorder.frames_seen > 0


# ---- A recording with no sound ----------------------------------------------


def test_a_silent_recording_is_kept_only_when_it_is_wanted(
    skull, monkeypatch
) -> None:
    """The user is asked, and the answer is what happens."""
    asked = []
    monkeypatch.setattr(
        skull,
        "_confirm_silent_recording",
        lambda: asked.append(True) or True,
    )
    skull.recorder.sound = False
    skull.recorder.start()
    skull._finish_recording(None)

    assert asked, "the user was not asked"
    assert skull.recorder.stopped == 1
    assert skull.recorder.allow_silent is True


def test_a_silent_recording_is_thrown_away_when_it_is_not_wanted(
    skull, monkeypatch
) -> None:
    """A file the user did not ask for is not left to be found."""
    monkeypatch.setattr(
        skull, "_confirm_silent_recording", lambda: False
    )
    skull.recorder.sound = False
    skull.recorder.start()
    skull._finish_recording(None)

    assert skull.recorder.cancelled == 1
    assert skull.recorder.stopped == 0, "it was saved anyway"


def test_a_recording_with_sound_is_not_asked_about(skull, monkeypatch) -> None:
    """A recording with a sound in it is not a question."""
    asked = []
    monkeypatch.setattr(
        skull,
        "_confirm_silent_recording",
        lambda: asked.append(True) or True,
    )
    skull.recorder.sound = True
    skull.recorder.start()
    skull._finish_recording(None)

    assert not asked, "the user was asked about nothing"
    assert skull.recorder.stopped == 1
    assert skull.recorder.allow_silent is False


def test_a_sound_that_was_left_out_is_said_so(skull) -> None:
    """A sound that is quietly not in the file is one the player
    cannot account for, so the number is reported."""
    skull.recorder.dropped = 2
    skull.recorder.start()
    skull._finish_recording(None)

    assert skull.offered, "the recording was not offered"
    assert skull.offered[0][3] == 2, "the left-out sounds were not reported"


def test_something_the_recording_cannot_show_is_said_so(skull) -> None:
    """A recording that is not quite what was heard says so.

    Something may have happened that the recording cannot show - a
    fade that was abandoned, say - and a recording that passed for one
    that is exactly what was heard would be lying about it.
    """
    skull.recorder.notes_seen = ["the dip in the music is not in it"]
    skull.recorder.start()
    skull._finish_recording(None)

    assert skull.offered, "the recording was not offered"
    assert skull.offered[0][4] == ["the dip in the music is not in it"], (
        "the note was not reported"
    )


# ---- Recording again --------------------------------------------------------


def test_a_second_recording_works_after_the_first(skull) -> None:
    """One recording does not leave the next one broken."""
    skull.recorder.start()
    skull._finish_recording(None)
    assert skull.recorder.stopped == 1

    skull.recorder.start()
    skull._finish_recording(None)
    assert skull.recorder.stopped == 2
    assert skull.recorder.cancelled == 0


def test_a_recording_can_be_made_after_a_cancelled_one(skull) -> None:
    """A cancelled recording leaves nothing behind that stops the next."""
    skull.recorder.start()
    skull.recorder.cancel()
    assert skull.recorder.cancelled == 1

    skull.recorder.start()
    skull._finish_recording(None)
    assert skull.recorder.stopped == 1
