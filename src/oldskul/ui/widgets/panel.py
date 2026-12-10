"""A reusable skinnable panel.

Several widgets in this app paint their own background rather than
letting QSS do it, because QSS cannot express a gradient bezel, a tiled
scanline overlay or a per-bar gradient. :class:`SkinnedPanel` factors
out the part they share - a themed fill, per-edge borders and an optional
tiled texture - so each widget only has to describe what is specific to
it.

The split follows the Phase 2 note in ``lcd_display.py``: the background
is painted first, then ``super().paintEvent()`` dispatches child
painting with **no** ``QPainter`` active on the widget, then any overlay
is drawn on top. Starting a second painter while one is still active on
the same widget is a documented Qt re-entrancy hazard.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame

from oldskul.ui.theme_manager import ThemeManager
from oldskul.ui.themes import PanelStyle, Theme


def draw_frame_art(
    painter: QPainter,
    rect: QRect,
    svg_path,
    slice_px: int,
    fill_middle: bool = True,
) -> bool:
    """Draw an SVG as a 9-sliced frame over ``rect``.

    The source is cut into four corners, four edges and a middle at
    ``slice_px``. The corners are drawn 1:1 and the edges are stretched
    along one axis, so a square source can frame a widget of any shape
    without distorting its detail - the rivets on a corner stay circular
    however wide the frame ends up.

    With ``fill_middle`` false the middle region is left alone, so the
    graphic reads as a *frame* rather than a panel and whatever is
    underneath (a themed well colour, say) shows through.

    Returns True if the graphic was drawn.
    """
    renderer = QSvgRenderer(str(svg_path))
    if not renderer.isValid():
        return False

    size = renderer.defaultSize()
    if not size.isValid() or size.width() <= 0 or size.height() <= 0:
        return False

    source = QPixmap(size)
    source.fill(Qt.transparent)
    painter_source = QPainter(source)
    renderer.render(painter_source)
    painter_source.end()

    sw, sh = source.width(), source.height()
    cut = max(0, min(int(slice_px), min(sw, sh) // 2))
    if cut <= 0:
        return False

    w, h = rect.width(), rect.height()
    if w <= 2 * cut or h <= 2 * cut:
        # Too small to slice; fall back to the whole graphic, stretched.
        painter.drawPixmap(rect, source)
        return True

    # Source regions: 4 corners, 4 edges, 1 middle.
    src_tl = (0, 0, cut, cut)
    src_tr = (sw - cut, 0, cut, cut)
    src_bl = (0, sh - cut, cut, cut)
    src_br = (sw - cut, sh - cut, cut, cut)
    src_top = (cut, 0, sw - 2 * cut, cut)
    src_bottom = (cut, sh - cut, sw - 2 * cut, cut)
    src_left = (0, cut, cut, sh - 2 * cut)
    src_right = (sw - cut, cut, cut, sh - 2 * cut)
    src_mid = (cut, cut, sw - 2 * cut, sh - 2 * cut)

    # Target regions.
    dst_tl = (0, 0, cut, cut)
    dst_tr = (w - cut, 0, cut, cut)
    dst_bl = (0, h - cut, cut, cut)
    dst_br = (w - cut, h - cut, cut, cut)
    dst_top = (cut, 0, w - 2 * cut, cut)
    dst_bottom = (cut, h - cut, w - 2 * cut, cut)
    dst_left = (0, cut, cut, h - 2 * cut)
    dst_right = (w - cut, cut, cut, h - 2 * cut)
    dst_mid = (cut, cut, w - 2 * cut, h - 2 * cut)

    for src, dst in (
        (src_tl, dst_tl), (src_tr, dst_tr),
        (src_bl, dst_bl), (src_br, dst_br),
        (src_top, dst_top), (src_bottom, dst_bottom),
        (src_left, dst_left), (src_right, dst_right),
    ):
        painter.drawPixmap(QRect(*dst), source, QRect(*src))

    if fill_middle:
        painter.drawPixmap(QRect(*dst_mid), source, QRect(*src_mid))

    return True


class SkinnedPanel(QFrame):
    """A frame that paints a themed background.

    Subclasses override :meth:`panel_style` to describe their fill and
    :meth:`paint_overlay` to add anything drawn on top of the content.
    """

    def __init__(
        self,
        theme: Theme,
        parent=None,
        theme_manager: Optional[ThemeManager] = None,
    ) -> None:
        super().__init__(parent)
        self._theme = theme
        self._theme_manager = theme_manager or ThemeManager()
        self._texture_pixmap: Optional[QPixmap] = None

        self.setFrameShape(QFrame.NoFrame)
        self._refresh_texture()

    # ---- Theme -----------------------------------------------------------

    def set_theme(self, theme: Theme) -> None:
        """Adopt a new theme and repaint. Used for live theme switching."""
        self._theme = theme
        self._refresh_texture()
        self.update()

    def theme(self) -> Theme:
        return self._theme

    def panel_style(self) -> PanelStyle:
        """The fill and border description for this panel.

        The default is an unstyled panel; subclasses override it.
        """
        return PanelStyle()

    def frame_art(self) -> tuple[Optional[object], int]:
        """The 9-sliced frame graphic for this panel, if it has one.

        Returns ``(asset_path, slice_px)``. The default is no frame art.
        """
        return (None, 0)

    def frame_fill_middle(self) -> bool:
        """Whether the frame graphic's middle region is painted too.

        False draws the graphic as a ring only, letting whatever is
        underneath (a themed well colour, say) show through.
        """
        return True

    # ---- Painting --------------------------------------------------------

    def paintEvent(self, event) -> None:  # noqa: N802 (Qt naming)
        # Pass 1: the panel's own background, then its texture. The
        # texture is the panel's *surface*, so it belongs under the
        # content - a motif painted over the text would only obscure it.
        painter = QPainter(self)
        self.paint_panel(painter, self.rect())
        self.paint_texture(painter, self.rect())
        painter.end()

        # Pass 1b: the 9-sliced frame graphic, over the fill but under
        # the content.
        path, cut = self.frame_art()
        if path is not None:
            painter = QPainter(self)
            draw_frame_art(
                painter, self.rect(), path, cut, self.frame_fill_middle()
            )
            painter.end()

        # Pass 2: children, with no painter active on this widget.
        super().paintEvent(event)

        # Pass 3: overlays, on top of the content.
        painter = QPainter(self)
        self.paint_overlay(painter)
        painter.end()

    def paint_texture(self, painter: QPainter, rect) -> None:
        """Tile the panel's texture over ``rect``."""
        if self._texture_pixmap is not None:
            painter.drawTiledPixmap(rect, self._texture_pixmap)

    def resolve_frame_art(self, asset_key):
        """Resolve a frame-art asset key to a path, or None."""
        if not asset_key:
            return None
        path = self._theme_manager.maybe_asset_path(self._theme, asset_key)
        if path is None or not path.exists():
            return None
        return path

    def paint_panel(self, painter: QPainter, rect) -> None:
        """Paint the fill and borders. Called before the children."""
        style = self.panel_style()

        if style.gradient:
            gradient = QLinearGradient(0, rect.top(), 0, rect.bottom())
            for stop in style.gradient:
                gradient.setColorAt(stop.position, QColor(stop.color))
            painter.fillRect(rect, gradient)
        elif style.background:
            painter.fillRect(rect, QColor(style.background))

        width = max(0, style.border_width)
        if width:
            if style.border_top:
                painter.fillRect(
                    rect.left(), rect.top(), rect.width(), width,
                    QColor(style.border_top),
                )
            if style.border_bottom:
                painter.fillRect(
                    rect.left(), rect.bottom() - width, rect.width(), width,
                    QColor(style.border_bottom),
                )
            if style.border_left:
                painter.fillRect(
                    rect.left(), rect.top(), width, rect.height(),
                    QColor(style.border_left),
                )
            if style.border_right:
                painter.fillRect(
                    rect.right() - width, rect.top(), width, rect.height(),
                    QColor(style.border_right),
                )

    def paint_overlay(self, painter: QPainter) -> None:
        """Paint anything that belongs on top of the content."""

    # ---- Texture ---------------------------------------------------------

    def _refresh_texture(self) -> None:
        """Rebuild the tiled texture pixmap for the current theme."""
        self._texture_pixmap = None
        key = self.panel_style().texture
        if not key:
            return

        path = self._theme_manager.maybe_asset_path(self._theme, key)
        if path is None or not path.exists():
            return

        pixmap = QPixmap(str(path))
        if pixmap.isNull():
            return

        alpha = self.panel_style().texture_alpha
        if alpha < 1.0:
            # Fade by compositing through a painter - walking the pixels
            # in Python would be needlessly slow for a tiled texture.
            faded = QPixmap(pixmap.size())
            faded.fill(Qt.transparent)
            painter = QPainter(faded)
            painter.setOpacity(alpha)
            painter.drawPixmap(0, 0, pixmap)
            painter.end()
            pixmap = faded

        scale = self.panel_style().texture_scale
        if scale != 1.0:
            pixmap = pixmap.scaled(
                max(1, int(pixmap.width() * scale)),
                max(1, int(pixmap.height() * scale)),
                Qt.KeepAspectRatio,
                Qt.SmoothTransformation,
            )

        self._texture_pixmap = pixmap
