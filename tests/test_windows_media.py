"""Tests for the Windows media integration.

The integration is tested against a **fake backend**, so that every
behaviour can be checked without Windows and without a desktop: the
backend is a small object with the handful of methods the integration
needs, and it records what it was told.

The real Windows backend is exercised by the spike and by the frozen
probe; what is checked here is that the integration does the right
thing with what the backend says.
"""

from __future__ import annotations

import threading
import time

import pytest

from oldskul.windows_media import (
    DUPLICATE_WINDOW_SECONDS,
    POSITION_INTERVAL_SECONDS,
    MediaIntegration,
    create_media_integration,
)


class FakeBackend:
    """A media session that records what it was told."""

    def __init__(self) -> None:
        self.now_playing: tuple[str, str, str] | None = None
        self.state: str | None = None
        self.positions: list[tuple[float, float]] = []
        self.enabled: list[bool] = []
        self.closed = False
        self.command_handler = None
        self.seek_handler = None

    # ---- MediaBackend ----------------------------------------------------

    def set_now_playing(self, title, artist, album) -> None:
        self.now_playing = (title, artist, album)

    def set_state(self, state) -> None:
        self.state = state

    def set_position(self, seconds, duration) -> None:
        self.positions.append((seconds, duration))

    def set_enabled(self, enabled) -> None:
        self.enabled.append(enabled)

    def set_command_handler(self, handler) -> None:
        self.command_handler = handler

    def set_seek_handler(self, handler) -> None:
        self.seek_handler = handler

    def close(self) -> None:
        self.closed = True

    # ---- Pretending to be Windows ----------------------------------------

    def press(self, command: str) -> None:
        """Windows pressed a button."""
        assert self.command_handler is not None, "no handler was set"
        self.command_handler(command)

    def seek(self, seconds: float) -> None:
        """Windows asked for the playhead to move."""
        assert self.seek_handler is not None, "no seek handler was set"
        self.seek_handler(seconds)


@pytest.fixture
def backend() -> FakeBackend:
    return FakeBackend()


@pytest.fixture
def media(qapp, backend) -> MediaIntegration:
    return MediaIntegration(backend)


class FakeTrack:
    """Just enough of a Track for the integration."""

    def __init__(self, title="A Song", artist="A Singer", album="An Album"):
        self.title = title
        self.artist = artist
        self.album = album


# ---- Commands ------------------------------------------------------------


def test_play_reaches_the_listener(media) -> None:
    heard: list[str] = []
    media.play_requested.connect(lambda: heard.append("play"))

    media._command_from_windows("play")
    _settle()

    assert heard == ["play"]


def test_pause_reaches_the_listener(media) -> None:
    heard: list[str] = []
    media.pause_requested.connect(lambda: heard.append("pause"))

    media._command_from_windows("pause")
    _settle()

    assert heard == ["pause"]


def test_play_pause_reaches_the_listener(media) -> None:
    heard: list[str] = []
    media.play_pause_requested.connect(lambda: heard.append("toggle"))

    media._command_from_windows("play_pause")
    _settle()

    assert heard == ["toggle"]


def test_next_reaches_the_listener(media) -> None:
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))

    media._command_from_windows("next")
    _settle()

    assert heard == ["next"]


def test_previous_reaches_the_listener(media) -> None:
    heard: list[str] = []
    media.previous_requested.connect(lambda: heard.append("previous"))

    media._command_from_windows("previous")
    _settle()

    assert heard == ["previous"]


def test_stop_reaches_the_listener(media) -> None:
    heard: list[str] = []
    media.stop_requested.connect(lambda: heard.append("stop"))

    media._command_from_windows("stop")
    _settle()

    assert heard == ["stop"]


def test_a_command_the_backend_sends_is_delivered(media, backend) -> None:
    """The backend's own handler is the way commands arrive."""
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))

    backend.press("next")
    _settle()

    assert heard == ["next"]


def test_an_unknown_command_is_ignored(media, backend) -> None:
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))

    backend.press("something-else")
    _settle()

    assert heard == []


# ---- Thread safety -------------------------------------------------------


def test_a_command_from_another_thread_is_handled_on_the_gui_thread(
    media, backend
) -> None:
    """Windows calls back on a thread of its own choosing.

    The command must be acted on in the GUI thread, where the engine
    and the windows live - not in the thread Windows happened to call
    us on.
    """
    gui_thread = threading.get_ident()
    where: list[int] = []
    media.next_requested.connect(lambda: where.append(threading.get_ident()))

    def press() -> None:
        assert threading.get_ident() != gui_thread
        backend.press("next")

    worker = threading.Thread(target=press)
    worker.start()
    worker.join()
    _settle()

    assert where == [gui_thread], "the command was handled off the GUI thread"


def test_a_seek_from_another_thread_is_handled_on_the_gui_thread(
    media, backend
) -> None:
    gui_thread = threading.get_ident()
    where: list[int] = []
    media.seek_requested.connect(
        lambda seconds: where.append(threading.get_ident())
    )

    def seek() -> None:
        assert threading.get_ident() != gui_thread
        backend.seek(42.0)

    worker = threading.Thread(target=seek)
    worker.start()
    worker.join()
    _settle()

    assert where == [gui_thread], "the seek was handled off the GUI thread"


def test_a_seek_carries_the_position(media, backend) -> None:
    heard: list[float] = []
    media.seek_requested.connect(heard.append)

    backend.seek(42.5)
    _settle()

    assert heard == [42.5]


def test_a_seek_before_the_start_is_clamped(media, backend) -> None:
    heard: list[float] = []
    media.seek_requested.connect(heard.append)

    backend.seek(-10.0)
    _settle()

    assert heard == [0.0]


# ---- The same command, twice ---------------------------------------------


def test_a_repeat_of_the_same_command_from_windows_is_not_dropped(
    media, backend
) -> None:
    """Pressing Next twice quickly means two tracks."""
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))

    backend.press("next")
    _settle()
    backend.press("next")
    _settle()

    assert heard == ["next", "next"]


def test_the_same_command_from_two_sources_is_only_done_once(
    media, backend
) -> None:
    """A media key can arrive twice: as a media command and as a key event.

    Doing it twice would skip two tracks for one press.
    """
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))

    backend.press("next")
    _settle()
    media.deliver_command("next")
    _settle()

    assert heard == ["next"], "the command was done twice"


def test_the_same_command_from_two_sources_is_allowed_after_a_moment(
    media, backend
) -> None:
    """Two presses, a moment apart, are two presses."""
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))

    backend.press("next")
    _settle()
    time.sleep(DUPLICATE_WINDOW_SECONDS + 0.05)
    media.deliver_command("next")
    _settle()

    assert heard == ["next", "next"]


def test_different_commands_from_two_sources_are_both_done(
    media, backend
) -> None:
    """The rule is about the same command, not about any command."""
    heard: list[str] = []
    media.next_requested.connect(lambda: heard.append("next"))
    media.previous_requested.connect(lambda: heard.append("previous"))

    backend.press("next")
    _settle()
    media.deliver_command("previous")
    _settle()

    assert heard == ["next", "previous"]


# ---- What is playing -----------------------------------------------------


def test_the_track_is_published(media, backend) -> None:
    media.publish_track(FakeTrack("A Song", "A Singer", "An Album"))

    assert backend.now_playing == ("A Song", "A Singer", "An Album")


def test_a_track_with_no_tags_still_publishes_something(media, backend) -> None:
    media.publish_track(FakeTrack("", "", ""))

    assert backend.now_playing == ("", "", "")


def test_the_state_is_published(media, backend) -> None:
    media.publish_state("playing")
    assert backend.state == "playing"

    media.publish_state("paused")
    assert backend.state == "paused"


def test_the_position_is_published_with_the_duration(media, backend) -> None:
    media.publish_duration(213.0)
    media.publish_position(61.0)

    assert backend.positions == [(61.0, 213.0)]


def test_the_position_is_not_published_every_frame(media, backend) -> None:
    """Windows does not need the position thirty times a second."""
    media.publish_duration(213.0)

    for _ in range(50):
        media.publish_position(1.0)

    assert len(backend.positions) <= 2, "the position was published too often"


def test_the_position_is_published_again_after_a_moment(
    media, backend
) -> None:
    media.publish_duration(213.0)
    media.publish_position(1.0)
    time.sleep(POSITION_INTERVAL_SECONDS + 0.05)
    media.publish_position(2.0)

    assert len(backend.positions) == 2


def test_a_new_track_publishes_the_position_at_once(media, backend) -> None:
    """The new track starts at the beginning, so say so."""
    media.publish_duration(213.0)
    media.publish_position(1.0)
    media.publish_track(FakeTrack())
    media.publish_position(0.0)

    assert backend.positions[-1] == (0.0, 213.0)


# ---- The end -------------------------------------------------------------


def test_closing_takes_the_session_down(media, backend) -> None:
    media.close()

    assert backend.enabled == [False]
    assert backend.closed is True


def test_closing_twice_is_harmless(media, backend) -> None:
    media.close()
    media.close()

    assert backend.closed is True


# ---- When Windows is not there --------------------------------------------


def test_no_integration_without_the_windows_packages(
    monkeypatch, qapp
) -> None:
    """A player without the packages simply has no media session."""
    import builtins

    real_import = builtins.__import__

    def no_winrt(name, *args, **kwargs):
        if name.startswith("winrt") or name.startswith("oldskul.winrt"):
            raise ImportError("no winrt here")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", no_winrt)
    monkeypatch.setattr(
        "oldskul.windows_media.sys.platform", "linux"
    )

    assert create_media_integration() is None


def test_no_integration_on_another_platform(monkeypatch, qapp) -> None:
    monkeypatch.setattr("oldskul.windows_media.sys.platform", "linux")

    assert create_media_integration() is None


def test_a_backend_that_will_not_start_is_not_fatal(
    monkeypatch, qapp
) -> None:
    """A session Windows will not give us is not an error."""
    monkeypatch.setattr("oldskul.windows_media.sys.platform", "win32")

    class Broken:
        def __init__(self):
            raise RuntimeError("no session for you")

    monkeypatch.setitem(
        __import__("sys").modules,
        "oldskul.winrt_backend",
        type("m", (), {"WinRtMediaBackend": Broken}),
    )

    assert create_media_integration() is None


def _settle() -> None:
    """Let the queued command be delivered."""
    from PySide6.QtTest import QTest

    QTest.qWait(50)
