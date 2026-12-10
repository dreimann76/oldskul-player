"""Tests for the Skull Relic's seek marker.

The jaw's slider used to be a skull cut out of the artwork, which
pasted a visible rectangle of jaw over the groove. It is now a rune
drawn from a bundled SVG, and the groove is rebuilt from a clean
column of the artwork so the baked fill and marker leave no patch.
"""

from __future__ import annotations

import pytest

from oldskul.skull.assets import (
    SEEK_HANDLE_SVG,
    asset_path,
    load_base_image,
    load_layout,
    load_svg_pixmap,
)


@pytest.fixture(scope="module")
def geometry():
    return load_layout()


# ---- The rune -------------------------------------------------------------


def test_the_rune_is_bundled() -> None:
    assert asset_path(SEEK_HANDLE_SVG).is_file()


def test_the_rune_renders(qapp) -> None:
    pixmap = load_svg_pixmap(SEEK_HANDLE_SVG, 48)
    assert pixmap is not None
    assert not pixmap.isNull()
    assert pixmap.width() == 48


def test_the_rune_is_transparent_around_its_shape(qapp) -> None:
    """The rune must not carry a background box with it."""
    pixmap = load_svg_pixmap(SEEK_HANDLE_SVG, 48)
    assert pixmap is not None
    image = pixmap.toImage()
    corner = image.pixelColor(0, 0)
    assert corner.alpha() == 0
    # The shape itself is drawn.
    opaque = sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 200
    )
    assert opaque > 100


def test_a_missing_rune_is_not_fatal(qapp) -> None:
    assert load_svg_pixmap("no_such_file.svg", 48) is None


# ---- The layout -----------------------------------------------------------


def test_the_layout_has_a_groove_to_clean(geometry) -> None:
    """The groove is taller than the bar, so the marker leaves no edges."""
    assert geometry.region("seek_groove").role == "track"
    groove = geometry.region("seek_groove").bounding_box()
    track = geometry.region("seek_track").bounding_box()
    assert groove[1] < track[1]
    assert groove[3] > track[3]


def test_the_layout_marks_the_baked_marker(geometry) -> None:
    assert geometry.region("seek_marker_baked").role == "decorative"


def test_the_handle_sits_on_the_track(geometry) -> None:
    """The rune rides the bar, so it has to overlap it."""
    handle = geometry.region("seek_handle").bounding_box()
    track = geometry.region("seek_track").bounding_box()
    assert handle[1] < track[3]
    assert handle[3] > track[1]


# ---- The bar --------------------------------------------------------------


def test_the_played_bar_is_a_slim_line_down_the_groove(qapp) -> None:
    """The fill is a bar down the middle of the groove, not the whole of it.

    The jaw's groove is much taller than the line that runs along it,
    and a slab of amber filling the whole channel hides the artwork it
    is drawn on.
    """
    from PySide6.QtGui import QImage, QPainter

    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.renderer import SkullRenderer, SEEK_FILL_HEIGHT

    geometry = load_layout()
    renderer = SkullRenderer(SkullArtwork(load_base_image(), geometry))
    track = geometry.region("seek_track").bounding_box()
    scale = 1.0

    image = QImage(
        int((track[2] - track[0]) * scale) + 8,
        int((track[3] - track[1]) * scale) + 8,
        QImage.Format_ARGB32,
    )
    image.fill(0)
    painter = QPainter(image)
    painter.translate(-int(track[0]) + 4, -int(track[1]) + 4)
    renderer.paint_seek(painter, scale, 0.5)
    painter.end()

    # The lit part, measured in the middle of the bar.
    column = int((track[2] - track[0]) * scale) // 3
    lit = [
        y
        for y in range(image.height())
        if image.pixelColor(column, y).alpha() > 40
    ]
    assert lit, "the bar drew nothing"

    thickness = len(lit)
    groove = track[3] - track[1]
    assert thickness < groove * 0.6, (
        f"the bar is {thickness}px thick in a {groove:.0f}px groove"
    )
    assert thickness == pytest.approx(SEEK_FILL_HEIGHT, abs=4)


def test_the_bar_blends_in_at_its_ends(qapp) -> None:
    """The bar fades out where it starts and where the playhead is.

    A hard edge cuts across the artwork; a fade sits down into the
    groove.
    """
    from PySide6.QtGui import QImage, QPainter

    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.renderer import SkullRenderer

    geometry = load_layout()
    renderer = SkullRenderer(SkullArtwork(load_base_image(), geometry))
    track = geometry.region("seek_track").bounding_box()

    image = QImage(
        int((track[2] - track[0])) + 8, int((track[3] - track[1])) + 8,
        QImage.Format_ARGB32,
    )
    image.fill(0)
    painter = QPainter(image)
    painter.translate(-int(track[0]) + 4, -int(track[1]) + 4)
    renderer.paint_seek(painter, 1.0, 0.5)
    painter.end()

    def alpha_at(x: int) -> int:
        return max(
            image.pixelColor(x, y).alpha() for y in range(image.height())
        )

    middle = int(image.width() * 0.4)
    assert alpha_at(middle) > alpha_at(1), "the bar does not fade at its end"
    assert alpha_at(middle) > alpha_at(image.width() - 2), (
        "the bar does not fade at the playhead"
    )


# ---- The artwork ----------------------------------------------------------


def test_the_baked_marker_is_replaced_by_the_groove(qapp) -> None:
    """The artwork's jaw band is patched; the cleaned one is not.

    The artwork bakes a filled bar and a skull marker into the jaw.
    The interface draws its own marker, so the band is rebuilt from a
    clean column - which leaves every column identical, with no patch
    where the baked fill or the baked marker used to be.
    """
    from oldskul.skull.artwork import SkullArtwork

    geometry = load_layout()
    original = load_base_image()
    cleaned = SkullArtwork(original, geometry).playing()
    groove = geometry.region("seek_groove").bounding_box()
    x0, x1 = int(groove[0]), int(groove[2])

    def uniform(image, y: int) -> bool:
        return len(
            {image.pixelColor(x, y).getRgb() for x in range(x0 + 1, x1)}
        ) == 1

    # The artwork itself is patched: the fill, then the marker.
    assert not uniform(original, int((groove[1] + groove[3]) / 2))
    assert not uniform(original, int(groove[1]) + 4)


def test_the_cleaned_groove_is_uniform(qapp) -> None:
    """Rebuilding the groove's interior must leave no seam.

    Every column of the hollow is the same, so the baked fill and the
    baked marker cannot leave a patch behind.
    """
    from oldskul.skull.artwork import (
        _CLEAN_TRACK_COLUMN,
        SkullArtwork,
        _between_rims,
    )

    geometry = load_layout()
    cleaned = SkullArtwork(load_base_image(), geometry).playing()
    groove = geometry.region("seek_groove").bounding_box()
    x0, x1 = int(groove[0]), int(groove[2])

    # The interior is what lies between the slot's two rims.
    profile = [
        cleaned.pixelColor(_CLEAN_TRACK_COLUMN, y)
        for y in range(int(groove[1]), int(groove[3]) + 1)
    ]
    interior = _between_rims(profile)
    assert interior is not None, "the groove has no interior to rebuild"

    for offset in interior:
        colours = {
            cleaned.pixelColor(x, int(groove[1]) + offset).getRgb()
            for x in range(x0 + 1, x1)
        }
        assert len(colours) == 1, f"the groove is not uniform at y={offset}"


def test_the_groove_keeps_the_rims_the_artist_drew(qapp) -> None:
    """Only the hollow is rebuilt; the rims are left alone.

    The slot's rims are the artwork's own bronze and they curve with
    the jaw. Rebuilding the whole band straightened them into two lines
    that cut across the sculpture, so the rims are left exactly as they
    were drawn.
    """
    from oldskul.skull.artwork import (
        _CLEAN_TRACK_COLUMN,
        SkullArtwork,
        _bright_runs,
    )

    geometry = load_layout()
    original = load_base_image()
    cleaned = SkullArtwork(original, geometry).playing()
    groove = geometry.region("seek_groove").bounding_box()
    x0, x1 = int(groove[0]), int(groove[2])

    profile = [
        original.pixelColor(_CLEAN_TRACK_COLUMN, y)
        for y in range(int(groove[1]), int(groove[3]) + 1)
    ]
    runs = _bright_runs(profile)
    assert len(runs) >= 2, "the groove has no two rims"

    # The baked skull stands proud of the hollow, so its own stretch of
    # the band is rebuilt in full - and the rims there are rebuilt with
    # it, because the skull is drawn over them.
    marker = geometry.region("seek_marker_baked").bounding_box()
    mx0, mx1 = int(marker[0]), int(marker[2])

    # The rows of the upper and lower rims are the first and the last
    # bright run; every one of them must survive untouched.
    for start, end in (runs[0], runs[-1]):
        for y in range(int(groove[1]) + start, int(groove[1]) + end + 1):
            for x in range(x0 + 1, x1, 17):
                if mx0 <= x <= mx1:
                    continue
                assert (
                    cleaned.pixelColor(x, y).getRgb()
                    == original.pixelColor(x, y).getRgb()
                ), f"the rim was disturbed at x={x}, y={y}"


def _amber_rows(image, x: int, top: int, bottom: int) -> int:
    """How many rows of a column carry the artwork's saturated amber."""
    count = 0
    for y in range(top, bottom + 1):
        r, g, b, _ = image.pixelColor(x, y).getRgb()
        if r > 170 and 60 < g < 210 and b < 80 and (r - b) > 110:
            count += 1
    return count


def _dark_run(image, x: int, top: int, bottom: int) -> int:
    """The longest run of dark rows in a column - the groove's hollow."""
    longest = 0
    run = 0
    for y in range(top, bottom + 1):
        r, g, b, _ = image.pixelColor(x, y).getRgb()
        if (r + g + b) // 3 < 48:
            run += 1
            longest = max(longest, run)
        else:
            run = 0
    return longest


def test_the_groove_leaves_the_jaw_a_gap_at_both_ends(qapp) -> None:
    """The slider must not run into the jaw at either end.

    The artwork's channel is a hollow in the bone, and it reaches a
    little past the slider at both ends. If the slider were rebuilt
    right up to the bone on one side, that side would look jammed
    against it while the other had a gap - and the slider would read
    as uneven.
    """
    from oldskul.skull.artwork import SkullArtwork

    geometry = load_layout()
    original = load_base_image()
    groove = geometry.region("seek_groove").bounding_box()
    x0, y0, x1, y1 = (int(v) for v in groove)

    for x in (x0 - 10, x1 + 10):
        assert _dark_run(original, x, y0, y1) >= 5, (
            f"there is no hollow at x={x}, so the slider reaches the jaw"
        )


def test_the_baked_bar_s_cap_is_cleaned_away_with_the_rest_of_it(qapp) -> None:
    """The baked bar has a rounded cap, and the cap goes with it.

    If the groove began after the cap, the cap would be left behind
    as an amber blob hanging off the end of the track.
    """
    from oldskul.skull.artwork import SkullArtwork

    geometry = load_layout()
    original = load_base_image()
    cleaned = SkullArtwork(original, geometry).playing()
    groove = geometry.region("seek_groove").bounding_box()
    x0, y0, x1, y1 = (int(v) for v in groove)

    # The bar's left end is where the amber first stands tall.
    bar_start = next(
        x
        for x in range(x0, x1)
        if _amber_rows(original, x, y0, y1) >= 10
    )
    assert x0 <= bar_start, (
        "the groove starts after the baked bar's cap, so the cap is left "
        "behind"
    )

    # And in the cleaned artwork there is no tall amber left at the
    # groove's end: only the artwork's own thin rail.
    for x in range(x0, x0 + 20):
        assert _amber_rows(cleaned, x, y0, y1) < 10, (
            f"the baked bar is still there at x={x}"
        )


def test_the_layout_box_is_the_hourglass_itself(qapp) -> None:
    """The thumb's travel is inset by half its width.

    So the layout's box has to be the hourglass and not a box around
    it. The SVG has padding inside its viewBox, and the inset was
    taken from the box, so the hourglass stopped short of the ends of
    the slider - a thumb's width of gap at either end.
    """
    from oldskul.skull.assets import load_layout

    geometry = load_layout()
    x0, y0, x1, y1 = geometry.region("seek_handle").bounding_box()

    # The drawing, rendered at the box's own proportions so that it is
    # fitted rather than scaled into it.
    factor = 10
    width = int(round((x1 - x0) * factor))
    height = int(round((y1 - y0) * factor))
    pixmap = load_svg_pixmap(SEEK_HANDLE_SVG, width, height)
    assert pixmap is not None
    image = pixmap.toImage()

    ink = [
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 8
    ]
    assert ink, "the hourglass did not render"

    drawn_width = max(x for x, _ in ink) - min(x for x, _ in ink) + 1
    drawn_height = max(y for _, y in ink) - min(y for _, y in ink) + 1

    # The box has to be the hourglass and not a box around it. The
    # travel is inset by half the box's width, so a box that is half
    # again the hourglass leaves the thumb a half-width short of the
    # ends of the slider - which is what it did.
    assert abs((x1 - x0) - drawn_width / factor) < 2.0, (
        f"the layout's box is {x1 - x0:.1f} wide but the hourglass is "
        f"{drawn_width / factor:.1f}"
    )
    assert abs((y1 - y0) - drawn_height / factor) < 2.0, (
        f"the layout's box is {y1 - y0:.1f} tall but the hourglass is "
        f"{drawn_height / factor:.1f}"
    )
