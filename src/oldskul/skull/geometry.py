"""Geometry for the Skull Relic presentation mode.

``skull_layout.json`` is the single source of truth for the skull's
spatial configuration. This module parses it, validates it, and provides
the one coordinate transformation shared by painting, hit testing and
the debug overlay.

Coordinate system
-----------------
All coordinates in the layout file are **source-image pixels** - the
pixel grid of ``skull_base.png``. The window renders the artwork at
some scale, and every consumer maps through :meth:`SkullGeometry.
window_to_source` (or its inverse) so that the painted result, the
hit-tested result and the debug overlay can never disagree.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

#: Bumped when the layout file format changes incompatibly.
LAYOUT_SCHEMA_VERSION = 1

#: Roles a region can play. The debug overlay draws each role in its
#: own colour.
ROLE_CONTROL = "control"
ROLE_DRAG = "drag"
ROLE_MASK = "mask"
ROLE_PATH = "path"
ROLE_TEXT = "text"
ROLE_DECORATIVE = "decorative"
#: A glyph the artwork bakes in but the interface re-draws (play/pause).
ROLE_GLYPH = "glyph"
#: A track the artwork bakes in but the interface re-draws (the jaw bar).
ROLE_TRACK = "track"
#: A movable marker on a track (the jaw's skull handle).
ROLE_MARKER = "marker"
#: A gauge the interface draws a level against (the volume scale).
ROLE_GAUGE = "gauge"

KNOWN_ROLES = frozenset(
    {
        ROLE_CONTROL,
        ROLE_DRAG,
        ROLE_MASK,
        ROLE_PATH,
        ROLE_TEXT,
        ROLE_DECORATIVE,
        ROLE_GLYPH,
        ROLE_TRACK,
        ROLE_MARKER,
        ROLE_GAUGE,
    }
)

#: Region shapes understood by the layout file.
KIND_RECT = "rect"
KIND_ELLIPSE = "ellipse"
KIND_POLYGON = "polygon"
KIND_POLYLINE = "polyline"
KIND_ARC = "arc"

KNOWN_KINDS = frozenset(
    {KIND_RECT, KIND_ELLIPSE, KIND_POLYGON, KIND_POLYLINE, KIND_ARC}
)

#: Controls the interface cannot work without. Optional regions
#: (minimize, close, playlist toggle) are listed separately and are
#: simply not required to be present.
REQUIRED_CONTROLS = (
    "control_prev",
    "control_play_pause",
    "control_stop",
    "control_next",
    "control_shuffle",
    "control_repeat",
    "control_volume",
    "control_seek",
)

REQUIRED_REGIONS = REQUIRED_CONTROLS + ("drag_forehead",)

#: Smallest comfortable hit target, in logical pixels. At the smallest
#: preset scale (75%) the teeth's glyphs shrink to around 20 logical
#: pixels, which is a fiddly mouse target, so control regions are
#: grown to this size before they are tested.
MIN_HIT_SIZE = 30.0


class SkullGeometryError(Exception):
    """Raised when the layout file is unusable.

    The message is meant to be shown to a developer or logged verbatim:
    it says what is wrong and which key to fix.
    """


@dataclass(frozen=True)
class Region:
    """A named geometric region in source-image coordinates.

    ``points`` carries different data per ``kind``:

    ==============  ==================================================
    ``rect``        ``[[x0, y0], [x1, y1]]``
    ``ellipse``     ``[[cx, cy], [rx, ry]]``
    ``polygon``     ``[[x, y], ...]`` - closed
    ``polyline``    ``[[x, y], ...]`` - open
    ``arc``         ``[[cx, cy], [rx, ry], [start_deg, span_deg]]``
    ==============  ==================================================
    """

    id: str
    kind: str
    role: str
    points: tuple[tuple[float, float], ...]
    label: str = ""

    def __post_init__(self) -> None:
        if self.kind not in KNOWN_KINDS:
            raise SkullGeometryError(
                f"Region {self.id!r}: unknown kind {self.kind!r}. "
                f"Expected one of {sorted(KNOWN_KINDS)}."
            )
        if self.role not in KNOWN_ROLES:
            raise SkullGeometryError(
                f"Region {self.id!r}: unknown role {self.role!r}. "
                f"Expected one of {sorted(KNOWN_ROLES)}."
            )

    # ---- Queries ---------------------------------------------------------

    def bounding_box(self) -> tuple[float, float, float, float]:
        """``(x0, y0, x1, y1)`` of the region's extent."""
        if self.kind == KIND_RECT:
            (x0, y0), (x1, y1) = self.points
            return min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)
        if self.kind == KIND_ELLIPSE:
            (cx, cy), (rx, ry) = self.points
            return cx - rx, cy - ry, cx + rx, cy + ry
        if self.kind == KIND_ARC:
            (cx, cy), (rx, ry), _ = self.points
            return cx - rx, cy - ry, cx + rx, cy + ry
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return min(xs), min(ys), max(xs), max(ys)

    def contains(self, x: float, y: float) -> bool:
        """Is the source-space point inside this region?"""
        if self.kind == KIND_RECT:
            (x0, y0), (x1, y1) = self.points
            return min(x0, x1) <= x <= max(x0, x1) and min(y0, y1) <= y <= max(y0, y1)
        if self.kind == KIND_ELLIPSE:
            (cx, cy), (rx, ry) = self.points
            if rx <= 0 or ry <= 0:
                return False
            return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1.0
        if self.kind in (KIND_POLYGON, KIND_POLYLINE):
            return _point_in_polygon(x, y, self.points)
        if self.kind == KIND_ARC:
            (cx, cy), (rx, ry), (start, span) = self.points
            if rx <= 0 or ry <= 0:
                return False
            if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 > 1.0:
                return False
            return _angle_in_arc(x, y, cx, cy, start, span)
        return False

    def points_scaled(self, scale: float) -> tuple[tuple[float, float], ...]:
        """The region's points multiplied by ``scale``."""
        return tuple((px * scale, py * scale) for px, py in self.points)


def _boxes_overlap(
    a: tuple[float, float, float, float],
    b: tuple[float, float, float, float],
) -> bool:
    """Do two ``(x0, y0, x1, y1)`` boxes overlap?"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _point_in_polygon(
    x: float, y: float, points: Iterable[tuple[float, float]]
) -> bool:
    """Even-odd ray casting test."""
    pts = list(points)
    if len(pts) < 3:
        return False
    inside = False
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            t = (y - y1) / (y2 - y1)
            if x < x1 + t * (x2 - x1):
                inside = not inside
    return inside


def _angle_in_arc(
    x: float, y: float, cx: float, cy: float, start: float, span: float
) -> bool:
    """Is the point's angle within ``start`` .. ``start + span`` degrees?

    A negative span sweeps the other way, which is how the marquee is
    defined - it reads left to right along the bottom of the curve.
    """
    angle = math.degrees(math.atan2(y - cy, x - cx))
    if span < 0:
        start = (start + span) % 360.0
        span = -span
    start = start % 360.0
    end = start + span
    if end <= 360.0:
        return start <= angle <= end
    return angle >= start or angle <= (end - 360.0)


@dataclass
class SkullGeometry:
    """Parsed and validated layout for the skull artwork."""

    schema_version: int
    source_width: int
    source_height: int
    default_width: int
    scales: tuple[float, ...]
    regions: dict[str, Region] = field(default_factory=dict)
    artwork: str = "skull_base.png"
    silhouette_mask: Optional[str] = None
    alpha_threshold: int = 128
    #: Per-eye illumination masks. Each entry names a region (the
    #: geometry the light is bounded by) and a derived mask file (the
    #: pixel-accurate recess, produced by scripts/derive_skull_assets.py).
    eye_masks: dict[str, dict] = field(default_factory=dict)

    # ---- Construction ----------------------------------------------------

    @classmethod
    def from_dict(cls, data: dict) -> "SkullGeometry":
        """Parse a layout dictionary, raising :class:`SkullGeometryError`.

        Every failure names the offending key so the problem can be
        fixed without guessing.
        """
        if not isinstance(data, dict):
            raise SkullGeometryError("Layout root must be a JSON object.")

        version = data.get("schema_version")
        if version != LAYOUT_SCHEMA_VERSION:
            raise SkullGeometryError(
                f"Unsupported layout schema_version {version!r}; "
                f"this build understands {LAYOUT_SCHEMA_VERSION}."
            )

        source = data.get("source")
        if not isinstance(source, dict):
            raise SkullGeometryError("Layout is missing the 'source' object.")
        width = source.get("width")
        height = source.get("height")
        if not isinstance(width, int) or not isinstance(height, int):
            raise SkullGeometryError(
                "Layout 'source.width' and 'source.height' must be integers; "
                f"got {width!r} and {height!r}."
            )
        if width <= 0 or height <= 0:
            raise SkullGeometryError(
                f"Layout source dimensions must be positive; got {width}x{height}."
            )

        default_width = data.get("default_width")
        if not isinstance(default_width, int) or default_width <= 0:
            raise SkullGeometryError(
                "Layout 'default_width' must be a positive integer; "
                f"got {default_width!r}."
            )

        scales = data.get("scales")
        if not isinstance(scales, list) or not scales:
            raise SkullGeometryError("Layout 'scales' must be a non-empty list.")
        cleaned_scales: list[float] = []
        for value in scales:
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                raise SkullGeometryError(
                    f"Layout 'scales' entries must be numbers; got {value!r}."
                )
            if value <= 0:
                raise SkullGeometryError(
                    f"Layout 'scales' entries must be positive; got {value!r}."
                )
            cleaned_scales.append(float(value))

        raw_regions = data.get("regions")
        if not isinstance(raw_regions, dict):
            raise SkullGeometryError("Layout is missing the 'regions' object.")

        regions: dict[str, Region] = {}
        seen_labels: dict[str, str] = {}
        for region_id, spec in raw_regions.items():
            region = _parse_region(region_id, spec, width, height)
            key = region.label.lower()
            if key and key in seen_labels:
                raise SkullGeometryError(
                    f"Region {region_id!r} duplicates the label "
                    f"{region.label!r} already used by {seen_labels[key]!r}. "
                    "Labels must be unique so the debug overlay can tell "
                    "regions apart."
                )
            if key:
                seen_labels[key] = region_id
            regions[region_id] = region

        missing = [rid for rid in REQUIRED_REGIONS if rid not in regions]
        if missing:
            raise SkullGeometryError(
                "Layout is missing required region(s): "
                + ", ".join(missing)
                + ". Add them under 'regions'."
            )

        missing_controls = [
            rid for rid in REQUIRED_CONTROLS if regions[rid].role != ROLE_CONTROL
        ]
        if missing_controls:
            raise SkullGeometryError(
                "Region(s) "
                + ", ".join(missing_controls)
                + " must have role 'control'."
            )

        silhouette = data.get("silhouette")
        mask_ref = None
        threshold = 128
        if isinstance(silhouette, dict):
            mask_ref = silhouette.get("mask")
            threshold = int(silhouette.get("alpha_threshold", 128))
            if not isinstance(threshold, int) or not 0 <= threshold <= 255:
                raise SkullGeometryError(
                    "Layout 'silhouette.alpha_threshold' must be an integer "
                    f"between 0 and 255; got {threshold!r}."
                )

        raw_eye_masks = data.get("eye_masks", {})
        if not isinstance(raw_eye_masks, dict):
            raise SkullGeometryError("Layout 'eye_masks' must be an object.")
        eye_masks: dict[str, dict] = {}
        for eye, spec in raw_eye_masks.items():
            if not isinstance(spec, dict):
                raise SkullGeometryError(
                    f"Layout 'eye_masks.{eye}' must be an object."
                )
            region_id = spec.get("region")
            if region_id not in regions:
                raise SkullGeometryError(
                    f"Layout 'eye_masks.{eye}.region' names {region_id!r}, "
                    "which is not a defined region."
                )
            eye_masks[eye] = {
                "region": region_id,
                "file": spec.get("file"),
                # The letterform inside the eye, if it has one - the
                # shape the spectrum is drawn into.
                "letterform": spec.get("letterform"),
            }

        return cls(
            schema_version=version,
            source_width=width,
            source_height=height,
            default_width=default_width,
            scales=tuple(cleaned_scales),
            regions=regions,
            artwork=str(source.get("artwork", "skull_base.png")),
            silhouette_mask=mask_ref,
            alpha_threshold=threshold,
            eye_masks=eye_masks,
        )

    @classmethod
    def load(cls, path: Path) -> "SkullGeometry":
        """Read and parse a layout file from disk."""
        try:
            raw = Path(path).read_text(encoding="utf-8")
        except OSError as exc:
            raise SkullGeometryError(f"Could not read layout file {path}: {exc}") from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise SkullGeometryError(
                f"Layout file {path} is not valid JSON: {exc}"
            ) from exc
        return cls.from_dict(data)

    # ---- Access ----------------------------------------------------------

    def region(self, region_id: str) -> Region:
        try:
            return self.regions[region_id]
        except KeyError:
            raise SkullGeometryError(f"No region named {region_id!r}.") from None

    def regions_with_role(self, role: str) -> list[Region]:
        """All regions with the given role, in layout order."""
        return [r for r in self.regions.values() if r.role == role]

    def control_ids(self) -> list[str]:
        return [rid for rid, r in self.regions.items() if r.role == ROLE_CONTROL]

    # ---- Transformation --------------------------------------------------

    def scale_for_width(self, window_width: float) -> float:
        """Source pixels -> window pixels, for a given window width."""
        if self.source_width <= 0:
            raise SkullGeometryError("Source width must be positive.")
        return window_width / float(self.source_width)

    def window_to_source(
        self, x: float, y: float, scale: float
    ) -> tuple[float, float]:
        """Map a window-space point into source-image space."""
        if scale <= 0:
            raise SkullGeometryError("Scale must be positive.")
        return x / scale, y / scale

    def source_to_window(
        self, x: float, y: float, scale: float
    ) -> tuple[float, float]:
        """Map a source-image point into window space."""
        return x * scale, y * scale

    def normalized(self, x: float, y: float) -> tuple[float, float]:
        """Source-image point as 0..1 fractions of the artwork."""
        return x / float(self.source_width), y / float(self.source_height)

    def window_size_for(self, scale_factor: float) -> tuple[int, int]:
        """The window size in logical pixels for a preset scale factor."""
        width = int(round(self.default_width * scale_factor))
        height = int(round(width * self.source_height / self.source_width))
        return width, height

    # ---- Hit testing -----------------------------------------------------

    def expanded_region(
        self, region: Region, scale: float, min_size: float = MIN_HIT_SIZE
    ) -> Region:
        """A region grown to at least ``min_size`` logical pixels.

        Only rectangular regions are grown - an ellipse or a polygon is
        already as big as it needs to be, and growing one would change
        its shape.

        A grown target is never allowed to overlap another control. The
        jaw's seek track, for instance, is long but thin, and growing it
        to a comfortable height would swallow the teeth above it.
        """
        if region.kind != KIND_RECT or scale <= 0 or min_size <= 0:
            return region
        (x0, y0), (x1, y1) = region.points
        left, right = min(x0, x1), max(x0, x1)
        top, bottom = min(y0, y1), max(y0, y1)
        # A hair of margin, so that undoing the scaling cannot land a
        # fraction under the minimum.
        need = min_size / scale * 1.000001
        grow_x = max(0.0, (need - (right - left)) / 2)
        grow_y = max(0.0, (need - (bottom - top)) / 2)
        if grow_x == 0.0 and grow_y == 0.0:
            return region

        grown_left, grown_right = left - grow_x, right + grow_x
        grown_top, grown_bottom = top - grow_y, bottom + grow_y

        grown = Region(
            id=region.id,
            kind=region.kind,
            role=region.role,
            points=((grown_left, grown_top), (grown_right, grown_bottom)),
            label=region.label,
        )

        for other in self.regions.values():
            if other.id == region.id or other.role != ROLE_CONTROL:
                continue
            if _boxes_overlap(
                grown.bounding_box(), other.bounding_box()
            ):
                return region
        return grown

    def seek_travel(self) -> tuple[float, float]:
        """The span the seek thumb's centre travels, in source pixels.

        The thumb is wider than a point, so it cannot sit at the very
        ends of the track without hanging over the artwork. Its centre
        therefore travels between the track's ends inset by half the
        thumb's width, which is what puts 0% at the start of the track
        and 100% at the end.

        Painting the thumb and turning a click into a fraction both use
        this, so they cannot disagree about where the ends are.
        """
        track = self.regions.get("seek_track")
        thumb = self.regions.get("seek_handle")
        if track is None or thumb is None:
            return (0.0, 0.0)
        x0, _, x1, _ = track.bounding_box()
        tx0, _, tx1, _ = thumb.bounding_box()
        half = max(0.0, (tx1 - tx0) / 2.0)
        return (x0 + half, x1 - half)

    def region_at(
        self, x: float, y: float, scale: float = 1.0
    ) -> Optional[Region]:
        """The interactive region containing a source-space point.

        Controls win over drag regions, so a control drawn inside the
        forehead still behaves as a button. Control regions are grown
        to :data:`MIN_HIT_SIZE` logical pixels first, so they stay
        comfortable at the smallest scale.
        """
        for role in (ROLE_CONTROL, ROLE_DRAG):
            for region in self.regions.values():
                if region.role != role:
                    continue
                candidate = (
                    self.expanded_region(region, scale)
                    if role == ROLE_CONTROL
                    else region
                )
                if candidate.contains(x, y):
                    return candidate
        return None

    def validate_against_artwork(self, width: int, height: int) -> None:
        """Check the layout matches the artwork it describes."""
        if (width, height) != (self.source_width, self.source_height):
            raise SkullGeometryError(
                f"Layout describes a {self.source_width}x{self.source_height} "
                f"artwork but the loaded image is {width}x{height}. "
                "Re-measure skull_layout.json against the current artwork."
            )


def _parse_region(
    region_id: str, spec: Any, width: int, height: int
) -> Region:
    """Build a :class:`Region` from its JSON description."""
    if not isinstance(spec, dict):
        raise SkullGeometryError(f"Region {region_id!r} must be an object.")

    kind = spec.get("kind")
    if kind not in KNOWN_KINDS:
        raise SkullGeometryError(
            f"Region {region_id!r}: unknown kind {kind!r}. "
            f"Expected one of {sorted(KNOWN_KINDS)}."
        )
    role = spec.get("role", ROLE_DECORATIVE)
    if role not in KNOWN_ROLES:
        raise SkullGeometryError(
            f"Region {region_id!r}: unknown role {role!r}. "
            f"Expected one of {sorted(KNOWN_ROLES)}."
        )

    raw_points = spec.get("points")
    if not isinstance(raw_points, list) or not raw_points:
        raise SkullGeometryError(
            f"Region {region_id!r}: 'points' must be a non-empty list."
        )

    points: list[tuple[float, float]] = []
    for point in raw_points:
        if (
            not isinstance(point, list)
            or len(point) < 2
            or not isinstance(point[0], (int, float))
            or not isinstance(point[1], (int, float))
        ):
            raise SkullGeometryError(
                f"Region {region_id!r}: every point must be [x, y] numbers; "
                f"got {point!r}."
            )
        points.append((float(point[0]), float(point[1])))

    if kind == KIND_RECT and len(points) != 2:
        raise SkullGeometryError(
            f"Region {region_id!r}: a rect needs exactly 2 points "
            f"([[x0, y0], [x1, y1]]); got {len(points)}."
        )
    if kind == KIND_ELLIPSE and len(points) != 2:
        raise SkullGeometryError(
            f"Region {region_id!r}: an ellipse needs exactly 2 points "
            f"([[cx, cy], [rx, ry]]); got {len(points)}."
        )
    if kind == KIND_ARC and len(points) != 3:
        raise SkullGeometryError(
            f"Region {region_id!r}: an arc needs exactly 3 points "
            f"([[cx, cy], [rx, ry], [start_deg, span_deg]]); got {len(points)}."
        )
    if kind in (KIND_POLYGON, KIND_POLYLINE) and len(points) < 2:
        raise SkullGeometryError(
            f"Region {region_id!r}: a {kind} needs at least 2 points."
        )

    # An arc's third point is [start_deg, span_deg], not a coordinate.
    checked = points[:2] if kind == KIND_ARC else points
    for px, py in checked:
        if not (-1 <= px <= width + 1) or not (-1 <= py <= height + 1):
            raise SkullGeometryError(
                f"Region {region_id!r}: point ({px}, {py}) is outside the "
                f"{width}x{height} artwork."
            )

    label = str(spec.get("label", region_id))
    return Region(
        id=region_id,
        kind=kind,
        role=role,
        points=tuple(points),
        label=label,
    )
