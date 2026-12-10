"""Asset loading for the Skull Relic presentation mode.

The artwork and its layout live inside the package so they ship with
the wheel and with the frozen executable:

    oldskul/skull/assets/skull_relic/
        skull_base.png          runtime artwork
        skull_reference.png     design reference (not packaged)
        skull_layout.json       authoritative geometry
        masks/                  derived illumination masks
        derived/                derived artwork (silhouette, etc.)
"""

from __future__ import annotations

import logging
import os
from importlib.resources import files
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QBitmap, QColor, QImage, QPainter, QPixmap, QRegion

from .geometry import Region, SkullGeometry, SkullGeometryError

logger = logging.getLogger(__name__)

#: Folder inside the package holding the skull assets.
ASSET_SUBDIR = ("assets", "skull_relic")

#: Folder inside the package holding the baked rune masks.
RUNE_SUBDIR = ("assets", "skull_relic", "runes")

BASE_ARTWORK = "skull_base.png"
REFERENCE_ARTWORK = "skull_reference.png"
LAYOUT_FILE = "skull_layout.json"

#: The rune that rides the jaw's seek bar.
SEEK_HANDLE_SVG = "seek_handle.svg"

#: The bronze heart that hides in the nasal cavity.
HEART_ARTWORK = "heart_bronze.png"

#: The heart's emission mask: where the light comes out of the recess
#: in the middle of the heart frame.
HEART_EMISSION = "masks/heart_emission.png"

#: The heart's bevel: the highlight along its upper edges.
HEART_BEVEL = "masks/heart_bevel.png"

#: Loaded eye letterform masks, by eye name.
_letterform_cache: dict[str, Optional[QImage]] = {}

#: Loaded rune masks, by rune name.
_rune_cache: dict[str, Optional[QImage]] = {}

#: The socket's recess regions, by eye name.
_recess_region_cache: dict[str, QRegion] = {}
_letterform_region_cache: dict[str, QRegion] = {}
_brow_edge_cache: dict[str, dict[int, int]] = {}

#: Blurred eye shapes, by (eye, blur): (image, source bounding box).
#:
#: The shape carries no colour of its own - the colour is applied when
#: it is drawn - so one shape per eye is enough, whatever the music is
#: doing.
_shape_cache: dict[tuple, Optional[tuple[QImage, QRect]]] = {}

#: Loaded eye recess masks, by eye name.
_recess_cache: dict[str, Optional[QImage]] = {}

#: The artwork's silhouette region, which never changes.
_silhouette_cache: Optional[QRegion] = None

#: Loaded images that never change, by name.
_image_cache: dict[str, Optional[QImage]] = {}

#: Softened silhouettes, by name. The shape carries no colour of its
#: own - the colour is applied when it is drawn - so one shape per
#: thing is enough.
_outline_cache: dict[str, Optional[QImage]] = {}


def asset_dir() -> Path:
    """The folder holding the skull assets."""
    resource = files("oldskul.skull")
    for part in ASSET_SUBDIR:
        resource = resource.joinpath(part)
    return Path(os.fspath(resource))


def asset_path(name: str) -> Path:
    """Path to a named asset file inside the skull asset folder."""
    return asset_dir() / name


def resolve_asset(relative: str) -> Path:
    """Resolve a path from the layout file against the asset folder.

    Layout files refer to derived artwork with forward slashes, e.g.
    ``"masks/eye_left.png"``, so the same name works on every platform.
    """
    parts = [part for part in relative.replace("\\", "/").split("/") if part]
    if not parts:
        raise SkullGeometryError("Empty asset reference in the layout file.")
    path = asset_dir()
    for part in parts:
        path = path / part
    return path


def load_base_image() -> QImage:
    """Load the runtime artwork.

    Raises :class:`SkullGeometryError` if the file is missing or is not
    a readable image, so the caller can fall back to the conventional
    interface rather than showing an empty window.
    """
    path = asset_path(BASE_ARTWORK)
    if not path.is_file():
        raise SkullGeometryError(
            f"Skull artwork is missing: {path}. Reinstall OldSkul Player "
            "or restore src/oldskul/skull/assets/skull_relic/"
            f"{BASE_ARTWORK}."
        )
    image = QImage(str(path))
    if image.isNull():
        raise SkullGeometryError(f"Skull artwork could not be decoded: {path}.")
    return image.convertToFormat(QImage.Format_ARGB32)


def _cached_image(key: str, name: str) -> Optional[QImage]:
    """Load an asset once and keep it.

    Returns ``None`` rather than raising if the file is missing or
    cannot be decoded - a missing ornament must not stop the player.
    """
    if key in _image_cache:
        return _image_cache[key]
    path = asset_path(name)
    image = None
    if path.is_file():
        loaded = QImage(str(path))
        if loaded.isNull():
            logger.warning("Skull asset could not be decoded: %s", path)
        else:
            image = loaded.convertToFormat(QImage.Format.Format_ARGB32)
    else:
        logger.warning("Skull asset is missing: %s", path)
    _image_cache[key] = image
    return image


def load_heart_artwork() -> Optional[QImage]:
    """The bronze heart, as it is drawn.

    The heart is a heart *frame*: a raised metal rim around a recessed
    panel.  It is drawn at the size the window wants, so the artwork is
    the full-resolution original and the renderer scales it.
    """
    return _cached_image("artwork", HEART_ARTWORK)


def load_heart_emission() -> Optional[QImage]:
    """The heart's emission mask.

    This is where the light comes out of the heart's recess.  It is
    kept clear of the frame itself, so that the metal can only be lit
    by reflection rather than emitting.
    """
    return _cached_image("emission", HEART_EMISSION)


def load_heart_bevel() -> Optional[QImage]:
    """The highlight along the heart's upper edges.

    This is what tells the heart apart from the skull behind it. It
    is kept to the edges that face upwards, so that the heart does not
    end up with an outline all the way round, which would make it look
    like a sticker.
    """
    return _cached_image("bevel", HEART_BEVEL)


def load_heart_silhouette() -> Optional[QImage]:
    """The heart's outline, on its own.

    This is the shape of the shadow the heart casts on the cavity. It
    is taken from the artwork's own alpha - the heart is a solid
    shape - so that the shadow has the shape of the thing casting it
    rather than being a disc drawn in the nose.

    It is kept white with the strength in its alpha, so that it can
    be tinted with whatever colour the shadow is.  The edge is not
    softened here: the heart is drawn at about a twentieth of this
    size, so a blur applied at this size would vanish when the
    silhouette is scaled down.  The renderer softens it at the size
    it is actually drawn.
    """
    artwork = load_heart_artwork()
    if artwork is None:
        return None
    cached = _outline_cache.get("heart")
    if cached is not None:
        if cached is False:
            return None
        return cached

    width, height = artwork.width(), artwork.height()
    # The artwork's own outline, on white: the alpha becomes the
    # shape, and the colour is thrown away.  The artwork is drawn
    # through the white, so that what is left is the artwork's alpha
    # and nothing else.
    shape = QImage(width, height, QImage.Format.Format_ARGB32)
    shape.fill(QColor(255, 255, 255))
    painter = QPainter(shape)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
    painter.drawImage(0, 0, artwork)
    painter.end()

    _outline_cache["heart"] = shape
    return shape


def load_svg_pixmap(
    name: str, size: int, height: Optional[int] = None
) -> Optional[QPixmap]:
    """Render a bundled SVG to a transparent pixmap.

    ``height`` defaults to ``size``, which gives a square pixmap. Pass
    both when the drawing is not square: the SVG is fitted into the
    box, so the box has to have the drawing's own proportions or it
    comes out distorted.

    Returns ``None`` rather than raising if the file is missing or
    cannot be parsed - a missing decoration must not stop the player.
    """
    path = asset_path(name)
    if not path.is_file():
        logger.warning("Skull asset is missing: %s", path)
        return None
    try:
        from PySide6.QtSvg import QSvgRenderer

        renderer = QSvgRenderer(str(path))
        if not renderer.isValid():
            logger.warning("Skull asset is not a readable SVG: %s", path)
            return None
        pixmap = QPixmap(max(1, int(size)), max(1, int(height or size)))
        pixmap.fill(Qt.transparent)
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        return pixmap
    except Exception as exc:  # pragma: no cover - defensive
        logger.warning("Could not render %s: %s", path, exc)
        return None


def load_rune_image(name: str) -> Optional[QImage]:
    """The mask of a rune - white ink on a transparent ground.

    The masks are baked from the letters the relic is cut with, so the
    player never depends on the font they were drawn from being
    installed.  Returns ``None`` if the mask is missing.
    """
    global _rune_cache
    if name in _rune_cache:
        return _rune_cache[name]

    resource = files("oldskul.skull")
    for part in RUNE_SUBDIR:
        resource = resource.joinpath(part)
    path = Path(os.fspath(resource)) / f"{name}.png"

    image: Optional[QImage] = None
    if path.is_file():
        loaded = QImage(str(path))
        if not loaded.isNull():
            image = loaded.convertToFormat(QImage.Format_ARGB32)
    else:
        logger.warning("Rune mask is missing: %s", path)
    _rune_cache[name] = image
    return image


def load_eye_letterform(eye: str) -> Optional[QImage]:
    """The letterform mask of an eye, if the layout names one.

    The right eye's S is a bronze letterform on a dark ground; this is
    that shape as a mask, so the spectrum can be drawn into the letter
    rather than over the whole socket.
    """
    global _letterform_cache
    if eye in _letterform_cache:
        return _letterform_cache[eye]

    image: Optional[QImage] = None
    spec = load_layout().eye_masks.get(eye) or {}
    name = spec.get("letterform")
    if name:
        path = resolve_asset(name)
        if path.is_file():
            loaded = QImage(str(path))
            if not loaded.isNull():
                image = loaded.convertToFormat(QImage.Format_ARGB32)
        else:
            logger.warning("Eye letterform is missing: %s", path)
    _letterform_cache[eye] = image
    return image


def load_eye_recess(eye: str) -> Optional[QImage]:
    """The dark recess inside an eye, as a mask.

    This is the artwork's own unlit pixels - the socket the letterform
    sits in. The illumination is clipped to it, so the light stays
    inside the socket and never washes over the bronze.
    """
    global _recess_cache
    if eye in _recess_cache:
        return _recess_cache[eye]

    image: Optional[QImage] = None
    spec = load_layout().eye_masks.get(eye) or {}
    name = spec.get("file")
    if name:
        path = resolve_asset(name)
        if path.is_file():
            loaded = QImage(str(path))
            if not loaded.isNull():
                image = loaded.convertToFormat(QImage.Format_ARGB32)
        else:
            logger.warning("Eye recess mask is missing: %s", path)
    _recess_cache[eye] = image
    return image


def eye_recess_region(eye: str) -> QRegion:
    """The socket's dark recess, as a region in source-image pixels."""
    global _recess_region_cache
    if eye in _recess_region_cache:
        return _recess_region_cache[eye]

    mask = load_eye_recess(eye)
    region = silhouette_region(mask) if mask is not None else QRegion()
    _recess_region_cache[eye] = region
    return region


def eye_letterform_region(eye: str) -> QRegion:
    """The eye's letterform, as a region in source-image pixels.

    The letterform itself - the ring of the O, the strokes of the S -
    is where the light leaves the skull, so it is what gets painted in
    the colours of the spectrum. The mask is hard-edged, so a region
    describes it exactly.
    """
    global _letterform_region_cache
    if eye in _letterform_region_cache:
        return _letterform_region_cache[eye]

    mask = load_eye_letterform(eye)
    region = silhouette_region(mask) if mask is not None else QRegion()
    _letterform_region_cache[eye] = region
    return region


def eye_brow_edges(eye: str) -> dict[int, int]:
    """Where the brow's lit ridge turns over into its own shadow.

    For every column across the socket, the scan runs down through the
    brow and finds the crease - the bottom of the band of lit bronze
    that the ridge belongs to. That is the line the shadow actually
    falls from, and following it is what keeps the shadow from reading
    as a straight line cut across the skull.

    The bronze is speckled, so the luminance is smoothed down each
    column first: a single bright speckle must not be mistaken for the
    ridge. The trace is then held to a gentle slope, so that it comes
    out as one curve rather than a set of unrelated steps.
    """
    global _brow_edge_cache
    if eye in _brow_edge_cache:
        return _brow_edge_cache[eye]

    edges: dict[int, int] = {}
    artwork = load_base_image()
    layout = load_layout()
    brow = layout.regions.get(f"brow_{eye}")
    socket = layout.regions.get(f"eye_{eye}_mask")
    if brow is not None and socket is not None:
        edges = _trace_brow_edges(artwork, brow, socket)
    _brow_edge_cache[eye] = edges
    return edges


def _trace_brow_edges(
    image: QImage, brow: Region, socket: Region
) -> dict[int, int]:
    """The brow's crease, per column, in source-image pixels."""
    bx0, by0, bx1, by1 = brow.bounding_box()
    sx0, _, sx1, _ = socket.bounding_box()
    top = max(0, int(by0))
    bottom = min(image.height() - 1, int(by1))

    found: dict[int, int] = {}
    for x in range(max(0, int(sx0)), min(image.width() - 1, int(sx1))):
        column: list[float] = []
        for y in range(top, bottom + 1):
            total = 0.0
            count = 0
            for dy in (-1, 0, 1):
                colour = image.pixelColor(x, y + dy)
                if colour.alpha() < 40:
                    continue
                total += (colour.red() + colour.green() + colour.blue()) / 3.0
                count += 1
            column.append(total / count if count else -1.0)
        if not column:
            continue

        crest = max(range(len(column)), key=lambda i: column[i])
        peak = column[crest]
        if peak < 70.0:
            # No lit ridge in this column at all.
            continue
        # The edge is the bottom of the lit band the crest belongs to.
        threshold = max(95.0, peak * 0.55)
        edge = top + crest
        for i in range(crest + 1, len(column)):
            if column[i] < threshold:
                break
            edge = top + i
        found[x] = edge

    return _even_edges(found)


def _even_edges(edges: dict[int, int]) -> dict[int, int]:
    """The trace as one continuous curve.

    The gaps - the columns with no lit ridge - are bridged, and then
    the trace is put through a median and a slope limit, so that the
    shadow's leading edge follows the brow instead of stepping down it.
    """
    if not edges:
        return {}
    known = sorted(edges)
    filled: dict[int, float] = {}
    for x in range(known[0], known[-1] + 1):
        if x in edges:
            filled[x] = float(edges[x])
            continue
        before = [k for k in known if k < x]
        after = [k for k in known if k > x]
        if before and after:
            low, high = before[-1], after[0]
            amount = (x - low) / (high - low)
            filled[x] = edges[low] + (edges[high] - edges[low]) * amount
        elif before:
            filled[x] = float(edges[before[-1]])
        else:
            filled[x] = float(edges[after[0]])

    values = [filled[x] for x in range(known[0], known[-1] + 1)]
    medians = []
    for i in range(len(values)):
        window = values[max(0, i - 2):i + 3]
        medians.append(sorted(window)[len(window) // 2])
    smoothed = []
    for i in range(len(medians)):
        window = medians[max(0, i - 1):i + 2]
        smoothed.append(sum(window) / len(window))

    for _ in range(60):
        moved = False
        for i in range(1, len(smoothed) - 1):
            average = (smoothed[i - 1] + smoothed[i + 1]) / 2.0
            if smoothed[i] > average + 1.0:
                smoothed[i] = average + 1.0
                moved = True
            elif smoothed[i] < average - 1.0:
                smoothed[i] = average - 1.0
                moved = True
        if not moved:
            break

    return {
        x: int(round(smoothed[i]))
        for i, x in enumerate(range(known[0], known[-1] + 1))
    }


def blur_eye_letterform(eye: str, blur: int = 16) -> Optional[QImage]:
    """The eye's letterform, blurred into a shape.

    The shape is the *light* the letter throws; the colour is applied
    when it is drawn, so the shape itself carries no colour of its own
    and can be reused for every frame and every colour.

    The blur is over the whole canvas, because that is what the light
    has always been: a broad, soft glow that fills the socket.
    Cropping the letterform first would give a different - much
    tighter - glow, and the light is not the thing being changed here.
    """
    letterform = load_eye_letterform(eye)
    if letterform is None:
        return None
    small = letterform.scaled(
        max(1, letterform.width() // max(1, blur)),
        max(1, letterform.height() // max(1, blur)),
        Qt.IgnoreAspectRatio,
        Qt.SmoothTransformation,
    )
    return small.scaled(
        letterform.width(),
        letterform.height(),
        Qt.IgnoreAspectRatio,
        Qt.SmoothTransformation,
    ).convertToFormat(QImage.Format_ARGB32_Premultiplied)


def load_layout() -> SkullGeometry:
    """Load and validate ``skull_layout.json``."""
    path = asset_path(LAYOUT_FILE)
    if not path.is_file():
        raise SkullGeometryError(
            f"Skull layout file is missing: {path}. Reinstall OldSkul Player."
        )
    geometry = SkullGeometry.load(path)
    logger.info(
        "Loaded skull layout: %dx%d artwork, default width %d, %d regions",
        geometry.source_width,
        geometry.source_height,
        geometry.default_width,
        len(geometry.regions),
    )
    return geometry


def silhouette_region(image: QImage, threshold: int = 128) -> QRegion:
    """The opaque part of an image, as a region.

    Used to give the window a skull-shaped hit area so that clicks on
    the empty parts of the canvas fall through to whatever is behind it,
    and to mask the illumination into the eye's letterform.

    An alpha channel carries no colour of its own, so Qt cannot
    convert one to monochrome - doing so produces a fully set bitmap.
    The alpha is therefore thresholded by hand and the result is what
    gets converted.

    The thresholding runs over every pixel of a megapixel image, so it
    is done with a byte translation table rather than a Python loop -
    the same answer, at a hundredth of the cost.
    """
    alpha = image.convertToFormat(QImage.Format_Alpha8)
    width, height = alpha.width(), alpha.height()
    if width <= 0 or height <= 0:
        return QRegion()
    raw = bytes(alpha.constBits())
    stride = alpha.bytesPerLine()
    if stride != width:
        # Drop any padding at the end of each scanline.
        raw = b"".join(
            raw[row * stride: row * stride + width] for row in range(height)
        )
    # QBitmap's set bits are the ink, and QBitmap::fromImage inverts a
    # monochrome image, so the pixels we want are written as black.
    table = bytes(
        0 if value > threshold else 255 for value in range(256)
    )
    grey = raw.translate(table)
    mono = QImage(grey, width, height, width, QImage.Format_Grayscale8)
    mono = mono.convertToFormat(QImage.Format_Mono, Qt.MonoOnly)
    return QRegion(QBitmap.fromImage(mono))


def artwork_silhouette_region(threshold: int = 128) -> QRegion:
    """The artwork's silhouette, cached.

    Thresholding a megapixel alpha channel is not cheap, and the
    artwork's shape never changes.
    """
    global _silhouette_cache
    if _silhouette_cache is None:
        _silhouette_cache = silhouette_region(load_base_image(), threshold)
    return _silhouette_cache


def artwork_content_bounds(
    threshold: int = 128, sample: int = 256
) -> tuple[float, float, float, float]:
    """Where the artwork's ink is, as fractions of its size.

    The bounds are ``(left, top, right, bottom)``, each a fraction of
    the artwork's own width or height.

    A small copy of the artwork is enough to find them: the answer
    only has to be good to a percent or so, and a megapixel of
    Python-level pixel reading is neither cheap nor worth it. The
    bounds are padded by a pixel of the small copy, so that they are
    never inside the ink.
    """
    image = load_base_image()
    width, height = image.width(), image.height()
    if width <= 0 or height <= 0:
        return (0.0, 0.0, 1.0, 1.0)
    small = image.scaled(
        sample, sample, Qt.IgnoreAspectRatio, Qt.FastTransformation
    ).convertToFormat(QImage.Format_Alpha8)
    raw = bytes(small.constBits())
    stride = small.bytesPerLine()
    left, top = sample, sample
    right = bottom = -1
    for y in range(sample):
        row = raw[y * stride: y * stride + sample]
        for x, value in enumerate(row):
            if value > threshold:
                if x < left:
                    left = x
                if x > right:
                    right = x
                if y < top:
                    top = y
                if y > bottom:
                    bottom = y
    if right < 0:
        return (0.0, 0.0, 1.0, 1.0)
    left = max(0, left - 1)
    top = max(0, top - 1)
    right = min(sample, right + 2)
    bottom = min(sample, bottom + 2)
    return (
        left / sample,
        top / sample,
        right / sample,
        bottom / sample,
    )


def derive_silhouette(image: QImage, threshold: int = 128) -> QImage:
    """A white-on-transparent silhouette of the artwork.

    Kept as a derived asset so the shape can be inspected - and reused
    by other artwork - without re-deriving it.
    """
    alpha = image.convertToFormat(QImage.Format_Alpha8)
    mono = alpha.convertToFormat(QImage.Format_Mono, Qt.MonoOnly)
    out = QImage(mono.size(), QImage.Format_ARGB32)
    out.fill(Qt.transparent)
    from PySide6.QtGui import QPainter, QColor

    painter = QPainter(out)
    painter.drawImage(0, 0, mono)
    painter.end()
    return out


def save_derived_silhouette(target: Optional[Path] = None) -> Optional[Path]:
    """Write the derived silhouette PNG. Returns the path written."""
    target = target or (asset_dir() / "derived" / "skull_silhouette.png")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        image = load_base_image()
        derive_silhouette(image).save(str(target), "PNG")
        logger.info("Wrote derived silhouette to %s", target)
        return target
    except Exception as exc:  # pragma: no cover - developer utility
        logger.warning("Could not write derived silhouette: %s", exc)
        return None
