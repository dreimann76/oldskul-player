"""Developer debug overlay for the Skull Relic interface.

Toggled from the developer's panel. It draws the regions from
``skull_layout.json`` - the very same regions the interface uses for
hit testing - so a misaligned overlay means a real geometry problem
rather than a separate overlay problem.

What it shows:

* interactive regions (controls, drag area) as outlined boxes
* the eye illumination masks
* the marquee curve and the right-eye text zones
* the live mouse position in window, source and normalized coordinates
* the region currently under the cursor
* the current scale
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen

from .geometry import (
    ROLE_CONTROL,
    ROLE_DECORATIVE,
    ROLE_DRAG,
    ROLE_MASK,
    ROLE_PATH,
    ROLE_TEXT,
    SkullGeometry,
)
from .renderer import SkullRenderer, region_path

#: Outline colour per region role.
ROLE_COLORS = {
    ROLE_CONTROL: QColor(255, 92, 92),
    ROLE_DRAG: QColor(96, 190, 255),
    ROLE_MASK: QColor(120, 255, 140),
    ROLE_PATH: QColor(255, 214, 92),
    ROLE_TEXT: QColor(214, 140, 255),
    ROLE_DECORATIVE: QColor(150, 150, 150),
}

_FILL = {
    ROLE_CONTROL: QColor(255, 92, 92, 34),
    ROLE_DRAG: QColor(96, 190, 255, 26),
    ROLE_MASK: QColor(120, 255, 140, 20),
    ROLE_PATH: QColor(255, 214, 92, 20),
    ROLE_TEXT: QColor(214, 140, 255, 24),
    ROLE_DECORATIVE: QColor(150, 150, 150, 16),
}


class SkullDebugOverlay:
    """Draws the layout geometry over the skull."""

    def __init__(self, geometry: SkullGeometry, renderer: SkullRenderer) -> None:
        self._geometry = geometry
        self._renderer = renderer

    # ---- Painting --------------------------------------------------------

    def paint(
        self,
        painter: QPainter,
        scale: float,
        scale_factor: float = 1.0,
        mouse: Optional[tuple[float, float]] = None,
        hovered: Optional[str] = None,
    ) -> None:
        """Paint the overlay.

        ``mouse`` is the cursor position in window coordinates;
        ``hovered`` is the id of the region under the cursor.
        """
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)

        font = QFont(painter.font())
        font.setPointSize(8)
        painter.setFont(font)

        for region in self._geometry.regions.values():
            color = ROLE_COLORS.get(region.role, ROLE_COLORS[ROLE_DECORATIVE])
            # Draw the region the interface actually hit-tests, not the
            # bare artwork bounds, so the overlay tells the truth.
            drawn = (
                self._geometry.expanded_region(region, scale)
                if region.role == ROLE_CONTROL
                else region
            )
            path = region_path(drawn, scale)
            painter.setBrush(_FILL.get(region.role, _FILL[ROLE_DECORATIVE]))
            pen = QPen(color)
            pen.setWidthF(1.5)
            if region.role in (ROLE_MASK, ROLE_PATH):
                pen.setStyle(Qt.DashLine)
                pen.setDashPattern([4, 3])
            painter.setPen(pen)
            painter.drawPath(path)

            if region.role in (ROLE_CONTROL, ROLE_DRAG):
                self._draw_label(painter, path.boundingRect(), color, region.label)

        self._paint_readout(painter, scale, scale_factor, mouse, hovered)
        painter.restore()

    def _draw_label(
        self, painter: QPainter, box: QRectF, color: QColor, text: str
    ) -> None:
        """Draw a small label above a region."""
        painter.setPen(QPen(color))
        painter.drawText(
            QRectF(box.left(), box.top() - 15, 240, 15),
            Qt.AlignLeft | Qt.AlignVCenter,
            text,
        )

    def _paint_readout(
        self,
        painter: QPainter,
        scale: float,
        scale_factor: float,
        mouse: Optional[tuple[float, float]],
        hovered: Optional[str],
    ) -> None:
        """The coordinate inspector."""
        lines = [
            f"scale {scale_factor:g}x   (artwork px -> window px: {scale:.4f})"
        ]
        if mouse is not None:
            wx, wy = mouse
            sx, sy = self._geometry.window_to_source(wx, wy, scale)
            nx, ny = self._geometry.normalized(sx, sy)
            lines.append(f"window  {wx:7.1f}, {wy:7.1f}")
            lines.append(f"source  {sx:7.1f}, {sy:7.1f}")
            lines.append(f"norm    {nx:7.4f}, {ny:7.4f}")
        lines.append(f"hovered {hovered or '(none)'}")

        width = 240
        height = 18 * len(lines) + 12
        box = QRectF(8, 8, width, height)
        painter.setBrush(QColor(0, 0, 0, 170))
        painter.setPen(QPen(QColor(0, 255, 255, 200)))
        painter.drawRect(box)
        painter.setPen(QPen(QColor(180, 255, 255)))
        for index, line in enumerate(lines):
            painter.drawText(
                QRectF(box.left() + 6, box.top() + 4 + index * 18, width - 12, 18),
                Qt.AlignLeft | Qt.AlignVCenter,
                line,
            )
