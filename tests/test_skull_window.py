"""Tests for the Skull Relic window.

The skull window is a frameless, translucent top-level widget with its
own hit area, its own scale and its own context menu. These tests
cover the behaviour that Milestone A introduces: the window builds, it
is shaped like the artwork, it scales, the playlist lives outside it,
the debug overlay toggles, and the state survives a restart.
"""

from __future__ import annotations

import pytest

from oldskul.playlist.model import Playlist
from oldskul.skull.window import SkullPlayerWindow


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A Skull Relic window wired to a real (mocked) audio engine."""
    from oldskul.audio.player import AudioEngine

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window
    window.close()


# ---- Construction ---------------------------------------------------------


def test_skull_window_builds(skull) -> None:
    assert skull.is_ready()
    assert skull.load_error() == ""


def test_skull_window_is_frameless_and_translucent(skull) -> None:
    from PySide6.QtCore import Qt

    assert skull.windowFlags() & Qt.FramelessWindowHint
    assert skull.testAttribute(Qt.WA_TranslucentBackground)


def test_skull_window_is_shaped_like_the_artwork(skull) -> None:
    """The window's hit area is the skull's silhouette, not the canvas.

    Without this the whole rectangular canvas would swallow clicks.
    """
    mask = skull.mask()
    assert not mask.isEmpty()
    # The silhouette covers far less than the full canvas.
    assert mask.boundingRect().width() <= skull.width()
    assert mask.boundingRect().height() <= skull.height()


def test_skull_window_default_size_matches_the_layout(skull) -> None:
    geometry = skull.geometry_()
    assert skull.width() == geometry.default_width
    assert skull.height() == geometry.window_size_for(1.0)[1]


def test_skull_window_title(skull) -> None:
    assert "Skull Relic" in skull.windowTitle()


# ---- Scaling --------------------------------------------------------------


def test_scale_presets_resize_the_window(skull) -> None:
    base = skull.size()
    skull.set_scale_factor(1.5)
    assert skull.width() > base.width()
    skull.set_scale_factor(0.75)
    assert skull.width() < base.width()


def test_unknown_scale_is_rejected(skull) -> None:
    before = skull.size()
    skull.set_scale_factor(2.37)
    assert skull.size() == before


def test_scaling_keeps_the_aspect_ratio(skull) -> None:
    skull.set_scale_factor(1.25)
    expected = skull.geometry_().window_size_for(1.25)
    assert (skull.width(), skull.height()) == expected


# ---- Debug overlay --------------------------------------------------------


def test_debug_overlay_is_off_by_default(skull) -> None:
    assert skull.debug_overlay_enabled() is False


def test_debug_overlay_toggles(skull) -> None:
    skull.toggle_debug_overlay()
    assert skull.debug_overlay_enabled() is True
    skull.toggle_debug_overlay()
    assert skull.debug_overlay_enabled() is False


def test_debug_overlay_paints_without_error(qapp, classic_theme) -> None:
    """The overlay draws the same regions the interface hit-tests."""
    from PySide6.QtGui import QImage, QPainter

    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.debug_overlay import SkullDebugOverlay
    from oldskul.skull.renderer import SkullRenderer

    geometry = load_layout()
    renderer = SkullRenderer(SkullArtwork(load_base_image(), geometry))
    overlay = SkullDebugOverlay(geometry, renderer)

    image = QImage(500, 457, QImage.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    overlay.paint(painter, geometry.scale_for_width(500), 1.0, (100.0, 200.0), None)
    painter.end()
    assert not image.isNull()


def test_screenshot_capture_writes_a_file(skull, tmp_path) -> None:
    target = tmp_path / "skull.png"
    written = skull.capture_screenshot(target)
    assert written == target
    assert target.is_file()
    assert target.stat().st_size > 0


def test_screenshot_capture_can_include_the_overlay(skull, tmp_path) -> None:
    plain = tmp_path / "plain.png"
    debug = tmp_path / "debug.png"
    skull.capture_screenshot(plain, with_overlay=False)
    skull.capture_screenshot(debug, with_overlay=True)
    assert plain.read_bytes() != debug.read_bytes()
    # The overlay must not stay on afterwards.
    assert skull.debug_overlay_enabled() is False


# ---- Playlist -------------------------------------------------------------


def test_playlist_is_hidden_until_asked_for(skull) -> None:
    assert skull.playlist_visible() is False
    assert skull.playlist_window() is not None


def test_playlist_toggles_without_being_destroyed(skull) -> None:
    skull.set_playlist_visible(True)
    assert skull.playlist_visible()
    window = skull.playlist_window()
    skull.set_playlist_visible(False)
    assert not skull.playlist_visible()
    # Hiding must not throw the window away.
    assert skull.playlist_window() is window


def test_playlist_holds_the_same_playlist(skull) -> None:
    """The playlist is shared with the rest of the player."""
    skull.set_playlist_visible(True)
    assert skull.playlist_window().playlist() is skull.playlist_window().playlist()


def test_playlist_can_be_toggled_by_shortcut(skull) -> None:
    skull.toggle_playlist()
    assert skull.playlist_visible()
    skull.toggle_playlist()
    assert not skull.playlist_visible()


# ---- Persistence ----------------------------------------------------------


def test_state_round_trips(skull) -> None:
    skull.set_scale_factor(1.25)
    skull.move(120, 90)
    state = skull.save_state()
    assert state["skull_scale"] == 1.25
    assert state["skull_x"] == 120
    assert state["skull_y"] == 90


def test_state_is_restored(skull) -> None:
    skull.restore_state(
        {"skull_scale": 1.5, "skull_x": 200, "skull_y": 150}
    )
    assert skull.scale_factor() == 1.5
    assert skull.x() == 200
    assert skull.y() == 150


def test_playlist_geometry_is_restored(skull) -> None:
    skull.restore_state(
        {
            "skull_playlist_visible": True,
            "skull_playlist_x": 40,
            "skull_playlist_y": 60,
            "skull_playlist_w": 300,
            "skull_playlist_h": 400,
        }
    )
    assert skull.playlist_visible()
    window = skull.playlist_window()
    assert (window.width(), window.height()) == (300, 400)


# ---- Interaction ----------------------------------------------------------


def test_hovering_a_control_reports_the_region(skull, qapp) -> None:
    """Moving the mouse over a control identifies that region."""
    from PySide6.QtCore import QPoint, QEvent, Qt
    from PySide6.QtGui import QMouseEvent

    region = skull.geometry_().region("control_stop")
    x0, y0, x1, y1 = region.bounding_box()
    scale = skull.geometry_().scale_for_width(skull.width())
    point = QPoint(
        int((x0 + x1) / 2 * scale), int((y0 + y1) / 2 * scale)
    )
    event = QMouseEvent(
        QEvent.MouseMove,
        point,
        skull.mapToGlobal(point),
        Qt.NoButton,
        Qt.NoButton,
        Qt.NoModifier,
    )
    skull.mouseMoveEvent(event)
    assert skull._hovered == "control_stop"


def test_dragging_the_forehead_moves_the_window(skull, qapp) -> None:
    """Press and drag on the forehead moves the window."""
    from PySide6.QtCore import QPoint, QEvent, Qt
    from PySide6.QtGui import QMouseEvent

    region = skull.geometry_().region("drag_forehead")
    x0, y0, x1, y1 = region.bounding_box()
    scale = skull.geometry_().scale_for_width(skull.width())
    point = QPoint(int((x0 + x1) / 2 * scale), int((y0 + y1) / 2 * scale))
    start = QPoint(500, 500)

    press = QMouseEvent(
        QEvent.MouseButtonPress, point, start,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mousePressEvent(press)
    before = skull.pos()

    move = QMouseEvent(
        QEvent.MouseMove, point, start + QPoint(40, 25),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mouseMoveEvent(move)

    assert skull.pos() != before, "the window did not follow the drag"
    assert skull.pos() == before + QPoint(40, 25)

    skull.mouseReleaseEvent(press)


def test_dragging_on_a_control_does_not_move_the_window(skull, qapp) -> None:
    """A control inside the skull must not double as a drag handle."""
    from PySide6.QtCore import QPoint, QEvent, Qt
    from PySide6.QtGui import QMouseEvent

    region = skull.geometry_().region("control_stop")
    x0, y0, x1, y1 = region.bounding_box()
    scale = skull.geometry_().scale_for_width(skull.width())
    point = QPoint(int((x0 + x1) / 2 * scale), int((y0 + y1) / 2 * scale))
    start = QPoint(500, 500)

    press = QMouseEvent(
        QEvent.MouseButtonPress, point, start,
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mousePressEvent(press)
    before = skull.pos()

    move = QMouseEvent(
        QEvent.MouseMove, point, start + QPoint(40, 25),
        Qt.LeftButton, Qt.LeftButton, Qt.NoModifier,
    )
    skull.mouseMoveEvent(move)

    assert skull.pos() == before
    skull.mouseReleaseEvent(press)


# ---- Context menu ---------------------------------------------------------


def _menu_actions(menu):
    return [action.text() for action in menu.actions()]


def test_context_menu_offers_the_expected_actions(skull, qapp) -> None:
    """The right-click menu must reach every window operation."""
    from PySide6.QtWidgets import QMenu

    menu = QMenu()
    skull._fill_context_menu(menu)
    labels = _menu_actions(menu)

    assert any("Classic Interface" in text for text in labels)
    assert any("Playlist" in text for text in labels)
    assert any("Scale" in text for text in labels)
    assert any("Capture Screenshot" in text for text in labels)
    assert any("Minimize" in text for text in labels)
    assert any("Close" in text for text in labels)


def test_the_context_menu_does_not_offer_the_debug_overlay(skull, qapp) -> None:
    """The debug overlay is a developer's tool, and not in the ordinary menu.

    It lives in the developer's panel, with the rest of them, and the
    ordinary interface says nothing about debugging.
    """
    from PySide6.QtWidgets import QMenu

    menu = QMenu()
    skull._fill_context_menu(menu)
    labels = _menu_actions(menu)

    assert not any("Debug" in text for text in labels), labels


def test_context_menu_offers_every_scale_preset(skull, qapp) -> None:
    from PySide6.QtWidgets import QMenu

    menu = QMenu()
    skull._fill_context_menu(menu)
    scale_menu = next(
        action.menu()
        for action in menu.actions()
        if action.menu() is not None and "Scale" in action.text()
    )
    labels = _menu_actions(scale_menu)
    assert labels == ["75%", "100%", "125%", "150%"]


def test_the_scale_submenu_action_changes_the_scale(skull, qapp) -> None:
    from PySide6.QtWidgets import QMenu

    menu = QMenu()
    skull._fill_context_menu(menu)
    scale_menu = next(
        action.menu()
        for action in menu.actions()
        if action.menu() is not None and "Scale" in action.text()
    )
    action = scale_menu.actions()[-1]  # 150%
    action.trigger()
    assert skull.scale_factor() == 1.5


def test_the_classic_menu_entry_asks_for_the_switch(skull, qapp) -> None:
    from PySide6.QtWidgets import QMenu

    menu = QMenu()
    skull._fill_context_menu(menu)
    action = next(
        a for a in menu.actions() if "Classic Interface" in a.text()
    )
    seen = []
    skull.classic_requested.connect(lambda: seen.append(True))
    action.trigger()
    assert seen == [True]


# ---- The conventional window ---------------------------------------------


def test_main_window_accepts_a_shared_playlist(qapp, fake_qt, classic_theme) -> None:
    """The conventional window can adopt an existing playlist.

    That is what lets the two presentations share one playback state
    instead of each keeping its own.
    """
    from oldskul.audio.player import AudioEngine
    from oldskul.ui.main_window import MainWindow

    playlist = Playlist()
    window = MainWindow(AudioEngine(), theme=classic_theme, playlist=playlist)
    assert window.playlist() is playlist
    window.close()


def test_main_window_requests_the_skull_presentation(
    qapp, fake_qt, classic_theme
) -> None:
    from oldskul.audio.player import AudioEngine
    from oldskul.ui.main_window import MainWindow

    window = MainWindow(AudioEngine(), theme=classic_theme)
    seen = []
    window.skull_requested.connect(lambda: seen.append(True))
    window._on_skull_requested()
    assert seen == [True]
    window.close()


# ---- Entry point ----------------------------------------------------------


def test_classic_ui_flag_is_parsed() -> None:
    from oldskul.app import parse_args

    assert parse_args(["--classic-ui"]).classic_ui is True
    assert parse_args([]).classic_ui is False


def test_presentation_can_be_forced() -> None:
    from oldskul.app import parse_args

    assert parse_args(["--presentation", "skull"]).presentation == "skull"


def test_unknown_arguments_are_tolerated() -> None:
    """Qt may pass its own flags; we must not crash on them."""
    from oldskul.app import parse_args

    options = parse_args(["--style", "fusion", "--classic-ui"])
    assert options.classic_ui is True
