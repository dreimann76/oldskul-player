"""The LCD readout.

A :class:`~oldskul.ui.widgets.panel.SkinnedPanel` that paints a bezel
gradient, an inset "well" and an optional scanline overlay, with the
track title scrolling inside it.

Every part of the appearance comes from the theme's ``widgets.lcd``
section, falling back to the theme's own ``lcd_*`` colours when that
section is absent.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPixmap
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout

from oldskul.ui.themes import Theme
from oldskul.ui.widgets.panel import SkinnedPanel
from oldskul.ui.widgets.scrolling_label import ScrollingLabel


class LcdDisplay(SkinnedPanel):
    """A single-line, monospace LCD readout with bezel + scanlines."""

    def __init__(self, theme: Theme, parent=None) -> None:
        super().__init__(theme, parent)

        self.setObjectName("lcdDisplay")
        self.setMinimumHeight(44)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        # Inner readout - a ScrollingLabel so long titles marquee inside
        # the LCD bezel.
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(0)

        self._readout = ScrollingLabel(self)
        self._readout.setObjectName("lcdLabel")
        self._readout.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

        font = self._readout.font()
        primary_family = theme.fonts.mono_family.split(",")[0].strip().strip("'\"")
        font.setFamily(primary_family)
        font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(theme.fonts.title_size)
        self._readout.setFont(font)
        layout.addWidget(self._readout)

        self._apply_lcd_style()

    # ---- Public API ----------------------------------------------------

    def text(self) -> str:
        return self._readout.text()

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        self._readout.setText(text)

    def set_theme(self, theme: Theme) -> None:
        """Adopt a new theme and restyle the readout."""
        super().set_theme(theme)

        font = self._readout.font()
        primary_family = theme.fonts.mono_family.split(",")[0].strip().strip("'\"")
        font.setFamily(primary_family)
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(theme.fonts.title_size)
        self._readout.setFont(font)

        self._apply_lcd_style()

    # ---- Theme application ----------------------------------------------

    def _apply_lcd_style(self) -> None:
        """Push the theme's LCD colours and fonts into the readout."""
        style = self._theme.widgets.lcd
        color = style.text_color or self._theme.colors.lcd_fg
        self._readout.setStyleSheet(f"color: {color};")

    # ---- Painting ------------------------------------------------------

    def panel_style(self):
        """The bezel fill and borders."""
        return self._theme.widgets.lcd.bezel

    def frame_art(self):
        """The 9-sliced bezel graphic, if the skin supplies one."""
        style = self._theme.widgets.lcd
        if not style.frame_art or style.frame_slice <= 0:
            return (None, 0)
        return (self.resolve_frame_art(style.frame_art), style.frame_slice)

    def frame_fill_middle(self) -> bool:
        """The bezel graphic is a ring; the well shows through it."""
        return False

    def _bezel_inset(self) -> int:
        """How far the readout sits from the edge.

        A frame graphic defines the bezel, so it wins over the theme's
        plain ``well_inset``.
        """
        style = self._theme.widgets.lcd
        path, cut = self.frame_art()
        if path is not None and cut > 0:
            return max(style.well_inset, cut)
        return style.well_inset

    def paint_panel(self, painter: QPainter, rect) -> None:
        """Bezel, then the inset well the readout sits in."""
        super().paint_panel(painter, rect)

        style = self._theme.widgets.lcd
        inset = self._bezel_inset()
        if inset > 0:
            well = rect.adjusted(inset, inset, -inset, -inset)
            painter.fillRect(well, QColor(style.well_color))

    def paint_overlay(self, painter: QPainter) -> None:
        """Scanline overlay, drawn on top of the readout text."""
        super().paint_overlay(painter)

        style = self._theme.widgets.lcd
        if not style.scanlines:
            return
        pixmap = self._build_scanline_pixmap(self._theme)
        if pixmap is None:
            return
        inset = self._bezel_inset()
        painter.drawTiledPixmap(self.rect().adjusted(inset, inset, -inset, -inset), pixmap)

    # ---- Size hints ----------------------------------------------------

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (Qt naming)
        from PySide6.QtCore import QSize

        return QSize(160, 44)

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt naming
        from PySide6.QtCore import QSize

        return QSize(420, 44)

    # ---- Helpers -------------------------------------------------------

    @staticmethod
    def _build_scanline_pixmap(theme: Theme):
        """Build the scanline tile.

        A tile of ``scanline_spacing`` rows with the bottom row tinted.
        Drawing this tile across the LCD creates the scanline effect.
        """
        style = theme.widgets.lcd
        spacing = max(1, style.scanline_spacing)

        pixmap = QPixmap(1, spacing)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        color = QColor(style.scanline_color)
        color.setAlphaF(max(0.0, min(1.0, style.scanline_alpha)))
        painter.fillRect(0, spacing - 1, 1, 1, color)
        painter.end()
        return pixmap
