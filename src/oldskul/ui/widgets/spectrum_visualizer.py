"""Themed spectrum visualizer widget.

A :class:`~oldskul.ui.widgets.panel.SkinnedPanel` that paints a row of
vertical bars whose heights come from a list of bins in [0.0, 1.0].

Everything it draws - background, borders, bar gradient, gap ratio and
the optional peak-hold indicator - comes from the theme's
``widgets.spectrum`` section. The bar colour falls back to the theme's
accent slot, so the visualiser always matches the rest of the palette.
"""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter
from PySide6.QtWidgets import QSizePolicy

from oldskul.ui.themes import PanelStyle, Theme
from oldskul.ui.widgets.panel import SkinnedPanel


class SpectrumVisualizer(SkinnedPanel):
    """Themed 32-bar spectrum visualizer."""

    def __init__(self, theme: Theme, parent=None) -> None:
        super().__init__(theme, parent)
        self._bins: list[float] = []
        self._peaks: list[float] = []

        self.setObjectName("spectrumVisualizer")
        self.setMinimumHeight(60)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # No QSS background: the panel paints its own, and a stylesheet
        # background would be drawn over it during super().paintEvent().
        self.setStyleSheet("")

    # ---- Public API ----------------------------------------------------

    def set_bins(self, bins: list[float]) -> None:
        """Update the bar heights. ``bins[i]`` is in [0.0, 1.0].

        Sizes that don't match the widget's current count are clamped
        to that count (extras dropped, missing treated as 0.0).
        """
        if not bins:
            self._bins = []
            self._peaks = []
            self.update()
            return
        clamped = [max(0.0, min(1.0, float(b))) for b in bins]
        if len(clamped) != len(self._bins):
            self._bins = clamped
            self._peaks = [0.0] * len(clamped)
        else:
            self._bins = clamped
        self._update_peaks()
        self.update()

    def bins(self) -> list[float]:
        return self._bins[:]

    def peaks(self) -> list[float]:
        """The current peak-hold markers, one per bar."""
        return self._peaks[:]

    def set_theme(self, theme: Theme) -> None:
        """Adopt a new theme and repaint."""
        super().set_theme(theme)

    # ---- Painting ------------------------------------------------------

    def panel_style(self):
        """The visualiser's fill and borders."""
        style = self._theme.widgets.spectrum
        return PanelStyle(
            background=style.background,
            gradient=style.gradient,
            border_top=style.border_top,
            border_bottom=style.border_bottom,
        )

    def paint_overlay(self, painter: QPainter) -> None:
        """Draw the bars, then let the panel's texture sit on top."""
        self._paint_bars(painter)
        super().paint_overlay(painter)

    def _paint_bars(self, painter: QPainter) -> None:
        if not self._bins:
            return

        rect = self.rect()
        n = len(self._bins)
        if rect.width() <= 0 or rect.height() <= 0:
            return

        style = self._theme.widgets.spectrum
        bar_w = rect.width() / n
        if style.bar_gap_px is not None:
            gap = max(1, int(style.bar_gap_px))
        else:
            gap = max(1, int(bar_w * style.bar_gap_ratio))
        draw_w = max(1, int(bar_w - 2 * gap))
        accent = QColor(self._theme.colors.accent)

        for i, value in enumerate(self._bins):
            h = int(rect.height() * value)
            if h < style.bar_min_height:
                h = min(style.bar_min_height, rect.height())
            if h <= 0:
                continue
            x = int(i * bar_w) + gap
            y = rect.height() - h
            bar_rect = QRect(x, y, draw_w, h)
            painter.fillRect(bar_rect, self._bar_brush(accent, bar_rect))

        # Peak-hold markers: a thin line at the highest recent value.
        if style.peak_indicator:
            peak_color = QColor(style.peak_color)
            for i, peak in enumerate(self._peaks):
                if peak <= 0.0:
                    continue
                h = int(rect.height() * peak)
                if h <= 0:
                    continue
                x = int(i * bar_w) + gap
                y = rect.height() - h
                marker = QRect(x, y, draw_w, max(1, style.peak_height))
                painter.fillRect(marker, peak_color)

    def _bar_brush(self, accent: QColor, bar_rect: QRect):
        """The brush for one bar: a gradient if the skin asks for one."""
        style = self._theme.widgets.spectrum
        if not style.bar_gradient:
            return accent

        gradient = QLinearGradient(0, bar_rect.bottom(), 0, bar_rect.top())
        for stop in style.bar_gradient:
            color = QColor(stop.color)
            if style.bar_gradient_alpha < 1.0:
                color.setAlphaF(max(0.0, min(1.0, style.bar_gradient_alpha)))
            gradient.setColorAt(stop.position, color)
        return gradient

    # ---- Peaks ---------------------------------------------------------

    def _update_peaks(self) -> None:
        """Decay the peak markers and hold them at the highest recent value."""
        style = self._theme.widgets.spectrum
        if not style.peak_indicator:
            self._peaks = [0.0] * len(self._bins)
            return
        decay = max(0.0, min(1.0, style.peak_decay))
        self._peaks = [
            max(value, peak * decay) for value, peak in zip(self._bins, self._peaks)
        ]

    # ---- Size hints ----------------------------------------------------

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (Qt naming)
        return QSize(200, 60)

    def sizeHint(self) -> QSize:  # noqa: N802 (Qt naming)
        return QSize(400, 80)
