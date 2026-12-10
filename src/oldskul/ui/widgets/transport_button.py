"""A themed transport button.

Supports two independent things:

* an **alternate** icon, swapped by :meth:`setPlaying` / :meth:`setMuted`
  (play <-> pause, speaker <-> muted), and
* **per-state artwork** - a skin may ship a different SVG for the
  hovered, pressed and disabled states of a button.

A skin declares state artwork by adding ``<icon>_hover`` (and friends)
to its ``assets`` map; the theme manager resolves those to files and the
button picks the right one as the pointer and mouse state change.

Playback behaviour is untouched by any of this: the button still emits
``clicked`` and nothing else.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping, Optional

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QPushButton, QSizePolicy

from oldskul.ui.themes import Theme


@dataclass(frozen=True)
class IconSet:
    """A transport button's artwork across its interaction states.

    ``normal``/``alt`` are the resting icons; ``states`` and
    ``alt_states`` map a state name ("hover", "pressed", "disabled") to
    the artwork to use in that state.
    """

    normal: Path
    alt: Optional[Path] = None
    states: Mapping[str, Path] = field(default_factory=dict)
    alt_states: Mapping[str, Path] = field(default_factory=dict)


class TransportButton(QPushButton):
    """A themed transport button with optional icon swap."""

    def __init__(
        self,
        theme: Theme,
        icon_path: Path | str,
        alt_icon_path: Path | str | None = None,
        parent=None,
        state_icons: Optional[Mapping[str, Path]] = None,
        alt_state_icons: Optional[Mapping[str, Path]] = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme
        self._icon_path = Path(icon_path)
        self._alt_icon_path = Path(alt_icon_path) if alt_icon_path else None
        self._state_icons = dict(state_icons or {})
        self._alt_state_icons = dict(alt_state_icons or {})
        self._alt_active = False

        # Needed for enterEvent/leaveEvent (and underMouse) to fire.
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)

        self._apply_geometry()
        self._apply_icon()

    # ---- Public API ----------------------------------------------------

    def setPlaying(self, playing: bool) -> None:  # noqa: N802 (Qt naming)
        """Swap to the alternate icon if a second icon was supplied."""
        self._set_alt_active(playing)

    def setMuted(self, muted: bool) -> None:  # noqa: N802 (Qt naming)
        """Alias of :meth:`setPlaying` for the speaker/muted case."""
        self._set_alt_active(muted)

    def is_alt_active(self) -> bool:
        return self._alt_active

    def current_icon_path(self) -> Path | None:
        """Path of the icon currently being shown (test helper)."""
        return self._current_path()

    def set_theme(self, theme: Theme) -> None:
        """Adopt a new theme's button geometry and repaint."""
        self._theme = theme
        self._apply_geometry()
        self._apply_icon()

    def set_icons(
        self,
        icon_path: Path | str,
        alt_icon_path: Path | str | None = None,
        state_icons: Optional[Mapping[str, Path]] = None,
        alt_state_icons: Optional[Mapping[str, Path]] = None,
    ) -> None:
        """Replace the artwork. Used for live theme switching."""
        self._icon_path = Path(icon_path)
        self._alt_icon_path = Path(alt_icon_path) if alt_icon_path else None
        self._state_icons = dict(state_icons or {})
        self._alt_state_icons = dict(alt_state_icons or {})
        self._apply_icon()

    def apply_theme(
        self,
        theme: Theme,
        icon_path: Path | str,
        alt_icon_path: Path | str | None = None,
        state_icons: Optional[Mapping[str, Path]] = None,
        alt_state_icons: Optional[Mapping[str, Path]] = None,
    ) -> None:
        """Reconfigure theme and artwork in one call."""
        self.set_theme(theme)
        self.set_icons(icon_path, alt_icon_path, state_icons, alt_state_icons)

    # ---- Internal ------------------------------------------------------

    def _set_alt_active(self, active: bool) -> None:
        if active == self._alt_active:
            return
        self._alt_active = active
        self._apply_icon()

    def _apply_geometry(self) -> None:
        """Apply the theme's button and icon sizes."""
        style = self._theme.widgets.transport
        self.setIconSize(QSize(style.icon_size, style.icon_size))
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setFixedSize(QSize(style.width, style.height))

    def _state_active(self, state: str) -> bool:
        if state == "disabled":
            return not self.isEnabled()
        if state == "pressed":
            return self.isDown()
        if state == "hover":
            return self.underMouse()
        return False

    def _current_path(self) -> Path | None:
        """The artwork that should be showing right now."""
        if self._alt_active and self._alt_icon_path is not None:
            base = self._alt_icon_path
            states = self._alt_state_icons
        else:
            base = self._icon_path
            states = self._state_icons

        # Most specific state first.
        for state in ("disabled", "pressed", "hover"):
            if self._state_active(state):
                path = states.get(state)
                if path is not None:
                    return path
        return base

    def _apply_icon(self) -> None:
        path = self._current_path()
        if path is not None and path.exists():
            self.setIcon(QIcon(str(path)))
        else:
            self.setIcon(QIcon())

    # ---- Event hooks ---------------------------------------------------

    def enterEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().enterEvent(event)
        self._apply_icon()

    def leaveEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().leaveEvent(event)
        self._apply_icon()

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().mousePressEvent(event)
        self._apply_icon()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().mouseReleaseEvent(event)
        self._apply_icon()

    def changeEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        super().changeEvent(event)
        if event.type() == QEvent.Type.EnabledChange:
            self._apply_icon()
