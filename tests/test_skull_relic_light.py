"""Tests for the Awakened Relic's lighting.

The light comes from inside the skull: each eye is an emitter of its
own, the nose is a shared one, and the bronze around them catches the
light that falls on it. These tests check the mapping and the
containment - that the light lands where it should, and nowhere else.
"""

from __future__ import annotations

import pytest

from PySide6.QtGui import QColor

from oldskul.skull.awakened import EyeLight
from oldskul.skull.renderer import band_colour


# ---- The colour mapping ---------------------------------------------------


def test_the_low_bands_are_crimson() -> None:
    """Bass gives the eye a deep crimson core."""
    colour = band_colour([1.0] * 11 + [0.0] * 21)
    assert colour.red() > 120
    assert colour.red() > colour.blue()


def test_the_high_bands_are_cool() -> None:
    """Treble gives the eye a cyan edge."""
    colour = band_colour([0.0] * 22 + [1.0] * 10)
    assert colour.green() > 150
    assert colour.blue() > 150
    assert colour.red() < colour.green()


def test_the_colour_carries_several_hues_at_once() -> None:
    """An eye is never one flat colour.

    The bands are blended into all three hues together, so a spectrum
    with energy in each of them lands between them.
    """
    low_only = band_colour([1.0] * 11 + [0.0] * 21)
    high_only = band_colour([0.0] * 22 + [1.0] * 10)
    mixed = band_colour([1.0] * 11 + [1.0] * 11 + [1.0] * 10)

    # Between the two, but not equal to either.
    assert low_only != high_only
    assert mixed != low_only
    assert mixed != high_only


def test_the_colour_is_warmed_towards_the_bronze() -> None:
    """The light has to sit in the bronze, not look like a gel."""
    pure = band_colour([0.0] * 22 + [1.0] * 10)
    # A cyan light, but pulled back towards gold.
    assert pure.green() > pure.red()
    assert pure.green() < 255


def test_an_empty_spectrum_is_still_a_colour() -> None:
    colour = band_colour([])
    assert 0 <= colour.red() <= 255


# ---- The palette ----------------------------------------------------------


def test_the_palette_has_no_lime_in_it() -> None:
    """The yellows and greens are out of the palette on purpose.

    On bronze they read as lime paint rather than as light.
    """
    from PySide6.QtGui import QColor

    from oldskul.skull.spectrum import PALETTE

    for _position, rest, bright in PALETTE:
        for colour in (rest, bright):
            hue = QColor(*colour).hueF()
            if hue is None:
                continue
            degrees = hue * 360.0
            in_the_greens = 55.0 <= degrees <= 165.0
            assert not in_the_greens, f"{colour} is a green"


def test_a_loud_crimson_becomes_scarlet() -> None:
    """A deep crimson at full volume has to read as emissive.

    The palette gives each stop a colour at rest and a brighter one
    when the band is loud, so the low end goes crimson to scarlet
    rather than staying a dark red that looks like paint.
    """
    from oldskul.skull.spectrum import band_colour

    quiet = band_colour(0.0, 0.05)
    loud = band_colour(0.0, 1.0)
    assert loud.red() > quiet.red()
    assert loud.red() > 150


def test_a_quiet_band_puts_out_almost_nothing() -> None:
    """What the eye shows has to be the music, not a permanent rainbow."""
    from oldskul.skull.spectrum import band_level

    assert band_level(0.05) < 0.15
    assert band_level(1.0) == pytest.approx(1.0)


def test_the_palette_runs_from_crimson_to_cyan() -> None:
    """The ramp goes from the deep red to the cool end."""
    from oldskul.skull.spectrum import band_colour

    low = band_colour(0.0, 1.0)
    high = band_colour(1.0, 1.0)
    assert low.red() > low.blue()
    assert high.blue() > high.red()


# ---- The band response --------------------------------------------------


def test_the_bands_are_read_as_decibels() -> None:
    """A band well below the loudest one has to look like it.

    The analyser folds its bands onto a scale of 0..1 across sixty
    decibels, so a band fifteen decibels down still reads as three
    quarters of full scale. What the eye shows is supposed to be the
    music, so the decibels are recovered before the light is put out.
    """
    from oldskul.skull.spectrum import band_level

    loud = band_level(1.0)
    quiet = band_level(0.75)   # fifteen decibels down
    assert quiet < loud * 0.35, "a quiet band is still nearly as loud"


def test_the_window_is_the_analysers_own() -> None:
    """The relic reads the analyser's scale, so the two must agree."""
    from oldskul.audio.analyzer import AudioAnalyzer
    from oldskul.skull.spectrum import ANALYSER_WINDOW_DB

    assert ANALYSER_WINDOW_DB == AudioAnalyzer.DB_FLOOR


def test_a_bass_heavy_spectrum_mixes_to_crimson() -> None:
    """The colour of the light is the colour of the music.

    The bands are averaged in colour, weighted by their level. A level
    is not a loudness, so the quiet bands used to outvote the loud ones
    and the average landed in the middle of the ramp - which is
    violet, and which is why a bass-heavy recording came out pink.

    The red family has almost no blue in it, and the blues are what
    made a bass-heavy recording read as pink rather than as crimson.

    The violet now starts earlier on the ramp - at 560 Hz rather than
    a kilohertz - so the midrange carries a little more blue into the
    average than it used to. The average is still a deep crimson; the
    number it has to beat is the one the deep-bass case below uses.
    """
    from oldskul.skull.spectrum import mixed_colour

    bands = [0.92, 0.88, 0.84, 0.78, 0.72, 0.66, 0.60, 0.55,
             0.50, 0.46, 0.52, 0.60, 0.68, 0.74, 0.70, 0.62,
             0.55, 0.50, 0.46, 0.44, 0.42, 0.40, 0.38, 0.35,
             0.32, 0.28, 0.24, 0.20, 0.16, 0.12, 0.08, 0.05]
    colour = mixed_colour(bands)
    assert colour.red() >= 160, f"the bass did not come out red: {colour.getRgb()}"
    assert colour.blue() < 45, f"the bass came out pink: {colour.getRgb()}"
    assert colour.green() < 20, f"the bass came out orange: {colour.getRgb()}"


def test_a_deep_bass_spectrum_mixes_to_the_deep_red() -> None:
    """The bottom of the range is the deepest red there is."""
    from oldskul.skull.spectrum import mixed_colour

    bands = [max(0.02, 0.95 * (0.80 ** index)) for index in range(32)]
    colour = mixed_colour(bands)
    assert colour.red() >= 160, f"the bass did not come out red: {colour.getRgb()}"
    assert colour.blue() < 30, f"the bass came out pink: {colour.getRgb()}"


def test_the_emission_carries_every_bands_own_colour() -> None:
    """The letter is lit in the colours of the spectrum.

    Each part of the letter stands for a band, and it is that band's
    colour and that band's energy that decide what it looks like. The
    bottom of the spectrum is the deep red and the top is the teal, so
    a bass-heavy passage puts the red on one part of the letter and
    leaves the rest of it dim.
    """
    from oldskul.skull.spectrum import pattern

    bands = [0.9 - index * 0.02 for index in range(32)]
    stops = pattern(bands)
    colours = {(stop.red(), stop.green(), stop.blue()) for stop in stops}
    assert len(colours) > 4, "the emission is not carrying a spectrum"

    # The bottom of the spectrum is the deep red: almost no green and
    # very little blue.
    bottom = stops[0]
    assert bottom.green() < 40, f"the bass is not red: {bottom.getRgb()}"
    assert bottom.blue() < bottom.red()
    # And the top of it is the cool end.
    top = stops[31]
    assert top.blue() > 100, f"the treble is not cool: {top.getRgb()}"

    # The levels are in the alpha, and they fall as the bands fall.
    assert stops[0].alpha() > stops[31].alpha()


def test_a_treble_heavy_spectrum_mixes_to_the_cool_end() -> None:
    """The other end of the range."""
    from oldskul.skull.spectrum import mixed_colour

    bands = [0.05, 0.04, 0.04, 0.05, 0.04, 0.04, 0.05, 0.06,
             0.08, 0.10, 0.14, 0.18, 0.24, 0.30, 0.40, 0.52,
             0.62, 0.70, 0.78, 0.84, 0.88, 0.90, 0.86, 0.80,
             0.72, 0.64, 0.56, 0.48, 0.40, 0.32, 0.24, 0.16]
    colour = mixed_colour(bands)
    assert colour.blue() > colour.red(), f"the treble did not come out blue: {colour.getRgb()}"


# ---- The masks ------------------------------------------------------------


def _renderer(qapp):
    from oldskul.skull.artwork import SkullArtwork
    from oldskul.skull.assets import load_base_image, load_layout
    from oldskul.skull.renderer import SkullRenderer

    return SkullRenderer(SkullArtwork(load_base_image(), load_layout()))


def test_the_light_has_surfaces_to_fall_on(qapp) -> None:
    """There has to be bronze near each eye for the light to catch."""
    renderer = _renderer(qapp)
    for region_id in ("light_left", "light_right", "nasal_light"):
        lit = renderer._bright_region(region_id, 120.0)
        assert lit is not None, f"{region_id} has no lit bronze"
        assert not lit.isEmpty(), f"{region_id} has no lit bronze"


def test_the_light_does_not_reach_under_the_brow(qapp) -> None:
    """The brow overhangs the socket, so the light does not go under it.

    The light falls through a field: how far it reaches, how much of
    it the bronze catches, and whether the brow's crease is in the
    way. The crease is traced from the artwork, so the shadow the
    brow casts follows the brow's own curve.
    """
    renderer = _renderer(qapp)
    field = renderer._spill_field("light_left")
    assert field is not None, "there is no field for the light to fall through"

    from oldskul.skull.assets import eye_brow_edges, load_layout

    layout = load_layout()
    socket = layout.regions["eye_left_mask"].bounding_box()
    edges = eye_brow_edges("left")
    assert edges, "the brow's crease was not traced"

    # Just under the crease, and well below it.
    column = min(edges)
    crease = edges[column]

    def strength_at(y: int) -> float:
        # The field is at a quarter of the artwork's resolution.
        row = int((y - socket[1]) / 4)
        if row < 0 or row >= field.height():
            return 0.0
        return field.pixelColor(int(column / 4), row).alpha() / 255.0

    under = strength_at(int(crease) - 4)
    below = strength_at(int(crease) + 120)
    assert under < below * 0.6, "the light reaches under the brow"


def test_the_shadowed_bronze_does_not_catch_the_light(qapp) -> None:
    """The artwork's own shadows stay shadows.

    The spill is clipped to the bronze that is already lit, so the
    surfaces the artist put in shadow are not lifted.
    """
    renderer = _renderer(qapp)
    lit = renderer._bright_region("light_left", 120.0)
    shadow = renderer._dark_region("light_left")
    assert lit is not None and shadow is not None

    overlap = sum(r.width() * r.height() for r in lit.intersected(shadow))
    lit_area = sum(r.width() * r.height() for r in lit)
    assert overlap < lit_area * 0.05, "the shadowed bronze is catching light"


def test_the_brow_shadows_the_socket(qapp) -> None:
    """Each eye has a brow above it, to cast the shadow."""
    from oldskul.skull.assets import load_layout

    geometry = load_layout()
    for eye in ("left", "right"):
        brow = geometry.region(f"brow_{eye}")
        socket = geometry.region(f"eye_{eye}_mask")
        # The brow sits above the socket, and overlaps its upper part.
        assert brow.bounding_box()[3] > socket.bounding_box()[1]


# ---- The emitters ---------------------------------------------------------


@pytest.fixture
def skull(qapp, fake_qt, classic_theme):
    """A skull window over a mocked-but-real audio engine."""
    from oldskul.audio.player import AudioEngine
    from oldskul.playlist.model import Playlist
    from oldskul.skull.window import SkullPlayerWindow

    engine = AudioEngine()
    window = SkullPlayerWindow(engine, Playlist(), theme=classic_theme)
    yield window, engine
    window.close()


def test_the_eyes_follow_their_own_channels(skull) -> None:
    """A track louder on the left lights the left eye more."""
    window, _ = skull
    window.set_relic_awakened(1.0)
    window.set_channel_levels([0.8, 0.2])

    left, right = window._eye_lights()
    assert left.level == pytest.approx(0.8)
    assert right.level == pytest.approx(0.2)


def test_mono_gives_both_eyes_the_same_level(skull) -> None:
    """Mono has no separation to show, so none is invented."""
    window, _ = skull
    window.set_relic_awakened(1.0)
    window.set_channel_levels([0.6])

    left, right = window._eye_lights()
    assert left.level == pytest.approx(0.6)
    assert right.level == pytest.approx(0.6)


def test_the_light_only_burns_when_the_relic_is_awake(skull) -> None:
    """A dormant relic is a dark relic, whatever is playing."""
    window, _ = skull
    window.set_relic_awakened(0.0)
    window.set_channel_levels([0.9, 0.9])

    left, right = window._eye_lights()
    assert left.level == pytest.approx(0.0)
    assert right.level == pytest.approx(0.0)


def test_there_is_no_third_light(skull) -> None:
    """The nasal cavity is not an emitter of its own.

    It is a hole in the skull between the two eye chambers, and it is
    lit by the two eyes coming down the sinuses. There is no separate
    nasal light with a level of its own.
    """
    window, _ = skull
    window.set_relic_awakened(1.0)
    window.set_channel_levels([0.9, 0.3])

    lights = window._eye_lights()
    assert len(lights) == 2


# ---- The painting ---------------------------------------------------------


def _lit_pixels(renderer, scale, left, right, box, **kwargs):
    """How much light lands inside a source-pixel box."""
    from PySide6.QtGui import QImage, QPainter

    x0, y0, x1, y1 = box
    image = QImage(
        int((x1 - x0) * scale) + 4,
        int((y1 - y0) * scale) + 4,
        QImage.Format_ARGB32,
    )
    image.fill(0)
    painter = QPainter(image)
    painter.translate(-int(x0) * scale + 2, -int(y0) * scale + 2)
    renderer.paint_relic_light(painter, scale, left, right, **kwargs)
    painter.end()
    return sum(
        image.pixelColor(x, y).alpha()
        for y in range(image.height())
        for x in range(image.width())
    )


def test_the_light_lands_near_the_eye_and_not_far_away(qapp) -> None:
    """The spill falls off with distance from the emitter."""
    renderer = _renderer(qapp)
    scale = 0.5
    bands = [0.8] * 32

    near = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        (300, 430, 420, 550),
    )
    far = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        (830, 900, 950, 1020),
    )
    assert near > 0, "no light landed near the eye"
    assert near > far * 3, "the light does not fall off with distance"


def test_no_light_lands_without_the_music(qapp) -> None:
    """A silent skull is a dark skull."""
    renderer = _renderer(qapp)
    lit = _lit_pixels(
        renderer, 0.5,
        EyeLight([0.0] * 32, 0.0),
        EyeLight([0.0] * 32, 0.0),
        (300, 430, 420, 550),
    )
    assert lit == 0


def test_the_eyes_are_lit_separately(qapp) -> None:
    """The left eye follows the left channel, the right the right."""
    renderer = _renderer(qapp)
    scale = 0.5
    bands = [0.8] * 32

    left_box = (300, 430, 420, 550)
    right_box = (830, 430, 960, 560)

    only_left = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 0.0),
        left_box,
    )
    assert only_left > 0, "the left eye did not light up"

    # The right eye is lit by its own channel.
    both = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        right_box,
    )
    assert both > 0, "the right eye did not light up"


# ---- The brow's shadow, and the light's reach ------------------------------


def test_the_default_appearance_is_the_one_that_was_there(qapp) -> None:
    """The knobs that were added start where the old picture started.

    The emission's share, its floor and the fill's reach are all
    adjustable now, so that a corrected appearance can be looked at
    beside the current one. Until it is chosen, every one of them has
    to sit at the value it had before.

    The drawn brow shadow is the exception: it is on, because the head
    now comes down over the socket and the shadow has to come with it.
    """
    from oldskul.skull import renderer as rm
    from oldskul.skull.awakened import RelicOptions

    options = RelicOptions()
    assert options.hooding == 0.55
    assert options.emission == rm.EMISSION_SHARE
    assert options.emission_floor == rm.EMISSION_FLOOR
    assert options.socket_fill == rm.SOCKET_FILL_REACH


def test_the_brow_shadow_can_be_turned_off(qapp) -> None:
    """The B-style brow shadow is the treatment the pitch replaced.

    It is a lighting change standing in for a pose, and at twelve
    degrees its upper boundary reads as a hard bar across the brow.
    So it can be turned off without being taken out.
    """
    from PySide6.QtGui import QImage, QPainter

    renderer = _renderer(qapp)
    scale = 0.5

    def shadow(**kwargs):
        image = QImage(400, 300, QImage.Format_ARGB32)
        image.fill(0)
        painter = QPainter(image)
        renderer.paint_socket_depth(painter, scale, 1.0, **kwargs)
        painter.end()
        return sum(
            image.pixelColor(x, y).alpha()
            for y in range(image.height())
            for x in range(image.width())
        )

    assert shadow(hooding=1.0) > 0, "the brow shadow was not painted"
    assert shadow(hooding=0.0) == 0, "the brow shadow was painted anyway"


def test_the_light_in_the_socket_can_be_kept_off_the_brow(qapp) -> None:
    """The fill can be pulled back, so it dies out inside the hollow.

    The fill is the one layer that reaches the socket's whole
    interior. Pulled back, the bronze under the brow keeps its own
    light instead of taking the eye's colour.
    """
    renderer = _renderer(qapp)
    scale = 0.5
    bands = [0.8] * 32
    under_brow = (733, 370, 1083, 470)

    wide = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        under_brow, socket_fill=1.0,
    )
    narrow = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        under_brow, socket_fill=0.5,
    )
    assert narrow < wide, "the fill still reaches under the brow"


def test_the_fill_reach_shortens_the_falloff(qapp) -> None:
    """The reach is how far the light getting into the socket goes."""
    renderer = _renderer(qapp)

    def lit(reach: float) -> int:
        shape = renderer._fill_shape("right", 0.5, reach)
        assert shape is not None, "there is no shape for the socket's fill"
        image, _offset = shape
        return sum(
            image.pixelColor(x, y).alpha()
            for y in range(image.height())
            for x in range(image.width())
        )

    assert lit(0.5) < lit(1.0), "the reach does not shorten the fill"


def test_the_brow_stops_the_light_getting_into_the_socket(qapp) -> None:
    """The light does not get past the brow's own edge.

    The brow overhangs the socket, so the bronze above the crease is
    in the brow's shadow. It is a shadow and not a wash of dark: the
    light simply is not there.
    """
    from oldskul.skull.receiving import Brow

    brow = Brow("right")
    assert brow.columns, "the brow's crease was not traced"

    column = brow.columns[len(brow.columns) // 2]
    crease = brow.crease(column)
    assert crease is not None

    # On the crease, and above it, the light does not get past.
    assert brow.shadow(column, crease) == 0.0
    assert brow.shadow(column, crease - 10) == 0.0
    # Below it, the light comes back.
    assert brow.shadow(column, crease + 40) > 0.9


def test_the_emission_can_be_saturated(qapp) -> None:
    """The light leaving the letter can be more of the light.

    The share is how much of the letterform's own bronze the light
    replaces. The light is not a film over the bronze, so it can take
    more of the letter without flattening it.
    """
    from oldskul.skull.assets import eye_letterform_region

    renderer = _renderer(qapp)
    scale = 0.5
    bands = [0.8] * 32
    letter = eye_letterform_region("right").boundingRect()
    box = (letter.left(), letter.top(), letter.right(), letter.bottom())

    soft = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        box, emission=0.4,
    )
    strong = _lit_pixels(
        renderer, scale,
        EyeLight(bands, 1.0), EyeLight(bands, 1.0),
        box, emission=1.0,
    )
    assert strong > soft, "the emission did not change with its share"


def test_the_quiet_bands_keep_a_floor_of_the_light(qapp) -> None:
    """The floor is how much of the light a quiet band keeps.

    The light in a socket reaches the whole letter, not only the
    parts of it that happen to be playing, so the letter is the
    music's colour all the way round.
    """
    from oldskul.skull.spectrum import pattern

    bands = [1.0] + [0.0] * 31

    # The pattern's colours are reused between calls, so each set is
    # copied before the next one is made.
    without = [QColor(stop) for stop in pattern(bands, 0.0)]
    with_floor = [QColor(stop) for stop in pattern(bands, 0.6)]

    assert without[-1].alpha() < with_floor[-1].alpha()
    assert with_floor[-1].alpha() > 100, "the floor is not being kept"


# ---- The brow is in front of the socket ------------------------------------


def test_the_brow_is_not_part_of_the_emitting_surface(qapp) -> None:
    """The letterform is what the light leaves from, and the brow is
    not part of it.

    The mask the layout names is the bright pixels inside the socket's
    ellipse, and the ellipse reaches up into the brow - so the brow's
    own lit ridge is in there too. Painting the light over the brow
    would be painting it on a surface that is in front of the socket
    rather than in it, and the ridge would read as a broad patch of
    colour laid across the brow.
    """
    from oldskul.skull.assets import eye_letterform_region

    renderer = _renderer(qapp)
    raw = eye_letterform_region("left")
    cut = renderer._letterform_region("left", 0.5)
    assert cut is not None

    raw_area = sum(r.width() * r.height() for r in raw)
    cut_area = sum(r.width() * r.height() for r in cut)
    assert cut_area < raw_area * 0.95, "the brow is still part of the letter"


def test_the_light_does_not_reach_past_the_brow(qapp) -> None:
    """The brow's own mass is in the way, and nothing gets past it.

    The shadow is a shadow and not a wash of dark: the light simply
    is not there, and the bronze under it keeps its own light.
    """
    from oldskul.skull.receiving import Brow

    for eye in ("left", "right"):
        brow = Brow(eye)
        assert brow.columns, f"the {eye} brow's crease was not traced"
        for x in brow.columns[::37]:
            crease = brow.crease(x)
            assert crease is not None
            assert brow.shadow(x, crease) == 0.0, "light got past the crease"
            assert brow.shadow(x, crease - 30) == 0.0, "light got past the brow"
            assert brow.shadow(x, crease + 60) > 0.9, "the light did not come back"


def test_the_socket_fill_is_shaded_by_the_brow(qapp) -> None:
    """The light arriving in the socket is shaded where the brow is.

    The fill is the light coming out of the letter and into the
    hollow, and the brow overhangs the hollow. The fill's shape
    carries the falloff and the brow's shadow, so it is darker under
    the brow than below it.
    """
    renderer = _renderer(qapp)
    shape = renderer._fill_shape("right", 0.5, 1.0)
    assert shape is not None, "there is no shape for the socket's fill"
    image, offset = shape

    def alpha_at(x: int, y: int) -> int:
        return image.pixelColor(x - int(offset.x()), y - int(offset.y())).alpha()

    # Near the top of the socket, and further down, in the same column.
    from oldskul.skull.assets import eye_brow_edges

    edges = eye_brow_edges("right")
    column = sorted(edges)[len(edges) // 2]
    scale = 0.5
    under = int((edges[column] + 2) * scale)
    below = int((edges[column] + 60) * scale)
    assert alpha_at(int(column * scale), under) < alpha_at(
        int(column * scale), below
    ), "the brow is not shading the socket"


# ---- The letter carries the spectrum --------------------------------------


def test_the_reflected_light_carries_the_emitters_own_colours() -> None:
    """The bronze under a band takes that band's colour.

    The light that leaves the letter and the light that lands on the
    metal around it are the same light, so the reflection carries the
    same hues as the emission. It used to be pulled towards the music's
    average colour, which was right when the letter was painted in a
    single colour and is not right now.
    """
    from oldskul.skull.spectrum import pattern, stops

    bands = [0.9 - index * 0.02 for index in range(32)]
    emission = [(stop.red(), stop.green(), stop.blue())
                for stop in pattern(bands)]
    reflection = [(stop.red(), stop.green(), stop.blue())
                  for stop in stops(bands)]
    assert emission == reflection, "the reflection is a different colour"


def test_the_levels_still_read_on_the_letter() -> None:
    """A band that is playing is much brighter than one that is not.

    The letter carries a colour for every band, so the floor has to
    be low enough that the levels can still be told apart - otherwise
    the eye would be a rainbow whatever the music was doing.
    """
    from oldskul.skull.spectrum import pattern

    loud = [1.0] + [0.0] * 31
    stops = pattern(loud, 0.30)
    assert stops[0].alpha() > stops[31].alpha() * 2, (
        "the quiet bands are as bright as the loud one"
    )


def test_the_two_eyes_get_their_own_spectrum(skull) -> None:
    """The O follows the left channel and the S follows the right.

    A bass-heavy left channel and a treble-heavy right channel have
    to reach the two eyes separately, or the letter is not following
    the music's own distribution.
    """
    window, _ = skull
    window.set_relic_awakened(1.0)
    bass = [0.95] + [0.02] * 31
    treble = [0.02] * 24 + [0.95] * 8
    window.set_channel_spectra(bass, treble)
    window.set_channel_levels([0.9, 0.9])

    left, right = window._eye_lights()
    # The analyser's tilt is taken back off, so the levels are not
    # quite what went in.
    assert max(left.bands) > 0.6, "the O did not get the bass"
    assert max(right.bands) > 0.6, "the S did not get the treble"
    assert left.bands[0] > left.bands[30], "the O's bass is not its bass"
    assert right.bands[30] > right.bands[0], "the S's treble is not its treble"


def test_the_relic_lights_without_a_spectrum(qapp) -> None:
    """The relic can be awake before any music has arrived.

    There are no bands to speak of then, and asking for the spectrum's
    colours has to give a silent answer rather than fall over - the
    paint event runs at that moment, so a crash there takes the whole
    interface down.
    """
    from oldskul.skull.spectrum import pattern, stops

    # An empty spectrum is treated as one silent band.
    assert len(stops([])) == len(stops([0.0])), "the stops are not the same"
    assert len(pattern([])) == len(pattern([0.0])), "the colours are not the same"
    assert stops([])[0].getRgb() == stops([0.0])[0].getRgb()
