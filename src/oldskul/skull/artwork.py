"""Artwork preparation for the Skull Relic interface.

Some of the skull's features are baked into the artwork: the play/pause
socket shows a pause symbol and the jaw shows a seek bar filled to a
fixed position. To make them live, the baked pixels are replaced with
texture taken from the surrounding artwork and the live elements are
drawn on top at runtime.

The relic's runes are baked in too, and are left alone: the lower jaw
carries the donor's own seven letters and the crown's Dagaz is the
donor's, so there is nothing to carve at run time.

Everything here happens once, at load time, on a copy of the source
image. The results are cached, so painting the interface stays cheap.
"""

from __future__ import annotations

import logging
from typing import Optional

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QImage,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
)

from .geometry import SkullGeometry

logger = logging.getLogger(__name__)

#: A column of the artwork's jaw that is neither the baked seek fill
#: nor the baked skull marker, so the empty groove can be rebuilt from
#: it.
_CLEAN_TRACK_COLUMN = 610

#: How bright a pixel has to be to count as part of a baked glyph.
_GLYPH_BRIGHTNESS = 150.0

#: The mute glyph's sound waves are painted out with a lower
#: threshold than the rest, so their glow goes with them and the
#: socket's own shading is left alone.
_MUTE_ERASE_BRIGHTNESS = 55.0


def _is_amber(r: int, g: int, b: int) -> bool:
    """The saturated orange the illuminated artwork uses."""
    return r > 170 and 60 < g < 210 and b < 80 and (r - b) > 110


def _is_yellow(r: int, g: int, b: int) -> bool:
    """The pale yellow of the pause bars."""
    return r > 200 and g > 185 and b < 205 and (g - b) > 55


def _bright_runs(
    profile: list, threshold: int = 90
) -> list[tuple[int, int]]:
    """The runs of bright pixels in a column of the artwork.

    The returned runs are inclusive of their first and last row.
    """
    runs = []
    start = None
    for index, colour in enumerate(profile):
        if sum(colour.getRgb()[:3]) // 3 > threshold:
            if start is None:
                start = index
        elif start is not None:
            runs.append((start, index - 1))
            start = None
    if start is not None:
        runs.append((start, len(profile) - 1))
    return runs


def _between_rims(profile: list) -> Optional[range]:
    """The rows of a column that lie between the slot's two rims.

    The groove in the jaw is a hollow with a rim above it and another
    below, and the baked seek bar and the baked marker both sit in the
    hollow. The interior is what is between them, and that is all that
    has to be rebuilt.
    """
    runs = _bright_runs(profile)
    if len(runs) < 2:
        return None
    return range(runs[0][1] + 1, runs[-1][0])


class SkullArtwork:
    """The skull artwork, prepared for live rendering.

    Attributes
    ----------
    playing
        The artwork with the pause bars intact - the correct glyph
        while the music is playing.
    paused
        The artwork with a play triangle in place of the pause bars.
    cleaned
        The artwork with the baked seek fill removed, ready for the
        live progress bar.
    """

    def __init__(self, image: QImage, geometry: SkullGeometry) -> None:
        self._original = image
        self._geometry = geometry
        self._playing: Optional[QImage] = None
        self._paused: Optional[QImage] = None
        self._playing_muted: Optional[QImage] = None
        self._paused_muted: Optional[QImage] = None
        self._cleaned: Optional[QImage] = None
        self._handle: Optional[QPixmap] = None

    # ---- Accessors -------------------------------------------------------

    def source(self) -> QImage:
        """The artwork, ready to draw.

        The relic's runes are baked into the artwork: the lower jaw
        carries the donor's own seven letters, and the crown's Dagaz is
        the donor's, taken from its forehead.  Nothing is carved at run
        time, so this is the artwork as it was loaded.
        """
        return self._original

    def original(self) -> QImage:
        """The artwork as it was loaded."""
        return self._original

    def geometry(self) -> SkullGeometry:
        """The layout the artwork was prepared against."""
        return self._geometry

    def playing(self, muted: bool = False) -> QImage:
        """Artwork with the pause glyph - the state while playing."""
        if muted:
            if self._playing_muted is None:
                self._playing_muted = self._erase_mute_waves(
                    self._clean_seek_track(self.source())
                )
            return self._playing_muted
        if self._playing is None:
            self._playing = self._clean_seek_track(self.source())
        return self._playing

    def paused(self, muted: bool = False) -> QImage:
        """Artwork with a play triangle where the pause bars were."""
        if muted:
            if self._paused_muted is None:
                self._paused_muted = self._erase_mute_waves(
                    self._draw_play_glyph(self._clean_seek_track(self.source()))
                )
            return self._paused_muted
        if self._paused is None:
            base = self._clean_seek_track(self.source())
            self._paused = self._draw_play_glyph(base)
        return self._paused

    def _erase_mute_waves(self, image: QImage) -> QImage:
        """The mute glyph with its sound waves painted out.

        A muted speaker has no waves, so they are covered with the
        colour of the socket beside them - taken row by row, so the
        socket's own shading carries through instead of a flat patch.
        """
        region = self._geometry.regions.get("glyph_mute_waves")
        if region is None:
            return image
        x0, y0, x1, y1 = region.bounding_box()

        out = image.copy()
        painter = QPainter(out)
        for y in range(int(y0), int(y1) + 1):
            if not (0 <= y < out.height()):
                continue
            # The colour of the socket just to the left of the waves.
            background = None
            for x in range(int(x0) - 4, int(x1) + 1):
                if not (0 <= x < out.width()):
                    continue
                colour = out.pixelColor(x, y)
                bright = (colour.red() + colour.green() + colour.blue()) / 3
                if bright > _MUTE_ERASE_BRIGHTNESS:
                    if background is not None and x >= int(x0):
                        painter.setPen(background)
                        painter.drawPoint(x, y)
                else:
                    background = QColor(colour)
        painter.end()
        return out

    def seek_handle(self) -> Optional[QPixmap]:
        """The jaw's baked skull marker, cut out of the artwork.

        The interface draws a rune at the playback position instead, so
        the baked one is erased from the artwork. This returns the
        baked pixels, which is of interest to the tests and to anyone
        inspecting the artwork.
        """
        if self._handle is not None:
            return self._handle
        region = self._geometry.regions.get("seek_marker_baked")
        if region is None:
            region = self._geometry.regions.get("seek_handle")
        if region is None:
            return None
        x0, y0, x1, y1 = region.bounding_box()
        rect = QRect(int(x0), int(y0), int(x1 - x0) + 1, int(y1 - y0) + 1)
        rect = rect.intersected(self._original.rect())
        if rect.isEmpty():
            return None
        self._handle = QPixmap.fromImage(self._original.copy(rect))
        return self._handle

    # ---- Surgery ---------------------------------------------------------

    def _clean_seek_track(self, image: QImage) -> QImage:
        """Rebuild the empty groove along the whole track.

        The artwork bakes a filled bar and a skull marker into the jaw.
        Erasing them piecemeal leaves the groove's texture
        inconsistent - a smooth patch where the fill was, and another
        where the marker was - so the groove is rebuilt from a column
        of the artwork that carries neither, and laid across the
        whole track.

        Only the groove's *interior* is rebuilt, though. The slot's
        rims are the artwork's own bronze and they curve with the jaw;
        laying a column's profile over the whole band straightened them
        into two lines that cut across the sculpture and hid it. So the
        interior - the hollow between the rims, which is all the baked
        bar and the baked marker reach into - is rebuilt, and the rims
        are left as the artist drew them.
        """
        track = self._geometry.regions.get("seek_groove")
        if track is None:
            track = self._geometry.regions.get("seek_track")
        if track is None:
            return image.copy()
        x0, y0, x1, y1 = (int(v) for v in track.bounding_box())
        if not (0 <= _CLEAN_TRACK_COLUMN < image.width()):
            return image.copy()

        top = max(0, y0)
        bottom = min(image.height(), y1 + 1)
        profile = [
            image.pixelColor(_CLEAN_TRACK_COLUMN, y) for y in range(top, bottom)
        ]

        # The interior is what lies between the slot's two rims: the
        # first bright run in the column is the upper rim and the last
        # is the lower one.
        interior = _between_rims(profile)
        if interior is None:
            interior = range(len(profile))

        out = image.copy()
        painter = QPainter(out)
        painter.setCompositionMode(QPainter.CompositionMode_Source)
        for x in range(max(0, x0), min(image.width(), x1 + 1)):
            for offset in interior:
                painter.fillRect(
                    QRect(x, top + offset, 1, 1), QBrush(profile[offset])
                )

        # The baked skull stands proud of the groove's interior - its
        # cranium is above the upper rim and its jaw below the lower
        # one - so its own stretch of the band is rebuilt in full.
        marker = self._geometry.regions.get("seek_marker_baked")
        if marker is not None:
            mx0, _my0, mx1, _my1 = marker.bounding_box()
            for x in range(
                max(0, int(mx0)), min(image.width(), int(mx1) + 1)
            ):
                for offset in range(len(profile)):
                    painter.fillRect(
                        QRect(x, top + offset, 1, 1), QBrush(profile[offset])
                    )
        painter.end()
        return out

    def _draw_play_glyph(self, image: QImage) -> QImage:
        """Replace the pause bars with a play triangle.

        The bars are erased by copying the clean tooth texture from
        alongside them, so the replacement sits in the same surface.
        """
        region = self._geometry.regions.get("glyph_play_pause")
        if region is None:
            return image.copy()
        gx0, gy0, gx1, gy1 = region.bounding_box()
        gx0, gy0 = int(gx0), int(gy0)
        gx1, gy1 = int(gx1), int(gy1)

        out = image.copy()
        painter = QPainter(out)
        painter.setCompositionMode(QPainter.CompositionMode_Source)

        # Erase the bars by copying the clean texture from the left.
        source_x = gx0 - 44
        for y in range(gy0, gy1 + 1):
            for x in range(gx0, gx1 + 1):
                r, g, b, _ = image.pixelColor(x, y).getRgb()
                if not (_is_yellow(r, g, b) or _is_amber(r, g, b)):
                    continue
                sx = source_x + (x - gx0)
                if 0 <= sx < image.width() and 0 <= y < image.height():
                    painter.fillRect(
                        QRect(sx, y, 1, 1), QBrush(image.pixelColor(sx, y))
                    )
        painter.end()

        # Now draw the play triangle over the socket.
        bar_w = 13
        gap = 12
        base_x = gx0 + 9
        apex_x = gx1 - 10
        mid_y = (gy0 + gy1) // 2
        top_y = gy0 + 4
        bottom_y = gy1 - 4

        path = QPainterPath()
        path.moveTo(base_x, top_y)
        path.lineTo(apex_x, mid_y)
        path.lineTo(base_x, bottom_y)
        path.closeSubpath()

        painter = QPainter(out)
        painter.setRenderHint(QPainter.Antialiasing, True)

        # The orange halo the other glyphs have.
        for width, alpha in ((26, 18), (18, 30), (12, 55)):
            pen = QPen(QColor(255, 120, 0, alpha))
            pen.setWidth(width)
            painter.setPen(pen)
            painter.setBrush(Qt.NoBrush)
            painter.drawPath(path)

        gradient = QLinearGradient(0, top_y, 0, bottom_y)
        gradient.setColorAt(0.0, QColor(255, 252, 205))
        gradient.setColorAt(0.5, QColor(255, 236, 120))
        gradient.setColorAt(1.0, QColor(255, 186, 40))
        painter.setPen(Qt.NoPen)
        painter.setBrush(QBrush(gradient))
        painter.drawPath(path)
        painter.end()
        return out
