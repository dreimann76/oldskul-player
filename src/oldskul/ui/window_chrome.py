"""The window chrome: dark title bars, and the scrollbars under them.

The title bars are **Windows' own**.  The native dark-title-bar
attribute is set on the window, so the frame, the buttons, the
dragging, the resizing, the focus and the snapping are all exactly
what they were - only the colour of the title bar changes.  Nothing
here draws a title bar, and nothing here draws a window frame.

A system that does not have the attribute is left alone, and so is
every system that is not Windows: the helper asks, and the answer is
"no" without anything being changed.

The scrollbars are styled with Qt Style Sheets, from the same palette
as everything else: a charcoal track and a muted bronze thumb, which
brightens when the pointer is over it.  The arrows are gone - the
scrollbar is a bar, and the little buttons at either end are the
brightest thing on the window.
"""

from __future__ import annotations

import ctypes
import logging
import sys
from typing import Optional

from PySide6.QtCore import QEvent, QObject
from PySide6.QtWidgets import QWidget

logger = logging.getLogger(__name__)

#: The attribute that asks for a dark title bar.  It is 20 on Windows
#: 1903 and later, and 19 on the builds before it.
DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_USE_IMMERSIVE_DARK_MODE_OLD = 19


def _dwm_api():
    """Windows' DWM library, when there is one."""
    if not sys.platform.startswith("win"):
        return None
    try:
        library = ctypes.WinDLL("dwmapi")
    except (OSError, AttributeError):  # pragma: no cover - Windows only
        return None
    library.DwmSetWindowAttribute.argtypes = [
        ctypes.c_void_p,
        ctypes.c_uint,
        ctypes.c_void_p,
        ctypes.c_uint,
    ]
    library.DwmSetWindowAttribute.restype = ctypes.c_long
    return library


def set_dark_title_bar(widget: Optional[QWidget]) -> bool:
    """Ask Windows for a dark title bar for this window.

    Says whether the window was asked.  A window on a system that does
    not have the attribute is simply left as it was.
    """
    if widget is None:
        return False
    library = _dwm_api()
    if library is None:
        return False
    try:
        handle = int(widget.winId())
    except Exception:  # pragma: no cover - defensive
        return False
    if not handle:
        return False
    value = ctypes.c_int(1)
    for attribute in (
        DWMWA_USE_IMMERSIVE_DARK_MODE,
        DWMWA_USE_IMMERSIVE_DARK_MODE_OLD,
    ):
        result = library.DwmSetWindowAttribute(
            ctypes.c_void_p(handle),
            ctypes.c_uint(attribute),
            ctypes.byref(value),
            ctypes.c_uint(ctypes.sizeof(value)),
        )
        if result == 0:
            return True
    logger.debug("The window would not take a dark title bar")
    return False


class DarkTitleBars(QObject):
    """Keeps the title bars dark, including the ones that pop up.

    A message box or a prompt makes its own window, and it is shown
    after the fact - so the attribute is set as it appears.  The
    filter sees every event the application delivers, so it looks at
    nothing but the type of the event.
    """

    def eventFilter(self, watched, event):  # noqa: N802 (Qt API)
        # The filter sees every event the application delivers, so it
        # looks at nothing but the type of the event - and at whether
        # the thing it is about is a window at all.  The application's
        # own QWindow objects are not widgets, and have no title bar.
        if event.type() == QEvent.Type.Show and isinstance(watched, QWidget):
            if watched.isWindow():
                self.set_dark_title_bar(watched)
        return super().eventFilter(watched, event)

    def set_dark_title_bar(self, widget) -> bool:
        """Ask for a dark title bar.

        It is a method of its own so that it can be watched in a
        test, and so that the filter's one job - noticing a window
        being shown - is kept apart from the question it asks.
        """
        return set_dark_title_bar(widget)


def install_dark_title_bars(app) -> Optional[DarkTitleBars]:
    """Ask for a dark title bar on every window the player shows.

    The filter is kept on the application, so that it is not collected
    while the player is running.
    """
    if app is None:
        return None
    if _dwm_api() is None:
        # Not Windows, or no DWM: there is nothing to ask for.
        return None
    watcher = DarkTitleBars(app)
    app.installEventFilter(watcher)
    return watcher


def mix(colour: str, background: str, amount: float) -> str:
    """A colour part of the way from one to another, as a hex string.

    ``amount`` is how much of ``colour`` is in the result: 0 is the
    background and 1 is the colour itself.
    """
    amount = max(0.0, min(1.0, float(amount)))

    def parts(text: str) -> tuple:
        text = str(text or "").strip().lstrip("#")
        if len(text) == 3:
            text = "".join(c * 2 for c in text)
        if len(text) != 6:
            return (0, 0, 0)
        try:
            return (
                int(text[0:2], 16),
                int(text[2:4], 16),
                int(text[4:6], 16),
            )
        except ValueError:
            return (0, 0, 0)

    first = parts(colour)
    second = parts(background)
    mixed = [
        int(round(amount * first[i] + (1.0 - amount) * second[i]))
        for i in range(3)
    ]
    return "#%02x%02x%02x" % tuple(mixed)


def scrollbar_style(theme) -> str:
    """The style sheet for the scrollbars, from the theme's palette.

    A charcoal track and a muted bronze thumb, which brightens when
    the pointer is over it.  The arrows are not drawn: they are the
    brightest thing on the window, and a scrollbar does not need them.
    """
    if theme is None:
        return ""
    c = theme.colors
    thumb = mix(c.accent, c.panel_bg, 0.40)
    hover = mix(c.accent, c.panel_bg, 0.65)
    return (
        f"QScrollBar:vertical {{ background: {c.window_bg}; width: 10px; "
        f"margin: 0px; border: none; }}"
        f"QScrollBar::handle:vertical {{ background: {thumb}; "
        f"min-height: 24px; border-radius: 4px; margin: 2px; }}"
        f"QScrollBar::handle:vertical:hover {{ background: {hover}; }}"
        f"QScrollBar:horizontal {{ background: {c.window_bg}; height: 10px; "
        f"margin: 0px; border: none; }}"
        f"QScrollBar::handle:horizontal {{ background: {thumb}; "
        f"min-width: 24px; border-radius: 4px; margin: 2px; }}"
        f"QScrollBar::handle:horizontal:hover {{ background: {hover}; }}"
        f"QScrollBar::add-line, QScrollBar::sub-line {{ width: 0px; "
        f"height: 0px; border: none; background: none; }}"
        f"QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}"
    )
