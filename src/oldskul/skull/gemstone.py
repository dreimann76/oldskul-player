"""The small faceted gemstone in the nasal cavity.

The gem is the current track's status: dark, smoky metal when the
track is not a favourite, and deep ruby when it is. It is drawn from
scratch rather than from a picture, so that it stays crisp at
whatever size the skull happens to be drawn at, and so that its facets
catch the light the same way every time.

The stone is cut as a round brilliant seen from above: a flat table in
the middle, a ring of crown facets running out to the girdle, and a
bronze setting around it. Each facet is shaded from the direction it
faces, so the stone reads as a solid rather than a flat shape.

The stone is very small on the screen, so its geometry is worked out
once for each size and kept. Only the colours change from frame to
frame.
"""

from __future__ import annotations

import math

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QPainter,
    QPolygonF,
    QRadialGradient,
)

#: How many sides the stone is cut with. It is drawn very small, so
#: the fewer sides it has the more each of them shows.
SIDES = 6

#: How far in the table - the flat top of the stone - sits, as a
#: fraction of the stone's own radius.
TABLE = 0.40

#: Where the light comes from. The stone is lit from the upper left,
#: the same way as the rest of the relic.
LIGHT = (-0.55, -0.83)

#: The colours the stone is cut between, dark and light, for each of
#: its two states. The unmarked stone is smoky charcoal and bronze,
#: and it is darker than the metal around it, so that it stays a
#: quiet thing in the nose.
UNLIT_DARK = QColor(17, 15, 14)
UNLIT_LIGHT = QColor(86, 74, 60)
LIT_DARK = QColor(74, 6, 18)
LIT_LIGHT = QColor(218, 52, 62)

#: The bronze the stone is set in.
SETTING = QColor(158, 116, 60)
SETTING_EDGE = QColor(70, 49, 24)

#: How much of the stone's radius the setting takes.
SETTING_WIDTH = 0.26

#: The cut of the stone, by the size it is drawn at.
_cuts: dict[int, dict] = {}


def _mix(a: QColor, b: QColor, amount: float) -> QColor:
    """One colour between two."""
    amount = max(0.0, min(1.0, amount))
    return QColor(
        int(a.red() + (b.red() - a.red()) * amount),
        int(a.green() + (b.green() - a.green()) * amount),
        int(a.blue() + (b.blue() - a.blue()) * amount),
    )


def _shade(centroid: QPointF) -> float:
    """How brightly a facet catches the light, from 0 to 1.

    The facet's own direction is taken from where it sits on the
    stone, so the facets facing the light are the bright ones.
    """
    length = math.hypot(centroid.x(), centroid.y())
    if length < 1e-6:
        return 0.5
    facing = (
        (centroid.x() / length) * LIGHT[0]
        + (centroid.y() / length) * LIGHT[1]
    )
    # A facet's own tilt makes it catch a little more or less. The
    # range is kept narrow, because the stone is drawn very small and
    # a hard difference between two facets reads as a shard.
    amount = 0.5 + 0.30 * facing
    return max(0.0, min(1.0, amount))


def _cut(radius: float) -> dict:
    """The stone's geometry, for a size.

    The cut does not change from frame to frame, so it is worked out
    once for each size and kept.
    """
    key = max(1, int(round(radius)))
    cached = _cuts.get(key)
    if cached is not None:
        return cached

    stone = radius * (1.0 - SETTING_WIDTH)
    girdle = [
        QPointF(
            radius * 0.0
            + stone * math.cos(math.radians(30.0 + i * 360.0 / SIDES)),
            stone * math.sin(math.radians(30.0 + i * 360.0 / SIDES)),
        )
        for i in range(SIDES)
    ]
    table = [
        QPointF(
            stone * TABLE * math.cos(
                math.radians(30.0 + i * 360.0 / SIDES)
            ),
            stone * TABLE * math.sin(
                math.radians(30.0 + i * 360.0 / SIDES)
            ),
        )
        for i in range(SIDES)
    ]

    # The crown: two facets to a side, so that the stone shows a
    # different brightness on each half of every facet.
    facets = []
    for i in range(SIDES):
        following = (i + 1) % SIDES
        for corners in (
            (girdle[i], girdle[following], table[i]),
            (girdle[following], table[following], table[i]),
        ):
            middle = QPointF(
                (corners[0].x() + corners[1].x() + corners[2].x()) / 3.0,
                (corners[0].y() + corners[1].y() + corners[2].y()) / 3.0,
            )
            facets.append((
                QPolygonF(list(corners)),
                _shade(middle),
            ))

    cut = {
        "stone": stone,
        "girdle": girdle,
        "table": QPolygonF(table),
        "facets": facets,
        "setting_edge": radius,
        "setting_rim": radius * (1.0 - SETTING_WIDTH * 0.5),
    }
    _cuts[key] = cut
    return cut


def draw_gem(
    painter: QPainter,
    centre: QPointF,
    radius: float,
    lit: float = 0.0,
    pulse: float = 0.0,
) -> None:
    """Draw the stone, in its setting, at a place.

    ``lit`` is how far the stone has turned towards the ruby - 0 is
    the dark, smoky stone and 1 the ruby - and ``pulse`` swells its
    light for a moment.  A negative pulse is the other way round: the
    stone is being put out rather than lit up.
    """
    if radius <= 0.5:
        return
    lit = max(0.0, min(1.0, lit))
    pulse = max(-1.0, min(1.0, pulse))
    # How much the stone flares. A pulse going the other way makes it
    # dim rather than flare.
    flare = max(0.0, pulse)

    dark = _mix(UNLIT_DARK, LIT_DARK, lit)
    light = _mix(UNLIT_LIGHT, LIT_LIGHT, lit)
    cut = _cut(radius)
    stone = cut["stone"]

    painter.save()
    painter.setPen(Qt.NoPen)

    # The setting: a bronze rim with a darker edge outside it.
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setBrush(QBrush(SETTING_EDGE))
    painter.drawEllipse(centre, cut["setting_edge"], cut["setting_edge"])
    painter.setBrush(QBrush(SETTING))
    painter.drawEllipse(centre, cut["setting_rim"], cut["setting_rim"])

    # The facets are only a pixel or two across, so they are drawn
    # without smoothing: there is nothing for the smoothing to do.
    painter.setRenderHint(QPainter.Antialiasing, False)
    painter.translate(centre)
    for polygon, shade in cut["facets"]:
        painter.setBrush(QBrush(_mix(dark, light, shade)))
        painter.drawPolygon(polygon)

    # The table: flat, and a little darker than the facets around it,
    # so that the stone reads as cut rather than as a flat disc.
    painter.setBrush(QBrush(_mix(dark, light, 0.30 + 0.2 * flare)))
    painter.drawPolygon(cut["table"])
    painter.translate(-centre)

    # The light inside the stone. It is barely there until the stone
    # is marked, and the pulse makes it swell.
    glow = lit * 0.35 + flare * 0.4
    if glow > 0.01:
        gradient = QRadialGradient(centre, stone * 1.05)
        gradient.setColorAt(0.0, QColor(255, 120, 110, int(150 * glow)))
        gradient.setColorAt(0.6, QColor(220, 40, 50, int(80 * glow)))
        gradient.setColorAt(1.0, QColor(180, 20, 30, 0))
        painter.setCompositionMode(QPainter.CompositionMode_Plus)
        painter.setBrush(QBrush(gradient))
        painter.drawEllipse(centre, stone * 1.05, stone * 1.05)

    # A small glint on the table's upper edge.
    glint = QPointF(
        centre.x() - stone * 0.26, centre.y() - stone * 0.26
    )
    painter.setRenderHint(QPainter.Antialiasing, True)
    painter.setCompositionMode(QPainter.CompositionMode_Plus)
    painter.setBrush(QBrush(QColor(255, 238, 214, 70 + int(60 * lit))))
    painter.drawEllipse(glint, stone * 0.11, stone * 0.11)

    painter.restore()
