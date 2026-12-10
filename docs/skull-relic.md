# Skull Relic

Skull Relic is a **presentation mode**: a frameless, skull-shaped
window that draws itself from artwork instead of laying out standard
widgets. It is not a skin — the theme system is untouched.

The two presentations are two windows over the *same* player: one
audio engine, one playlist, one settings file. You can switch between
them at any time without interrupting playback.

```
┌──────────────────────┐          ┌──────────────────────┐
│  skull_relic.png     │          │  skull_relic.png     │
│  ┌────────────────┐  │          │  ┌────────────────┐  │
│  │  ( O )   ( S ) │  │   ⇄      │  │  ( O )   ( S ) │  │
│  │   ᐠᐠᐠᐠᐠᐠᐠᐠ   │  │          │  │   ᐠᐠᐠᐠᐠᐠᐠᐠ   │  │
│  │  ◀◀  ⏸  ■  ▶▶  │  │          │  │  ◀◀  ⏸  ■  ▶▶  │  │
│  └────────────────┘  │          │  └────────────────┘  │
└──────────────────────┘          └──────────────────────┘
   Skull Player                      Classic Player
```

---

## 1. Using it

**Switch to Skull Relic:** *View ▸ Skull Relic Interface* in the
conventional player.

**Switch back:** right-click the skull and choose *Classic Interface*.

**Playlist:** `Ctrl+L`, or the right-click menu. It opens as a
separate floating window and keeps its state when hidden.

**The last session comes back.** The queue, the volume, the mute flag
and the playback modes belong to the *player*, not to a window, so they
are restored before any window is built - whichever presentation
starts. A session that begins in Skull Relic therefore has its
playlist waiting, and a track is one double-click away from playing.

A track is **loaded** at startup, so that pressing play plays
something, but it is not started - the player opens paused. With
shuffle on, the track it opens with is picked at random, since the
queue has no order to start from.

**Scale:** right-click ▸ *Scale* ▸ 75% / 100% / 125% / 150%.

**Live tuning:** right-click ▸ *Options ▸ Awakened Relic*. Sliders
for the relic's lighting and animation, which take effect at once
while the music plays — see [section 6](#6-the-live-tuning).
`Ctrl+J` opens it too.

**Debug overlay:** the developer's panel, `Ctrl+Shift+F12`, has a
checkbox for it.  The ordinary interface says nothing about it.

**The keys.** The Skull answers the same keys as the conventional
interface, so the player feels like the same program whichever is up:
`Space` plays and pauses, `Ctrl+M` mutes, `Ctrl+L` opens the playlist,
`Ctrl+Left` and `Ctrl+Right` move between tracks, `Ctrl+S` turns the
shuffle on and off, `Ctrl+R` cycles the repeat mode, and the arrow
keys seek and move the volume.

The one that differs is `Ctrl+J`. The conventional interface toggles
its visualiser; the Skull has no visualiser of its own, so the key
opens the relic's own controls instead — which is the thing on screen
worth adjusting.

**Recovery:** if the artwork or geometry ever fails to load, OldSkul
logs the reason and stays in the conventional interface. You can also
force the conventional interface from the command line:

```
oldskul --classic-ui
```

---

## 2. The layout file

`src/oldskul/skull/assets/skull_relic/skull_layout.json` is the
**single source of truth** for the skull's geometry. Painting, hit
testing and the debug overlay all read the same file, so an
incorrectly aligned overlay means a real geometry problem rather than
a separate overlay problem.

### Coordinates

All coordinates are **source-image pixels** — the pixel grid of
`skull_base.png`, which is 1312 × 1199. The window renders the
artwork at some scale, and every consumer maps through one shared
transformation, so nothing has to know the scale.

### Regions

```json
"regions": {
  "control_stop": {
    "kind": "rect",
    "role": "control",
    "points": [[718, 875], [775, 942]],
    "label": "Stop"
  }
}
```

| Field | Meaning |
|---|---|
| `kind` | `rect`, `ellipse`, `polygon`, `polyline` or `arc` |
| `role` | `control`, `drag`, `mask`, `path`, `text` or `decorative` |
| `points` | shape data, see below |
| `label` | shown by the debug overlay; must be unique |

Point data per shape:

| Shape | `points` |
|---|---|
| `rect` | `[[x0, y0], [x1, y1]]` |
| `ellipse` | `[[cx, cy], [rx, ry]]` |
| `polygon` | `[[x, y], ...]` — closed |
| `polyline` | `[[x, y], ...]` — open |
| `arc` | `[[cx, cy], [rx, ry], [start_deg, span_deg]]` |

Angles are measured clockwise from 3 o'clock in the image's
y-down space: 0° is right, 90° is down, 180° is left.

### Roles

| Role | Meaning |
|---|---|
| `control` | an interactive region — hit tested first, so a control drawn inside the drag area still behaves as a button |
| `drag` | moves the window (the forehead) |
| `mask` | an illumination mask (the eye recesses) |
| `path` | a curve (the marquee) |
| `text` | a text placement zone (the right-eye readouts) |
| `decorative` | drawn but not interactive |

### Eye masks

```json
"eye_masks": {
  "left":  {"region": "eye_left_mask",  "file": "masks/eye_left.png"},
  "right": {"region": "eye_right_mask", "file": "masks/eye_right.png"}
}
```

Each eye names two things:

* the **region** — the geometry the light is bounded by. This is what
  the debug overlay draws.
* the **file** — the derived mask: the artwork's actual dark recess,
  rendered to a PNG. This is what Milestone D lights up.

They are different things on purpose. The region is a generous ellipse
around the socket, because the glow spills over the bronze letterform.
The mask is the pixel-accurate recess, so the illumination can come
from *behind* the O and S without covering them.

The right eye may also name a **letterform** — the S's own strokes,
derived the same way. The light comes from behind it, so the letter
glows rather than a rectangle of bars sitting in the socket.

```json
"right": {
  "region": "eye_right_mask",
  "file": "masks/eye_right.png",
  "letterform": "masks/eye_right_letterform.png"
}
```

All of these are regenerated from the layout and the artwork by
`scripts\derive_skull_assets.py`, so they cannot drift apart. A mask
naming a region that does not exist is rejected at load time.

### Required regions

### Validation

The layout is validated at startup:

* valid JSON, recognised `schema_version`
* source dimensions match the artwork that actually shipped
* required regions present, with the right roles
* no duplicate labels
* every point inside the artwork's bounds

Anything wrong raises `SkullGeometryError` with a message that says
what to fix. The layout is never silently ignored.

---

## 3. Calibrating the geometry

The debug overlay (the developer's panel, `Ctrl+Shift+F12`) is the
calibration tool. It draws:

* every control as an outlined box with a label
* the drag region
* the eye illumination masks (dashed)
* the marquee curve (dashed)
* the right-eye text zones
* a readout of the cursor in window, source and normalised coordinates,
  the region under the cursor, and the current scale

To adjust a region:

1. Turn the overlay on.
2. Move the mouse over the feature you want to hit; the readout gives
   the source coordinates.
3. Put those coordinates in the layout file.
4. Re-run the capture script to check the result.

### Capturing screenshots

```
.\.venv\Scripts\python.exe scripts\capture_skull.py
```

writes `skull.png` and `skull_debug.png` to
`%LOCALAPPDATA%\OldSkulPlayer\screenshots\`. Pass `--out` to choose
another folder, or `--scale 1.5` for another size.

> The Qt *offscreen* platform has no font database, so overlay labels
> come out as empty boxes when capturing headless. Capture on the
> desktop platform when you are calibrating.

---

## 4. The artwork

```
src/oldskul/skull/assets/skull_relic/
    skull_base.png        runtime artwork (transparent) - committed, frozen
    skull_reference.png   design reference - not shipped
    skull_layout.json     the geometry
    masks/                derived illumination masks
    derived/              derived artwork (silhouette)
    runes/                baked rune masks
    source/               the master's artwork and the donor - not shipped
```

`skull_base.png` is genuinely transparent — the corners have zero
alpha — so the window can be shaped like the artwork and the skull
appears to float on the desktop.

The artwork is the authoritative production asset and it is committed:
a build packages it as it stands and never regenerates it. The
`source/` folder beside it holds the master's own artwork and the
donor, and is kept as historical reference; it is not packaged.

The reference image is a mock-up with the text and indicators baked
into the illustration. It is a **visual target only**; it is never used
as the runtime background, and it is not packaged.

### Derived assets

```
.\.venv\Scripts\python.exe scripts\derive_skull_assets.py
```

regenerates the silhouette and the eye masks from the artwork and the
layout. The source artwork is never modified.

---

## 5. The controls

The artwork's own features are the controls. There are no buttons.

| Feature | Action |
|---|---|
| **Teeth** | Previous, play/pause, stop, next. The play/pause socket shows a play triangle unless the music is playing - the artwork bakes in a pause symbol, and the interface swaps it for the live state. |
| **Left cheek** | Shuffle. A steady glow shows it is on. |
| **Right cheek** | Repeat. Cycles Off → All → One. The glow is brighter in "One", and "One" carries a **1** in the middle of the loop. |
| **Lower-left dial** | Volume. Drag it down to raise the volume, up to lower it — the dial reads downwards, like its gauge. Sliding right raises it and left lowers it. The wheel follows the dial. Double-click to mute. The lit arc runs along the dial's own tick marks and shows the level. |
| **Speaker glyph** | Mute. |
| **Jaw** | Seek. Click to jump, drag the rune to scrub. |

### Showing a toggle's state

The three toggles are drawn so their state can be read at a glance:

* **Shuffle** and **repeat**, when they are **off**, are greyed out and
  struck through with a forward slash.
* **Mute**, when the sound is **muted**, is greyed out and its sound
  waves are painted away — a muted speaker has no waves, so it needs
  no slash.

The glyphs are baked into the artwork, so the shape of each one is read
back from the pixels: that is what lets the grey land on the glyph and
nowhere else, leaving the socket around it alone.

### The repeat-one badge

Repeat-one is the same loop as repeat-all with a **1** in the middle of
it — the oldest convention there is — and the 1 is drawn live, in the
hollow of the loop.

The hollow is about thirty pixels across in the artwork and about
nineteen tall, which is eleven by seven on the screen at the default
size. A typeface's digit at that size is a solid blob, so the 1 is
**drawn rather than set**: a stem with a flag over it, *filled* rather
than stroked, because a stroked line a pixel wide antialiases down to
almost nothing while a filled shape keeps its weight. It is filled with
the same pale-to-amber fall the lit loop has, so it reads as part of
the glyph rather than as something laid on top of it.

Two things matter for placing it. The artwork is drawn into the window
as a scaled pixmap and the painter is never scaled, so the badge's
position has to be multiplied by the scale itself — at the artwork's
own coordinates it would land far outside the window. And it is drawn
*after* the control's glow, so the glow does not wash it out.

### The seek groove

The jaw's groove runs from x 386 to x 922 in source pixels, and the
rune's centre travels the whole of it - inset by half the rune's
width at each end, so the rune never hangs over the artwork. Clicking
anywhere on the groove jumps there; dragging the rune scrubs.

The travel is computed in one place, `geometry.seek_travel()`, and used
by the painting, the click handling and the drag handling alike, so
what you see and what you click can never disagree.

The inset is half the *rune's* width, and the layout's box for the
rune has to be the rune itself — the drawing has a little transparent
margin inside it, and a box drawn around that margin is half again
the size of the rune. It used to be, and the hourglass stopped a
rune's width short of the end of the slider: the song ran out and the
hourglass was still a little way short of the end.

The played part is drawn as a **slim bar down the middle** of the
groove, on the artwork's own track line. The groove in the artwork is
much taller than that line, and a slab of amber filling the whole
channel hides the jaw it is drawn on. The bar also **fades out at both
ends**, so it sits down into the groove instead of cutting across the
artwork.

The artwork bakes a filled bar and a skull marker into the jaw, and
both have to be taken out before the live bar can be drawn over them.
Erasing them piecemeal leaves the groove's texture inconsistent, so the
groove is **rebuilt from a clean column** of the artwork and laid across
the track.

Only the groove's **interior** is rebuilt, though. The slot's rims are
the artwork's own bronze and they curve with the jaw; laying a single
column's profile over the whole band straightened them into two lines
that cut across the sculpture and hid the teeth behind them. So the
interior — the hollow between the rims, which is all the baked bar and
the baked marker reach into — is rebuilt, and the rims are left exactly
as the artist drew them.

The one exception is the baked skull, which stands proud of the
hollow: its cranium is above the upper rim and its jaw below the lower
one, so its own stretch of the band is rebuilt in full.

The slider also leaves the jaw a **gap at both ends**. The artwork's
channel is a hollow in the bone and it reaches a little past the
slider on either side, so the groove begins where the artwork's own
baked bar began and ends short of the bone: the thumb at either end of
its travel stands clear of the jaw, and the slider reads as even
rather than jammed against the bone on one side and floating on the
other.

### The volume gauge

The lit arc on the dial is the `volume_scale` arc: a circle, a start
angle and a span. It is not a circle of its own choosing — it is the
circle the artwork's own fan of tick marks lies on, which the artwork
draws in the bone beside the dial.

That matters, because a gauge that is not on the artwork's scale does
not read as one. The arc used to have a centre and a radius of its
own, and it started 29° before the first tick — up in the shadow under
the brow, where the indicator was invisible. At low volume the level
simply disappeared into the jaw.

There are **nine** ticks, not seven. The two at the top left are
dimmer than the rest — they sit in the shadow — and they are easy to
miss when the gauge is calibrated by eye; a gauge fitted to the other
seven starts above the scale, on the bone, where there is nothing to
see. All nine fit one circle to within a pixel and a half, and the
gauge now runs from the first of them to the last, so the level walks
along the whole scale and lights the dim pair first.

### The teeth

Each tooth is a button, in full - not just the little symbol baked
into it. The play/pause tooth is the widest, because the pause symbol
sits in the middle of it; the stop tooth is nearly as wide, and the
previous and next teeth take their own teeth in full.

The pause symbol stays centred in its tooth.

The debug overlay draws the grown regions, so it always shows the area
that is actually clickable.

### Hit targets

At the smallest scale (75%) the artwork's glyphs shrink to about 14
logical pixels, which is a fiddly mouse target. Control regions are
therefore **grown to a 30-logical-pixel minimum** before they are hit
tested - but never into a neighbour, so the dial and the speaker glyph
beside it keep their artwork bounds. The debug overlay draws the grown
region, so it always shows the area that is actually clickable.

### The live artwork

Three things are baked into the artwork but have to be live, so they are
prepared once at load time by `oldskul/skull/artwork.py`:

* the **play/pause glyph** - the baked pause bars are erased by copying
  the clean tooth texture from alongside them, and a play triangle is
  drawn in their place
* the **seek bar** - the artwork bakes a filled bar *and* a skull
  marker into the jaw. The whole groove is rebuilt from one clean
  column of the artwork, so neither leaves a patch behind
* the **seek marker** - an hourglass rune, drawn from a bundled SVG at
  the playback position

Everything else is the artwork, untouched.

### The engraved runes

The crown carries the relic's initials and the jaw carries its name,
both cut into the metal as Elder Futhark letters:

* the crown's upper-right rune is **Dagaz** (`ᛞ`), beside the
  **Raidho** (`ᚱ`) engraved on the upper left - the reverse initials,
  RD
* the lower jaw spells the name in the Elder Futhark transliteration:
  **Othala, Laguz, Dagaz, Sowilo, Kaunan, Uruz, Laguz**
  (`ᛟᛚᛞᛊᚲᚢᛚ`) - O L D S K U L. This is a *transliteration* of the
  modern name, not a claim that the word is historic Old Norse.

**Both are baked into the artwork that ships, and nothing is cut at run
time.**

The jaw's letters are the donor's own engraving. The lower jaw was
replaced with the donor's - the bone that carries the teeth and the
seven teeth themselves - so that the letters arrive with the engraving
they were cut with: a heavy black cut with a bright rim along every
edge, which is what makes them read at the size the relic is drawn.

The crown's Dagaz is the donor's too. It was taken from the donor's
forehead and laid into the master's plate, matched to the master's tone
and blended into the master's metal. It is the same letter the master
carried, drawn heavier, so that it reads at a glance at the size the
player draws the relic. The patch it went into is bounded: nothing
else on the plate was touched - not the Raidho beside it, not the
musical note, not the knotwork, not the eyebrow.

### The artwork is frozen

`skull_base.png` is the authoritative production artwork, and it is
committed. A routine build never rebuilds it and never modifies it:
the file is packaged as it stands, and `scripts/build.ps1` takes its
SHA-256 before and after the build to make sure of it.

It can be rebuilt from its sources, when the artwork itself is being
revised:

```
.\.venv\Scripts\python.exe scripts\build_artwork.py             # a candidate
.\.venv\Scripts\python.exe scripts\build_artwork.py --install   # the artwork
```

Without `--install` the artwork is written to `build/artwork/`, outside
the source tree, so that no run of the script can change the artwork
that ships by accident. The build is deterministic: it produces the
same bytes every time.

The sources are kept beside it, as historical reference:

```
src/oldskul/skull/assets/skull_relic/source/
    skull_base_original.png                     the master's own artwork
    skull_base_jaw.png                          the artwork with the donor's jaw in it
    Bronze Rune Skull with Glowing Futhark Jaw.png   the donor
```

The letters are baked as masks rather than taken from a font at run
time, so the relic looks the same on a machine that has never seen
Elder Futhark:

```
.\.venv\Scripts\python.exe scripts\bake_skull_runes.py
```

The crown's R and D, and the jaw's word, as the player shows them:

![the crown's runes](images/runtime/runtime-relic-runes-crown.png)

![the jaw's runes](images/runtime/runtime-relic-runes-jaw.png)

A set of runes drawn by hand - the donor skull in `dist/` - was tried
against these, to see whether the donor's own drawings could be moved
into this artwork rather than baked into a mask. Seven of the eight
came across cleanly; the crown's Dagaz did not, because the donor
draws it at a lighter weight than the master engraves it. That work is
in [the rune transplant](rune-transplant.md).

The donor's drawings were then measured against these, and used for
what they can be trusted on - the shape and the weight of the letters
- while the engraving itself was cut natively, in this artwork's own
metal and light. The Othala, the Uruz and the crown's Dagaz were done
as a proof of concept; that work is in
[the rune restoration](rune-restoration-v3.md).

The last attempt stopped rebuilding the runes one at a time and took
the donor's lower jaw as a piece of artwork instead, so that the runes
arrive with the engraving they were cut with; and the crown's Dagaz
followed, from the donor's forehead. Both are approved, both are baked
into the artwork, and the studies and the integrations are in
[the jaw transplant](jaw-transplant.md) and
[the crown study](crown-dagaz.md).

---

## 6. The live tuning

Right-click the skull and choose **Options ▸ Awakened Relic** to open
the tuning controls, or press `Ctrl+J`. The dialog is not modal: the
skull keeps playing and repainting behind it, and every slider takes
effect at once, so what the user sees while dragging one is the real
rendering path.

`Ctrl+J` is a toggle: pressing it again closes the panel. The dialog
is only hidden, not destroyed, so the sliders keep their state and it
comes straight back.

The dialog is an ordinary window with a title bar, and it is the
player's own: the same palette as the rest of the interface, with a
**dark title bar** asked for from Windows itself — the native
attribute, so the frame, the buttons, the dragging and the snapping
are all exactly what they were. A system without the attribute is
left alone. The floating playlist window is treated the same way.

There is one slider per tunable parameter, and they are the *existing*
parameters — there is no second set of "user-facing" values mapped
onto them, so a slider and the thing it drives cannot disagree about
what the default is.

| Control | Parameter | Range | Default |
|---|---|---|---|
| Playback Darkening | `darkening` | 0 – 100% | 60% |
| Body Pulse Strength | `pulse` | 0 – 100% | 35% |
| Eye Emission Intensity | `emission` | 0 – 100% | 85% |
| Bronze Reflection Strength | `spill` | 0 – 300% | 200% |
| Eye Bloom / Radiance | `bloom` | 0 – 200% | 140% |
| Audio-Reactive Sensitivity | `sensitivity` | 0 – 100% | 75% |
| Nasal Cavity Glow | `nasal_glow` | 0 – 200% | 100% |
| Forward Pitch | `pitch` | 0 – 24° | 11.5° |
| Awakening Duration | `awaken_time` | 0.10 – 2.00 s | 0.85 s |

The defaults are the values the relic was tuned to by ear, against
real music. The **Reset** button puts them back — and it reads them
from the same place the renderer does, so the two cannot drift apart.

**Zero disables** each effect where that means anything: the bronze
stops darkening, the pulse holds a constant baseline, the letters go
back to unlit bronze, the reflection and the radiance stop, the
cavity goes out and the nose becomes a dark hole again, and the head
stops coming down.

The **pulse** is the relic's breath, and it is worth saying what it is
not: it is not a brightness control. The bronze is drawn between the
two ends of the breath — the darkest it goes and the brightest — and
the music says how far between them the bronze sits. Turning the
strength up makes the movement bigger and leaves the resting
brightness exactly where it was; turning it down makes the movement
smaller and does not dim the skull either. What the bronze *does*
follow is the music's own shape: the breath is the music's level
measured against the level it has been keeping over the last few
seconds, so the relic swells when the music rises above where it has
been and sinks back when it falls. On music that never changes there
is nothing to breathe with, which is the honest answer for a breath.

The **sensitivity** is the one that is not about what the relic looks
like but about how fast it follows: it sets how quickly the bronze
takes a beat up and how slowly it lets one go, and how much of the
music's movement it takes to fill the breath. At zero the relic does
not react to the music at all.

The **reflection** and the **radiance** are weak by nature — they are
light off metal and light in the air, not coloured panels — so the
lower half of their travel is subtle and the upper half is where they
show. The reflection lands on a narrow band of bronze beside the
socket rather than over the whole area.

The settings are kept in the settings file under
`skull_relic_options`, so they survive a restart. They are written
out shortly after a control stops moving, and again when the player
closes.

---

## 7. The eye text

The artwork carries no text of its own, so the interface draws it.

### In the O: the scrolling title

The track's title follows a curve through the O's socket, in a dark
**strip** laid across the eye. The strip reaches out past the socket's
pupil on both sides, so it reads as an eye-patch rather than as text
in a hole - and, because it is a strip and not a filled shape, the
upper part of the pupil is still visible above it.

The strip is built from the `marquee_left` arc: its lower edge is the
curve the title runs along, and its upper edge is the same curve
offset towards the curve's centre, so the band is the same width all
the way along. The title is clipped inside it, so the glyphs never
bleed onto the bronze.

The curve runs almost the width of the socket, so the band lies across
the eye rather than floating in the middle of it. Its ends reach to
within a few pixels of the socket's edges - close enough to touch the
bronze at the sides of the recess, but not so far that the band spills
onto the cheek or climbs into the brow.

The title slides in from the left edge of the strip and out again on
the right. It repeats, so a short title is followed by a gap and then
the title again.

The arc's span is **negative**. The layout measures angles clockwise
in the image's y-down space, so a negative span sweeps the other way
round the ellipse - which is what makes the title read left to right
along the bottom of the curve.

### In the S: the readouts

The S is a bright bronze letterform, so the readouts go in the black
pockets *around* it rather than on top of it:

| Zone | Shows | Where |
|---|---|---|
| `zone_right_time` | `1:47 / 4:27` | the horizontal slot between the S's arms |
| `zone_right_format` | `MP3 320k` | the cavity under the S's middle arm |
| `zone_right_stereo` | `STEREO` | the gap above the S's top arm |

These positions were measured against `skull_base.png`, not the
reference image: in the reference the S is a *dark* silhouette with
the text on it, while in the shipped artwork it is bronze. The
reference's text positions therefore do not transfer.

The text is sized in **source-image pixels**, so it scales with the
artwork at every preset scale. A readout that would not fit its zone
is shrunk, but never below the point where it stays legible.

### In the S: what used to be there

The S used to carry two visualisers of its own, and both have been
**retired**:

* the **spectrum**, drawn as a row of columns inside the letterform;
* the **channel meter**, two bars labelled L and R beside the letter.

They belonged to the era before the relic woke up. The eye's own light
now carries the music, and the two eyes show the two channels - so the
meter had nothing left to say that the face was not already saying.
The `zone_right_meter` region has gone from the layout with them, and
the rendering code is gone rather than merely hidden.

The analyser itself stays: it is what feeds the eyes.

### The eyes lighting up

Both sockets **glow with the music**. The light spills out of the
letterform - the O and the S - and is clipped to the socket's recess,
so it appears to come from *behind* the letter rather than being
painted on top of it. The letter itself is never washed over.

The level comes from the analyser as well: the loudness of the
stream, scaled through the same auto-gain as the bands, so it follows
the material rather than the recording's absolute loudness. The sockets
keep a faint ember when the music stops, so they do not look dead.

To see it without playing anything:

```
.\.venv\Scripts\python.exe scripts\capture_skull.py --spectrum --level 0.8
```

### The look

The reference's lettering is saturated amber on black, with a soft
halo. The artwork's own recesses are dark bronze rather than black, so
each readout gets a soft pool of darkness behind it - a radial
gradient, not a box - and the glyphs are drawn in amber over a halo of
a deeper orange.

The typeface is the closest Windows ships to the reference's squarish
technical face: Bahnschrift, falling back to Consolas.

### Where the data comes from

`Track` carries `channels` and `format` alongside the title, artist,
duration and bitrate, so the readouts are bound to the real track.
TinyTag supplies them for MP3 and FLAC; WAV is read with the standard
library.

---

## 8. How it is put together

| Module | Responsibility |
|---|---|
| `oldskul/skull/geometry.py` | parse and validate the layout; the one coordinate transformation; the seek thumb's travel |
| `oldskul/skull/assets.py` | load the artwork, the layout and the bundled SVG; build the silhouette, recess and letterform regions; the eyes' glow |
| `oldskul/skull/artwork.py` | prepare the artwork for live rendering: swap the play glyph, rebuild the seek groove |
| `oldskul/skull/awakened.py` | the relic's state and its tuning: `RelicOptions`, the awakening and its reversal |
| `oldskul/skull/options_dialog.py` | the live controls: a slider over each tunable option |
| `oldskul/skull/eyetext.py` | the live text: the eye-patch and its curved marquee, the readouts, the text metrics |
| `oldskul/skull/renderer.py` | layered painting: artwork, illumination, seek bar, volume gauge, feedback, overlay |
| `oldskul/skull/debug_overlay.py` | the developer overlay |
| `oldskul/skull/window.py` | the frameless window: dragging, scaling, controls, menu, playlist |

The window's hit area is the artwork's own silhouette, so the empty
parts of the canvas do not swallow clicks. The playlist is a separate
floating window (`PlaylistWindow` in `oldskul/ui/playlist_window.py`)
that hosts the existing `PlaylistView` and binds the existing
`Playlist` — the list is not rebuilt.

---

## 9. What is not in this milestone

Nothing is outstanding on the Skull Relic interface itself. The
**audio-reactive illumination** is here: the sockets glow from behind
with the music, and each eye follows its own channel while the nasal
cavity is lit by the two of them, down the sinuses.

The S's own spectrum and its channel meter have been retired — see
"In the S: what used to be there" above.

One thing is not carried across from the reference, because the shipped
artwork cannot hold it: the reference's **readouts sit on the dark S
itself**, while in this artwork the S is bronze, so they sit on its
arms with a pool of darkness behind them.

See `docs/skins.md` for the theme system, which is a different thing.
