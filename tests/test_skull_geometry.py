"""Tests for the Skull Relic layout geometry.

``skull_layout.json`` is the single source of truth for the skull's
spatial configuration, so it needs the same kind of validation the
theme manifests get: a typo must fail loudly rather than render the
interface subtly wrong.
"""

from __future__ import annotations

import copy
import json

import pytest

from oldskul.skull.assets import load_base_image, load_layout
from oldskul.skull.geometry import (
    KIND_ELLIPSE,
    KIND_RECT,
    MIN_HIT_SIZE,
    ROLE_CONTROL,
    ROLE_DRAG,
    Region,
    SkullGeometry,
    SkullGeometryError,
)


@pytest.fixture(scope="module")
def geometry():
    return load_layout()


@pytest.fixture
def raw_layout():
    """A fresh copy of the layout, so a test can mutate it freely."""
    from oldskul.skull.assets import asset_path

    return json.loads(asset_path("skull_layout.json").read_text(encoding="utf-8"))


# ---- Loading --------------------------------------------------------------


def test_layout_loads(geometry) -> None:
    assert geometry.schema_version == 1
    assert geometry.source_width == 1312
    assert geometry.source_height == 1199


def test_layout_has_preset_scales(geometry) -> None:
    assert geometry.scales == (0.75, 1.0, 1.25, 1.5)


def test_layout_declares_every_required_control(geometry) -> None:
    for control in (
        "control_prev",
        "control_play_pause",
        "control_stop",
        "control_next",
        "control_shuffle",
        "control_repeat",
        "control_volume",
        "control_seek",
    ):
        assert geometry.region(control).role == ROLE_CONTROL


def test_layout_has_a_drag_region(geometry) -> None:
    assert geometry.region("drag_forehead").role == ROLE_DRAG


def test_layout_has_both_eye_masks(geometry) -> None:
    assert geometry.region("eye_left_mask").kind == KIND_ELLIPSE
    assert geometry.region("eye_right_mask").kind == KIND_ELLIPSE


def test_layout_has_the_marquee_path(geometry) -> None:
    assert geometry.region("marquee_left").kind == "arc"


def test_layout_names_the_derived_eye_masks(geometry) -> None:
    """Each eye names both the region and the derived mask file."""
    for eye, region_id in (("left", "eye_left_mask"), ("right", "eye_right_mask")):
        spec = geometry.eye_masks[eye]
        assert spec["region"] == region_id
        assert spec["file"]


def test_the_derived_eye_masks_exist(geometry) -> None:
    from oldskul.skull.assets import resolve_asset

    for spec in geometry.eye_masks.values():
        assert resolve_asset(spec["file"]).is_file()


def test_an_eye_mask_naming_a_missing_region_is_rejected(raw_layout) -> None:
    raw_layout["eye_masks"]["left"]["region"] = "no_such_region"
    with pytest.raises(SkullGeometryError, match="not a defined region"):
        SkullGeometry.from_dict(raw_layout)


def test_layout_has_right_eye_text_zones(geometry) -> None:
    for zone in (
        "zone_right_time",
        "zone_right_format",
        "zone_right_stereo",
    ):
        assert geometry.region(zone).role == "text"


def test_the_retired_channel_meter_is_gone(geometry) -> None:
    """The S's L/R meter was retired with the spectrum.

    The zone it lived in has no business in the layout: nothing draws
    there any more, and the two eyes carry the channel levels instead.
    """
    assert "zone_right_meter" not in geometry.regions


# ---- Agreement with the artwork ------------------------------------------


def test_layout_matches_the_artwork(geometry) -> None:
    """The layout must describe the artwork that actually ships."""
    image = load_base_image()
    geometry.validate_against_artwork(image.width(), image.height())


def test_layout_mismatch_is_reported(geometry) -> None:
    with pytest.raises(SkullGeometryError, match="1312x1199"):
        geometry.validate_against_artwork(800, 600)


def test_artwork_is_transparent(geometry) -> None:
    """The background must be genuinely transparent, not a baked panel.

    The skull is drawn on a transparent canvas so the window can be
    shaped like the artwork.
    """
    image = load_base_image()
    assert image.hasAlphaChannel()
    # The four corners are outside the skull and must be see-through.
    # A hair of alpha is tolerated - anti-aliased edges can leave one.
    for x, y in ((0, 0), (image.width() - 1, 0), (0, image.height() - 1),
                 (image.width() - 1, image.height() - 1)):
        assert image.pixelColor(x, y).alpha() < 8, (
            f"corner ({x},{y}) is not transparent - the artwork has a "
            "baked-in background"
        )


# ---- Validation -----------------------------------------------------------


def test_unknown_schema_version_is_rejected(raw_layout) -> None:
    raw_layout["schema_version"] = 999
    with pytest.raises(SkullGeometryError, match="schema_version"):
        SkullGeometry.from_dict(raw_layout)


def test_missing_source_is_rejected(raw_layout) -> None:
    del raw_layout["source"]
    with pytest.raises(SkullGeometryError, match="source"):
        SkullGeometry.from_dict(raw_layout)


def test_missing_required_region_is_rejected(raw_layout) -> None:
    del raw_layout["regions"]["control_stop"]
    with pytest.raises(SkullGeometryError, match="control_stop"):
        SkullGeometry.from_dict(raw_layout)


def test_unknown_region_kind_is_rejected(raw_layout) -> None:
    raw_layout["regions"]["control_stop"]["kind"] = "hexagon"
    with pytest.raises(SkullGeometryError, match="unknown kind"):
        SkullGeometry.from_dict(raw_layout)


def test_unknown_region_role_is_rejected(raw_layout) -> None:
    raw_layout["regions"]["control_stop"]["role"] = "mystery"
    with pytest.raises(SkullGeometryError, match="unknown role"):
        SkullGeometry.from_dict(raw_layout)


def test_duplicate_label_is_rejected(raw_layout) -> None:
    """Two regions with the same label make the overlay unreadable."""
    raw_layout["regions"]["control_stop"]["label"] = "Previous"
    with pytest.raises(SkullGeometryError, match="duplicates the label"):
        SkullGeometry.from_dict(raw_layout)


def test_out_of_bounds_point_is_rejected(raw_layout) -> None:
    raw_layout["regions"]["control_stop"]["points"] = [[0, 0], [9999, 10]]
    with pytest.raises(SkullGeometryError, match="outside"):
        SkullGeometry.from_dict(raw_layout)


def test_rect_needs_two_points(raw_layout) -> None:
    raw_layout["regions"]["control_stop"]["points"] = [[1, 2]]
    with pytest.raises(SkullGeometryError, match="exactly 2 points"):
        SkullGeometry.from_dict(raw_layout)


def test_empty_scales_are_rejected(raw_layout) -> None:
    raw_layout["scales"] = []
    with pytest.raises(SkullGeometryError, match="scales"):
        SkullGeometry.from_dict(raw_layout)


def test_non_json_layout_is_rejected(tmp_path) -> None:
    path = tmp_path / "skull_layout.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(SkullGeometryError, match="not valid JSON"):
        SkullGeometry.load(path)


def test_missing_layout_file_is_rejected(tmp_path) -> None:
    with pytest.raises(SkullGeometryError, match="Could not read"):
        SkullGeometry.load(tmp_path / "nope.json")


# ---- Transformation -------------------------------------------------------


def test_source_and_window_coordinates_round_trip(geometry) -> None:
    scale = geometry.scale_for_width(500)
    assert scale == pytest.approx(500 / 1312)
    x, y = 640.0, 480.0
    wx, wy = geometry.source_to_window(x, y, scale)
    back_x, back_y = geometry.window_to_source(wx, wy, scale)
    assert back_x == pytest.approx(x)
    assert back_y == pytest.approx(y)


def test_normalized_coordinates_are_fractions(geometry) -> None:
    nx, ny = geometry.normalized(1312 / 2, 1199 / 2)
    assert nx == pytest.approx(0.5)
    assert ny == pytest.approx(0.5)


def test_window_size_preserves_the_aspect_ratio(geometry) -> None:
    width, height = geometry.window_size_for(1.0)
    assert width == geometry.default_width
    assert height == pytest.approx(width * 1199 / 1312, abs=1)


def test_window_size_scales_with_the_factor(geometry) -> None:
    small = geometry.window_size_for(0.75)
    large = geometry.window_size_for(1.5)
    assert large[0] == pytest.approx(small[0] * 2)
    # Heights round independently, so allow a pixel of slack.
    assert large[1] == pytest.approx(small[1] * 2, abs=1)


def test_zero_scale_is_rejected(geometry) -> None:
    with pytest.raises(SkullGeometryError):
        geometry.window_to_source(1, 1, 0)


# ---- Hit testing ----------------------------------------------------------


def test_hit_testing_finds_a_control(geometry) -> None:
    """The centre of the play/pause glyph must hit that control."""
    region = geometry.region("control_play_pause")
    x0, y0, x1, y1 = region.bounding_box()
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hit = geometry.region_at(cx, cy)
    assert hit is not None
    assert hit.id == "control_play_pause"


def test_hit_testing_finds_the_drag_region(geometry) -> None:
    region = geometry.region("drag_forehead")
    x0, y0, x1, y1 = region.bounding_box()
    hit = geometry.region_at((x0 + x1) / 2, (y0 + y1) / 2)
    assert hit is not None
    assert hit.role == ROLE_DRAG


def test_hit_testing_misses_empty_space(geometry) -> None:
    """The far corners of the canvas are not part of the skull."""
    assert geometry.region_at(5, 5) is None
    assert geometry.region_at(1300, 1190) is None


def test_controls_win_over_drag_regions(geometry) -> None:
    """A control drawn inside the drag area still behaves as a button."""
    control = geometry.region("control_prev")
    x0, y0, x1, y1 = control.bounding_box()
    hit = geometry.region_at((x0 + x1) / 2, (y0 + y1) / 2)
    assert hit.role == ROLE_CONTROL


def test_ellipse_containment(geometry) -> None:
    region = geometry.region("eye_left_mask")
    (cx, cy), (rx, ry) = region.points
    assert region.contains(cx, cy)
    assert not region.contains(cx + rx + 10, cy)


# ---- The seek bar ---------------------------------------------------------


def test_the_seek_control_covers_the_whole_track(geometry) -> None:
    """The clickable bar has to be the whole groove, not half of it.

    The artwork's jaw bar runs from under the cheek to the far side of
    the jaw. A control that stops halfway leaves most of the bar
    dead.
    """
    control = geometry.region("control_seek").bounding_box()
    track = geometry.region("seek_track").bounding_box()
    assert control[0] <= track[0] + 2
    assert control[2] >= track[2] - 2


def test_the_thumb_travels_the_whole_track(geometry) -> None:
    """The thumb's centre goes from one end of the bar to the other.

    It is inset by half its own width so that it never hangs over the
    artwork, but it still covers the track end to end.
    """
    start, end = geometry.seek_travel()
    track = geometry.region("seek_track").bounding_box()
    thumb = geometry.region("seek_handle").bounding_box()
    half = (thumb[2] - thumb[0]) / 2.0

    assert start == pytest.approx(track[0] + half)
    assert end == pytest.approx(track[2] - half)
    assert end > start


def test_the_track_is_wide_enough_for_the_thumb(geometry) -> None:
    start, end = geometry.seek_travel()
    assert end - start > 100.0


# ---- The play/pause tooth -------------------------------------------------


def test_the_play_pause_control_covers_the_whole_tooth(geometry) -> None:
    """The pause button is the tooth, not the left part of it.

    The other teeth are hit by their glyph, but the pause symbol sits
    in the middle of a much wider tooth, and the control used to stop
    before the tooth's right edge - so the right of the tooth was dead.
    """
    control = geometry.region("control_play_pause").bounding_box()
    glyph = geometry.region("glyph_play_pause").bounding_box()

    # The control reaches past the glyph on both sides.
    assert control[0] < glyph[0]
    assert control[2] > glyph[2]
    # And the glyph stays centred in it.
    assert control[0] + control[2] == pytest.approx(glyph[0] + glyph[2], abs=40)


def test_the_play_pause_control_does_not_swallow_its_neighbours(geometry) -> None:
    """Widening the pause button must not steal the teeth beside it."""
    pause = geometry.region("control_play_pause").bounding_box()
    for name in ("control_prev", "control_stop"):
        other = geometry.region(name).bounding_box()
        assert pause[0] >= other[2] or pause[2] <= other[0], (
            f"the pause control overlaps {name}"
        )


def test_every_tooth_is_a_whole_target(geometry) -> None:
    """The transport teeth are the buttons, not the little glyphs.

    A control that only covers the symbol baked into the tooth leaves
    most of the tooth dead - which is how the stop button used to
    behave.
    """
    for control_id, glyph_id in (
        ("control_play_pause", "glyph_play_pause"),
        ("control_stop", "glyph_stop"),
    ):
        control = geometry.region(control_id).bounding_box()
        glyph = geometry.region(glyph_id).bounding_box()

        assert control[0] < glyph[0], f"{control_id} misses the left of its glyph"
        assert control[2] > glyph[2], f"{control_id} misses the right of its glyph"
        # And the glyph stays in the middle of it.
        assert control[0] + control[2] == pytest.approx(
            glyph[0] + glyph[2], abs=60
        )


def test_the_transport_controls_do_not_overlap(geometry) -> None:
    """Four teeth, four buttons - and they must not fight over a tooth."""
    names = (
        "control_prev",
        "control_play_pause",
        "control_stop",
        "control_next",
    )
    boxes = [geometry.region(name).bounding_box() for name in names]
    for index, first in enumerate(boxes):
        for second in boxes[index + 1:]:
            assert first[0] >= second[2] or first[2] <= second[0], (
                f"{names[index]} overlaps {names[index + 1 + boxes.index(second)]}"
            )


# ---- Minimum hit size -----------------------------------------------------


def test_controls_are_grown_at_the_smallest_scale(geometry) -> None:
    """At 75% the teeth's glyphs are tiny, so their targets must grow."""
    width, _ = geometry.window_size_for(0.75)
    scale = geometry.scale_for_width(width)
    for control in (
        "control_prev",
        "control_play_pause",
        "control_stop",
        "control_next",
        "control_shuffle",
        "control_repeat",
    ):
        grown = geometry.expanded_region(geometry.region(control), scale)
        x0, y0, x1, y1 = grown.bounding_box()
        assert (x1 - x0) * scale >= MIN_HIT_SIZE
        assert (y1 - y0) * scale >= MIN_HIT_SIZE


def test_a_grown_target_never_swallows_its_neighbour(geometry) -> None:
    """Growth stops when it would collide with another control.

    The dial and the speaker glyph sit side by side, so neither can
    grow into the other.
    """
    width, _ = geometry.window_size_for(0.75)
    scale = geometry.scale_for_width(width)
    for control in ("control_volume", "control_mute", "control_seek"):
        region = geometry.region(control)
        assert geometry.expanded_region(region, scale) is region


def test_the_adjacent_controls_are_still_usable(geometry) -> None:
    """Left alone, they are still big enough to hit.

    The dial and the speaker glyph sit diagonally beside each other in
    the artwork, so neither can grow without swallowing the other. At
    the smallest scale the speaker is the smallest target in the
    interface - double-clicking the dial mutes too, which is the
    primary route.
    """
    width, _ = geometry.window_size_for(0.75)
    scale = geometry.scale_for_width(width)
    for control in ("control_volume", "control_mute", "control_seek"):
        x0, y0, x1, y1 = geometry.region(control).bounding_box()
        assert (x1 - x0) * scale >= 15.0
        assert (y1 - y0) * scale >= 14.0


def test_a_region_that_is_already_big_enough_is_not_grown(geometry) -> None:
    """Growth only kicks in when the target is too small."""
    scale = geometry.scale_for_width(geometry.default_width)
    big = Region(
        id="big",
        kind=KIND_RECT,
        role=ROLE_CONTROL,
        points=((0, 0), (400, 400)),
        label="big",
    )
    assert geometry.expanded_region(big, scale) is big


def test_the_grown_region_is_the_one_that_is_hit(geometry) -> None:
    """A point just outside the glyph still hits the control."""
    width, _ = geometry.window_size_for(0.75)
    scale = geometry.scale_for_width(width)
    region = geometry.region("control_prev")
    x0, y0, x1, y1 = region.bounding_box()

    # Just past the right-hand edge of the artwork bounds, but inside
    # the grown target.
    probe = (x1 + 2, (y0 + y1) / 2)
    assert not region.contains(*probe)
    hit = geometry.region_at(probe[0], probe[1], scale)
    assert hit is not None
    assert hit.id == "control_prev"


def test_growing_a_control_does_not_swallow_its_neighbour(geometry) -> None:
    """The grown targets must not overlap each other."""
    width, _ = geometry.window_size_for(0.75)
    scale = geometry.scale_for_width(width)
    grown = {
        name: geometry.expanded_region(geometry.region(name), scale)
        for name in ("control_prev", "control_play_pause", "control_stop",
                     "control_next")
    }
    boxes = {
        name: region.bounding_box() for name, region in grown.items()
    }
    names = list(boxes)
    for i, first in enumerate(names):
        for second in names[i + 1:]:
            ax0, ay0, ax1, ay1 = boxes[first]
            bx0, by0, bx1, by1 = boxes[second]
            overlap = ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1
            assert not overlap, f"{first} and {second} overlap"


def test_rect_containment_is_inclusive(geometry) -> None:
    region = geometry.region("control_stop")
    x0, y0, x1, y1 = region.bounding_box()
    assert region.contains(x0, y0)
    assert region.contains(x1, y1)
    assert not region.contains(x0 - 1, y0)
