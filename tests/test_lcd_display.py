"""Tests for LcdDisplay."""

from __future__ import annotations

from PySide6.QtWidgets import QLabel

from oldskul.ui.widgets import LcdDisplay


def test_lcd_display_holds_label_child(qapp, classic_theme) -> None:
    """LcdDisplay owns exactly one QLabel child."""
    display = LcdDisplay(classic_theme)
    children = display.findChildren(QLabel)
    assert len(children) == 1
    assert children[0].parent() is display


def test_lcd_display_minimum_height_is_set(qapp, classic_theme) -> None:
    """LcdDisplay guarantees a usable vertical footprint."""
    display = LcdDisplay(classic_theme)
    assert display.minimumSizeHint().height() >= 40
    assert display.minimumHeight() >= 40


def test_lcd_display_set_text_updates_child(qapp, classic_theme) -> None:
    """LcdDisplay.setText drives the inner QLabel's text."""
    display = LcdDisplay(classic_theme)
    display.setText("Hello, world")

    assert display.text() == "Hello, world"
    child = display.findChildren(QLabel)[0]
    assert child.text() == "Hello, world"


def test_lcd_display_paint_event_does_not_crash(qapp, classic_theme) -> None:
    """Showing LcdDisplay and processing events forces a paint pass.

    Regression guard against the QPainter-during-super().paintEvent
    re-entrancy bug that crashed on Windows native QPA at Phase 2
    startup. Doesn't reproduce the original crash in offscreen mode
    (the bug is Windows-GDI specific), but catches any future Qt
    version that makes the same anti-pattern fatal in headless too.
    """
    display = LcdDisplay(classic_theme)
    display.resize(500, 44)
    display.show()
    display.setText("Hi")
    # Force a paint pass over the displayed widget. Under offscreen
    # QPA this exercises the same paintEvent path as real Windows.
    qapp.processEvents()
    qapp.processEvents()
    # Grabbing the widget forces a final paint synchronously.
    pix = display.grab()
    assert not pix.isNull()
