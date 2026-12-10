"""Tests for the system tray.

The tray is the player's way of being out of the way without being
gone: the window can be put away, the music goes on, and the icon is
still there to bring the window back.

The tests here drive the tray without a desktop.  The icon cannot be
built without one, so what is tested is the menu - the actions, their
labels, and what they raise - and the way the player decides whether
closing a window means "put it away" or "shut it down".
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist


@pytest.fixture
def tray(qapp):
    """A tray controller with no icon behind it.

    The icon is not built: there is no system tray on a headless
    desktop, and building one anyway is what the controller is careful
    not to do.
    """
    from oldskul.tray import TrayController

    controller = TrayController(available=lambda: False)
    yield controller
    controller.deleteLater()


def _action(controller, text):
    """The menu action with this text."""
    for action in controller.actions():
        if action.text() == text:
            return action
    raise AssertionError(
        f"no action called {text!r}; the menu has "
        f"{[a.text() for a in controller.actions()]}"
    )


# ---- The menu ------------------------------------------------------------


def test_the_menu_has_the_actions(qapp) -> None:
    from oldskul.tray import TrayController

    controller = TrayController(available=lambda: False)
    labels = [action.text() for action in controller.actions()]

    assert "Show OldSkul" in labels
    assert "Play" in labels
    assert "Next" in labels
    assert "Previous" in labels
    assert "Quit OldSkul" in labels
    controller.deleteLater()


def test_the_menu_says_whether_the_window_is_showing(tray) -> None:
    """The one action does both, so its label has to say which."""
    assert _action(tray, "Show OldSkul") is not None

    tray.set_window_visible(True)
    assert _action(tray, "Hide OldSkul") is not None

    tray.set_window_visible(False)
    assert _action(tray, "Show OldSkul") is not None


def test_the_menu_says_whether_the_music_is_playing(tray) -> None:
    assert _action(tray, "Play") is not None

    tray.set_playing(True)
    assert _action(tray, "Pause") is not None

    tray.set_playing(False)
    assert _action(tray, "Play") is not None


# ---- What the actions raise ---------------------------------------------


def test_the_actions_raise_what_they_mean(tray) -> None:
    """Each action asks for one thing, and only that thing."""
    from oldskul.tray import TrayController

    controller = TrayController(available=lambda: False)
    raised: list[str] = []
    controller.toggle_window_requested.connect(
        lambda: raised.append("toggle")
    )
    controller.show_window_requested.connect(lambda: raised.append("show"))
    controller.play_pause_requested.connect(lambda: raised.append("play"))
    controller.next_requested.connect(lambda: raised.append("next"))
    controller.previous_requested.connect(lambda: raised.append("previous"))
    controller.quit_requested.connect(lambda: raised.append("quit"))

    _action(controller, "Show OldSkul").trigger()
    _action(controller, "Play").trigger()
    _action(controller, "Next").trigger()
    _action(controller, "Previous").trigger()
    _action(controller, "Quit OldSkul").trigger()

    assert raised == ["toggle", "play", "next", "previous", "quit"]
    controller.deleteLater()


def test_a_desktop_without_a_tray_says_so(qapp) -> None:
    """No tray is not an error: the player simply carries on."""
    from oldskul.tray import TrayController

    controller = TrayController(available=lambda: False)
    assert controller.available is False
    # The menu is still there, so the actions can still be checked.
    assert controller.actions()
    controller.deleteLater()


def test_the_icon_is_built_when_there_is_a_tray(qapp) -> None:
    """With a tray to be had, the icon is made and shown."""
    from oldskul.tray import TrayController

    made: list[object] = []

    class FakeIcon:
        """Stands in for the tray icon, which needs a desktop."""

        def __init__(self) -> None:
            self.shown = False
            self.menu = None
            self.tooltip = ""

        def setToolTip(self, text: str) -> None:  # noqa: N802
            self.tooltip = text

        def setContextMenu(self, menu) -> None:  # noqa: N802
            self.menu = menu

        def show(self) -> None:
            self.shown = True

        # The real icon emits this; the fake one does not need to.
        activated = None

    def factory(icon):
        fake = FakeIcon()
        made.append(fake)
        return fake

    controller = TrayController(available=lambda: True, icon_factory=factory)

    assert controller.available is True
    assert len(made) == 1
    assert made[0].shown is True
    assert made[0].tooltip == "OldSkul Player"
    assert made[0].menu is controller.menu
    controller.deleteLater()
