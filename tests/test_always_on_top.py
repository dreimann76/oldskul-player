"""Tests for "Always on Top".

The player can be asked to stay above ordinary windows.  The setting
belongs to the player rather than to a window, so it survives a
change of presentation, and it is remembered between launches.

Toggling it must change one thing and one thing only: whether the
player floats.  The window must not move, must not change size, must
not disappear and must not take the keyboard off whatever had it -
which is why the flag is set carefully rather than casually.
"""

from __future__ import annotations

import pytest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from oldskul.playlist.model import Playlist
from oldskul.ui.topmost import is_topmost, set_topmost


@pytest.fixture
def host(qapp, fake_qt, classic_theme, tmp_path):
    """A PresentationHost with a throwaway settings file."""
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager

    settings = Settings()
    host = PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        settings,
        SettingsManager(tmp_path / "config.json"),
    )
    yield host
    if host.window is not None:
        host.window.close()


# ---- The flag itself -----------------------------------------------------


def test_a_window_is_not_topmost_to_start_with(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    assert is_topmost(window) is False


def test_the_flag_can_be_set(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    set_topmost(window, True)

    assert is_topmost(window) is True
    assert bool(window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)


def test_the_flag_can_be_taken_off_again(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    set_topmost(window, True)
    set_topmost(window, False)

    assert is_topmost(window) is False


def test_setting_the_same_flag_twice_is_harmless(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    set_topmost(window, True)
    set_topmost(window, True)

    assert is_topmost(window) is True


# ---- Toggling must not disturb the window ---------------------------------


def test_toggling_does_not_move_the_window(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    window.setGeometry(120, 80, 400, 200)
    window.show()
    before = window.geometry()

    set_topmost(window, True)

    after = window.geometry()
    assert after.x() == before.x()
    assert after.y() == before.y()
    assert after.width() == before.width()
    assert after.height() == before.height()


def test_toggling_does_not_resize_the_window(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    window.setGeometry(0, 0, 640, 260)
    window.show()

    set_topmost(window, True)

    assert window.width() == 640
    assert window.height() == 260


def test_toggling_does_not_hide_the_window(qapp) -> None:
    from PySide6.QtWidgets import QWidget

    window = QWidget()
    window.show()
    assert window.isVisible() is True

    set_topmost(window, True)

    assert window.isVisible() is True, "the window disappeared"


def test_toggling_does_not_take_the_keyboard(qapp) -> None:
    """The keyboard must not be taken off whatever had it.

    There is no active window at all on the offscreen platform, so
    what can be checked here is the half that would be a real fault:
    the player does not become the window with the keyboard, and the
    window that had it keeps it.
    """
    from PySide6.QtWidgets import QWidget

    other = QWidget()
    other.setGeometry(0, 0, 100, 100)
    other.show()
    player = QWidget()
    player.setGeometry(200, 200, 300, 300)
    player.show()
    other.activateWindow()
    before = QApplication.activeWindow()

    set_topmost(player, True)

    after = QApplication.activeWindow()
    assert after is before, "the keyboard moved while the setting changed"
    assert after is not player, "the player took the keyboard"


# ---- The setting ----------------------------------------------------------


def test_the_setting_defaults_to_off() -> None:
    from oldskul.settings.manager import Settings

    assert Settings().always_on_top is False


def test_the_setting_is_remembered(qapp, tmp_path) -> None:
    from oldskul.settings.manager import Settings, SettingsManager

    path = tmp_path / "config.json"
    manager = SettingsManager(path)
    settings = Settings()
    settings.always_on_top = True
    manager.save(settings)

    assert SettingsManager(path).load().always_on_top is True


def test_an_older_settings_file_leaves_it_off(qapp, tmp_path) -> None:
    """A player that was never asked to stay on top should not."""
    import json

    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    path.write_text(json.dumps({"schema_version": 8, "volume": 50}),
                    encoding="utf-8")

    loaded = SettingsManager(path).load()

    assert loaded.always_on_top is False
    assert loaded.volume == 50


def test_the_setting_is_migrated_forward(qapp, tmp_path) -> None:
    import json

    from oldskul.settings.manager import SettingsManager

    path = tmp_path / "config.json"
    path.write_text(json.dumps({"schema_version": 8}), encoding="utf-8")

    loaded = SettingsManager(path).load()

    assert loaded.schema_version == 10


# ---- The player -----------------------------------------------------------


def test_the_player_comes_up_with_the_setting_applied(
    host, tmp_path
) -> None:
    from oldskul.settings.manager import Settings, SettingsManager

    host._settings.always_on_top = True
    host._settings_mgr = SettingsManager(tmp_path / "config.json")

    host.show_classic()

    assert host.window.always_on_top() is True
    assert is_topmost(host.window) is True


def test_the_setting_survives_a_change_of_presentation(host) -> None:
    host.show_classic()
    host._on_always_on_top(True)

    host.show_skull()

    assert host.window.always_on_top() is True
    assert is_topmost(host.window) is True


def test_the_setting_survives_a_change_back(host) -> None:
    host.show_skull()
    host._on_always_on_top(True)

    host.show_classic()

    assert host.window.always_on_top() is True
    assert is_topmost(host.window) is True


def test_turning_it_off_takes_the_window_back_down(host) -> None:
    host.show_classic()
    host._on_always_on_top(True)
    assert is_topmost(host.window) is True

    host._on_always_on_top(False)

    assert host.window.always_on_top() is False
    assert is_topmost(host.window) is False


def test_the_setting_is_written_out(host, tmp_path) -> None:
    from oldskul.settings.manager import SettingsManager

    manager = SettingsManager(tmp_path / "config.json")
    host._settings_mgr = manager
    host.show_classic()

    host._on_always_on_top(True)

    assert manager.load().always_on_top is True


# ---- The menus ------------------------------------------------------------


def test_the_classic_menu_has_the_entry(host) -> None:
    host.show_classic()
    action = host.window._always_on_top_action

    assert action.text() == "Always on &Top"
    assert action.isCheckable() is True


def test_the_classic_entry_reports_the_change(host) -> None:
    asked: list[bool] = []
    host.show_classic()
    host.window.always_on_top_requested.connect(asked.append)

    host.window._always_on_top_action.setChecked(True)

    assert asked == [True]


def test_the_classic_entry_follows_the_setting(host) -> None:
    host.show_classic()
    host._on_always_on_top(True)

    assert host.window._always_on_top_action.isChecked() is True


def test_the_skull_menu_has_the_entry(host) -> None:
    from PySide6.QtWidgets import QMenu

    host.show_skull()
    menu = QMenu()
    host.window._fill_context_menu(menu)

    labels = [action.text() for action in menu.actions()]
    assert "Always on Top" in labels


def test_the_skull_entry_reports_the_change(host) -> None:
    from PySide6.QtWidgets import QMenu

    asked: list[bool] = []
    host.show_skull()
    host.window.always_on_top_requested.connect(asked.append)

    menu = QMenu()
    host.window._fill_context_menu(menu)
    entry = next(
        a for a in menu.actions() if a.text() == "Always on Top"
    )
    entry.setChecked(True)

    assert asked == [True]


def test_the_skull_entry_shows_the_setting(host) -> None:
    from PySide6.QtWidgets import QMenu

    host.show_skull()
    host._on_always_on_top(True)

    menu = QMenu()
    host.window._fill_context_menu(menu)
    entry = next(
        a for a in menu.actions() if a.text() == "Always on Top"
    )

    assert entry.isChecked() is True


# ---- The floating playlist ------------------------------------------------


def test_the_floating_playlist_goes_with_the_player(host) -> None:
    """A playlist that sits behind the other windows gets lost."""
    host.show_skull()
    host._on_always_on_top(True)

    playlist = host.window.playlist_window()

    assert is_topmost(playlist) is True


def test_the_floating_playlist_is_taken_back_down(host) -> None:
    host.show_skull()
    host._on_always_on_top(True)
    playlist = host.window.playlist_window()

    host._on_always_on_top(False)

    assert is_topmost(playlist) is False


def test_a_playlist_made_afterwards_goes_with_the_player(host) -> None:
    """The playlist is made when it is first asked for."""
    host.show_skull()
    host._on_always_on_top(True)

    playlist = host.window.playlist_window()

    assert is_topmost(playlist) is True


# ---- The tray and the second copy -----------------------------------------


def test_putting_the_player_away_still_works(host) -> None:
    """Staying on top must not get in the way of the tray."""
    host.show_classic()
    host._on_always_on_top(True)

    host.hide_to_tray()

    assert host.window.isVisible() is False


def test_bringing_the_player_back_still_works(host) -> None:
    host.show_classic()
    host._on_always_on_top(True)
    host.hide_to_tray()

    host.show_window()

    assert host.window.isVisible() is True
    assert is_topmost(host.window) is True


def test_closing_the_window_still_puts_it_in_the_tray(
    qapp, fake_qt, classic_theme, tmp_path
) -> None:
    from oldskul.app import PresentationHost
    from oldskul.audio.player import AudioEngine
    from oldskul.settings.manager import Settings, SettingsManager
    from oldskul.tray import TrayController

    class _FakeIcon:
        def setToolTip(self, text):  # noqa: N802
            pass

        def setContextMenu(self, menu):  # noqa: N802
            pass

        def show(self):
            pass

        def hide(self):
            pass

        activated = None

    tray = TrayController(
        available=lambda: True, icon_factory=lambda icon: _FakeIcon()
    )
    host = PresentationHost(
        AudioEngine(),
        Playlist(),
        classic_theme,
        Settings(),
        SettingsManager(tmp_path / "config.json"),
        tray=tray,
    )
    host.show_classic()
    host._on_always_on_top(True)

    host.window.close()

    assert host.window.isVisible() is False, (
        "closing the window ended the player instead of putting it away"
    )
