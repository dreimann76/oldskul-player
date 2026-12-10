# Awakened Relic

Implementation map and plan for the Awakened Relic visual system, as
specified in *OldSkul Player — Awakened Relic Implementation
Specification* v1.0 (2026-10-30).

The spec's art authorities: `skull_base.png` is the clean operational
artwork, `skull_reference.png` expresses the intended eye and text
geometry, and the current screenshot is the baseline for the dormant
appearance.

---

## M0 — Inspection

### 1. The relevant files and classes

**Rendering**

| Module | Class | Responsibility |
|---|---|---|
| `skull/window.py` | `SkullPlayerWindow` | The frameless, translucent window. Owns the 40 ms tick, the `AudioAnalyzer`, the engine wiring, the context menu, and the paint order. |
| `skull/renderer.py` | `SkullRenderer` | All painting: `paint_base`, `paint_illumination`, `paint_spectrum`, `paint_glow`, `paint_seek`, `paint_volume`, `paint_glyph_off`, `paint_region_outline`. Caches the scaled artwork, and the letterform, recess and glyph regions. |
| `skull/artwork.py` | `SkullArtwork` | The prepared artwork: `playing(muted)` and `paused(muted)` variants, the rebuilt jaw groove, the play glyph, the erased mute waves. |
| `skull/assets.py` | — | Loaders: the artwork, the layout, the eye letterforms and recesses, the eyes' glow, `silhouette_region`, the bundled SVG. |
| `skull/geometry.py` | `SkullGeometry` | Parses and validates the layout. `region_at(sx, sy, scale)` is the **only** hit test. `expanded_region` grows controls to a 30-logical-pixel minimum. |
| `skull/eyetext.py` | — | The title strip and marquee, the readouts, the channel meter. |
| `skull/debug_overlay.py` | `SkullDebugOverlay` | The developer overlay, used to verify masks and hit regions. |
| `skull/assets/skull_relic/skull_layout.json` | — | The authoritative geometry for every region. |
| `scripts/derive_skull_assets.py` | — | Derives masks from the artwork. The pattern to extend for the new masks. |

**Audio**

| Module | Class | Responsibility |
|---|---|---|
| `audio/analyzer.py` | `AudioAnalyzer` | Taps the **decoded** PCM. `spectrum_changed(list[32])`, `level_changed(float)`, `channel_levels_changed(list)`. 33 ms analysis timer, auto-gain, noise gate, synthesised fallback. `pcm_to_mono`, `pcm_channel_rms`. |
| `audio/fft.py` | — | A pure-Python 1024-point FFT (86 lines). |
| `audio/player.py` | `AudioEngine` | `state_changed("playing"/"paused"/"stopped")`, `track_changed`, `position_changed`, `duration_changed`, `error_occurred`, `playlist_exhausted`. |

**Application**

| Module | Class | Responsibility |
|---|---|---|
| `app.py` | `PresentationHost` | Owns the visible window and swaps between the classic and skull presentations. `restore_session()` puts the last session back. |
| `settings/manager.py` | `Settings`, `SettingsManager` | A versioned, JSON-serialised settings dataclass (schema 2). |
| `ui/main_window.py` | `MainWindow` | The conventional window: **File / View / Playback / Help** menus. The View menu holds the theme picker and the skull switch. |
| `ui/widgets/spectrum_visualizer.py` | `SpectrumVisualizer` | The classic player's spectrum widget — the other consumer of the analyser. |

### 2. How the audio data is obtained

The analyser taps the player's **decoded** stream through a
`QAudioBufferOutput`, so everything it reports is real audio, not a
synthesised pattern (the synthesised fallback only runs when the Qt
build cannot deliver buffers).

* **Amplitude.** `level_changed(float)` carries the window's RMS,
  scaled in decibels through the same auto-gain as the bands, so it
  follows the material rather than the recording's absolute level.
  It is noise-gated and falls to zero on silence.
* **Stereo — available.** `pcm_channel_rms()` reads the interleaved
  buffer *per channel*, so genuine left and right levels exist
  whenever the source is stereo. A mono source yields a single level,
  which is reported honestly rather than faked apart.
* **Spectrum — combined only.** `pcm_to_mono()` downmixes before the
  FFT, so `spectrum_changed` is derived from the mono sum. Per-eye
  *spectral balance* therefore needs **two** FFTs, one per channel.
  That is the main change the analyser needs.

**Cost.** The FFT is pure Python. One 1024-point transform at 30 Hz
already costs a few milliseconds; two of them doubles that. The
mitigation is to run the per-eye spectra at a lower rate and with a
smaller window than the classic visualizer's, which keeps its existing
behaviour untouched.

### 3. Can the pose and lighting share the geometry and the hit tests?

**Yes — and they need no geometry change at all.** The chosen pose
technique (Option 2, a perceptual forward tilt built from layered
visual treatment) deliberately avoids a 2D rotation or a warp, so:

* the layout file stays the single source of truth;
* `region_at()` remains the only hit test, and the pointer mapping is
  untouched;
* the window's silhouette mask, the debug overlay, the text zones and
  the tooth targets are all unaffected.

Masks are anchored in source-image coordinates and scaled through the
same `_art_scale()` that every other consumer already uses, so the new
light and shadow masks line up with the art at every preset scale.

If a restrained perspective assist is prototyped later, it would have
to be applied to the pointer mapping as well — so it is only worth
adopting if it clearly earns its place, and only after the purely
shaded illusion has been tried.

### 4. Proposed deviations

1. **The nasal cavity.** The artwork's nose is a bronze inverted
   triangle, not an open cavity — there is no dark recess to light.
   It will be lit as a *soft emissive core behind the nasal
   aperture*, a warm glow showing through the opening, rather than
   inventing a cavity that is not there. To be judged at M2.
2. **Per-eye spectra at a lower rate.** Two FFTs, but on a smaller
   window and at about half the classic visualizer's rate. The eye
   colours change slowly enough that it is not noticeable, and the
   classic visualizer keeps its current behaviour.
3. **The rune engravings are pixels, not vectors.** They are cut into
   `skull_base.png`. The edit will be done by a script, on a **copy**,
   with the original left untouched and the result shipped as a
   separate asset — the non-destructive path the spec asks for. The
   Futhark forms will be drawn as hand-built vector silhouettes rather
   than relying on a platform font, so there are no missing-glyph
   boxes.
4. **Where the options live.** The skull window has no menu bar, so
   the settings will be in the conventional window's **Options** menu
   *and* in the skull's right-click menu, so they can be changed while
   the skull is up.
5. **Percentages are floats.** The spec's percentages are stored as
   0.0–1.0 floats with the given defaults; the mapping to physical
   units is calibrated visually, not asserted.

### 5. Phased plan

| Milestone | What | Gate |
|---|---|---|
| **M0** | This map, plus baseline screenshots of the dormant state. | Report reviewed. |
| **M1** | The awakening state machine: a single 0–1 `awakened` value driving a darkening grade and a brow/recess shadow treatment. No geometry warp. | Dormant vs awakened side by side; visibly heavier brow, no broken clicks, transparency intact. |
| **M2** | Mask assets derived from the artwork — brow undersides, socket walls, nasal aperture, cheek facets — with emissive cores, occlusion and cast shadows. | The bronze reacts to light and keeps its shadows; nothing washes out. |
| **M3** | Per-eye audio: real L/R amplitude and spectral balance driving the eyes and the nose. The S's L/R meter and spectrum are retired, keeping the timer and metadata. | L-only, R-only and mono material behave correctly and honestly. |
| **M4** | Playback orchestration: play, pause, resume, next, stop, natural end, with interruption handling and the ~850 ms awakening. | Pause holds the posture; next does not re-nod; stop reverses smoothly. |
| **M5** | The Options UI and persistence, the repeat "1" badge, the ᛞ and `ᛟᛚᛞᛊᚲᚢᛚ` engravings, QA and packaging. | Settings survive a restart; nothing else regresses. |

### How the light works

Each emitter does three things, and all of them are anchored to the
artwork rather than invented:

* **The letter.** The letterform itself — the O's ring, the S's
  strokes — is the light leaving, and it is painted in the colours of
  the spectrum. A conical gradient carries the colours round the
  socket in a single fill, so the letter can show a dozen of them at
  once without a pixel of it being painted by hand. The bronze's own
  texture shows through underneath.
* **The fill.** A soft light behind the letter, falling on the recess
  around it. It is deliberately a minority of the light, so that the
  hollow the letter sits in keeps its depth instead of filling in.
  It is laid down *before* the letter, and it is one colour — the
  light of the spectrum as a whole — so that the hollow reads as a
  glow and the letter reads as the spectrum.
* **The spill.** The same light, falling on the bronze around the
  socket, added rather than painted over. It falls through a **field**
  that says how much of it reaches each part of the region: how far
  away the place is, how much of it the bronze there catches — taken
  from the artwork's own luminance, so the light follows the artist's
  shading instead of being painted over it — and whether the brow's
  crease is in the way.

On top of those there is the **scattered light**: the emission itself,
blurred wide, so it takes the shape of the letterform it came from
rather than being a circle drawn over the socket. It is clipped below
the brow's crease, so it cannot cross the shadow the brow casts.

**The light carries the local colour of the spectrum.** The letter,
the scattered light and the spill are all filled with the same
conical gradient, so the bronze under the bass end of the letter
takes the bass's crimson and the bronze under the treble end takes
the treble's cyan. A bass-heavy recording lights the lower-left of
the socket red and leaves the rest dark; a treble-heavy one lights
the right of it blue.

### What the light was doing wrong

The runtime was investigated against the offline study, and the two
were not doing the same thing. Three things had gone wrong, and all
three showed up as pink:

* **The colour was an average of the whole ramp.** The spill, the
  fill and the scattered light all took one colour — the mean of the
  spectrum, weighted by each band's level. But a *level* is not a
  loudness: the analyser folds its bands onto a scale of 0..1 across
  sixty decibels, so a band fifteen decibels down still reads as
  three quarters of full scale. Twenty quiet bands outvoted the loud
  bass band, and the average landed in the middle of the ramp — which
  is violet. A bass-heavy recording came out **rgb(175,74,139)**:
  pink.
* **The bands were read as levels rather than as decibels.** What the
  eye shows is supposed to be the music, so the decibels are now
  recovered from the analyser's scale before the light is put out. A
  band fifteen decibels down now puts out about a quarter of the
  light instead of three quarters of it.
* **The spill was a flat wash with a hard edge.** It was clipped to
  the bronze brighter than a threshold, so the patch of light had a
  cut edge and one flat colour — which reads as paint laid on the
  bronze rather than as light falling on it. The field replaced the
  clip: the light now fades into the shadow, and the bronze's own
  texture comes through it.

The mixing is now weighted by the level raised to a power, so that
the loudest bands decide the colour and the quiet ones only colour it
slightly. That is what takes the bass from a rose to a scarlet.

### The palette

The spectrum is not a sweep of the colour wheel. It is a deliberate
ramp, held in `skull/spectrum.py`:

| | at rest | when loud | at |
|---|---|---|---|
| deep crimson | `#8C0010` | `#B00016` | 30 Hz |
| crimson | `#B00016` | `#EB1820` | 90 Hz |
| scarlet | `#C40A22` | `#EB3036` | 190 Hz |
| deep rose | `#6E0826` | `#9C1442` | 330 Hz |
| violet | `#8137D9` | `#B478FF` | 560 Hz |
| electric blue | `#365CEB` | `#7896FF` | 1.5 kHz |
| cyan | `#16CDE5` | `#63E6F2` | 4 kHz |
| teal | `#1296A8` | `#3CBCCB` | 16 kHz |

**Where the stops sit is as much a part of the palette as what they
are.** The bands are spread logarithmically from 30 Hz to 16 kHz, so a
stop placed evenly along the band index lands at a frequency nobody
chose: the cyan would come out at 9 kHz, where an ordinary recording
carries almost nothing, and the 400 Hz to 2 kHz — where a recording
carries most of its energy — would be left in the middle of a
red-to-violet interpolation. The stops are therefore placed **by
frequency**: crimson at the bass, violet across the midrange where
the music's body is, and the cool colours from 1.5 kHz up, where
there is enough of them to be seen.

The rose that bridges the reds to the violet is **deep**. A bright
rose there is what turns every passage's midrange into magenta,
because the interpolation from a pink to a violet passes through the
magentas.

The yellows and the greens are not in it at all, because on bronze
they read as lime paint rather than as light. Amber is at the bottom
of the range, so it only shows when the bass is loud.

The palette was re-placed and the emission's floor raised after an
investigation into why the eyes read as crimson and magenta rather
than as the width of the ramp. The measurements, the before and
after, and the trade-offs are in `docs/spectrum-visibility.md`.

**The amplitudes decide what is seen.** A band that is quiet is cut
back hard, so it fades out of the picture rather than sitting there at
a fixed dimness — what the eye shows is the music and not a permanent
rainbow. The cut is made in decibels, because that is what the
analyser hands over: its bands are linear in decibels across a
sixty-decibel window, and reading them as levels made every quiet
band look loud.

**A loud band is brighter, not just stronger.** Each stop in the ramp
has a colour at rest and a colour when the band is loud, so a deep
crimson at full volume is scarlet — emissive — rather than a dark red
that reads as paint.

The two eyes are separate emitters. The nasal cavity is not an
emitter at all: it is a hole in the middle of the face, and it is lit
by the light that comes down the sinuses from the two eyes, so it
moves with the music and not a moment behind them.

Two shadows do the perceptual work of the forward pitch: the **brow's
cast shadow**, falling from the brow's own crease — traced from the
artwork, column by column, so that it follows the brow's curve
instead of cutting a straight line across the socket — and a general
deepening of the socket towards the top. Together they make the eye
look like it is glaring from under a heavy brow.

## The forward pitch

The pitch is the head's movement: the brow coming down over the
sockets, and the skull glaring from underneath it.

**There was no pitch in the player.** The `tilt` preference drives the
brow's shadow and nothing else — the awakening was a cross-fade of
the bronze darkening, the shadow deepening and the light coming on.
The perspective that the offline study used was never brought across;
it existed only in `scripts/prototype_awakening.py`.

The pitch is now a real part of the renderer, in `skull/pitch.py`, and
it is the **neck-pivot hybrid** — candidate D of the
[forward-pitch study](forward-pitch.md). Three things make it read as
a head coming down rather than as a picture being squashed:

* **The head turns on the neck**, not on the line of the eyes. A head
  nods about the joint under it; turning the picture about the eyes
  instead pulls the whole lower face up and makes the skull look
  smaller.
* **The brow stands proud of the face.** In this artwork the brow's
  ridge is only a few pixels above the socket, so nothing but depth
  can bring the brow over the eye. The ridge is modelled as a smooth
  relief, which the map turns with the rest of the surface.
* **The camera stands far back** — thirty-two picture widths — so the
  perspective is a suggestion and the picture's corners are not thrown
  about. A close camera magnifies the skull as it comes towards the
  viewer, and the fit that keeps it in the frame then shrinks it.

The picture is drawn in **bands**, each with its own affine transform
taken from the exact perspective at that band's height, so that the
bands tile without a seam and the bronze's texture stays crisp — Qt
draws an affine transform exactly and quickly.

Three things have to follow the pitch, and all three do:

* **The picture.** The whole skull is drawn flat and then warped, so
  the light, the text and the controls all go with it — they are all
  part of the same surface.
* **The hit tests.** The pointer's position is taken back through the
  map before the layout is asked what is under it, so a click lands
  on the control the user aimed at.
* **The hit area.** The window's mask is the artwork's silhouette,
  and the silhouette is warped with the picture, band by band.

### What it does, measured

Both maps, at twelve degrees, measured the same way on the same
picture:

| | the shipped map | the neck-pivot map |
|---|---|---|
| the brow, against the eye | +0.4 px | **+6.4 px** |
| the chin | −18.6 px | **−7.6 px** |
| the face drifting up the frame | +7.7 px | **0.0 px** |
| how much the skull shrinks | 1.28 % | **0.73 %** |
| the jaw's width | −3.9 % | **−0.6 %** |
| the whole image moving down | +10.3 px | **+1.4 px** |

The shipped map turned about the eyes, so everything below them was
pulled up and the skull came out smaller; the brow barely moved, so
the eye stayed an open hole. The neck-pivot map leaves the face where
it was and brings the brow down over the socket.

The third row is the one that was hardest to get right. The face is
foreshortened when the head comes down, so the picture is shorter
once it has moved, and the fit that keeps it in the frame would
otherwise bring the face up with it. The drop that cancels this is
worked out from the map itself, so it holds at every angle and not
only at the one that was measured.

### The two clocks

The light and the head have their own clocks. The **light** wakes in
about 0.85 s (`AWAKEN_TIME` — the Awakening Duration slider); the
**head** takes about 0.95 s (`PITCH_TIME`). The head starts moving
when the relic wakes and is still settling when the light has
finished, and it comes back up on the same slow clock as the relic
goes to sleep.

The margin between the two clocks is small — a tenth of a second — so
the awakening now reads as one movement rather than as a light coming
up and then a head settling after it. The head's clock is the one to
lengthen if that sequence is to open up again.

Both blends move at a constant rate and the easing is applied to the
whole movement, so an interruption — a stop half way through the
awakening — reverses from wherever it had got to rather than
restarting.

### The brow's shadow

The shadow under the brow is the artwork's own: it is traced from the
brow's crease, column by column, and laid down with an opacity that
deepens as the head comes down. It is not a bar, and nothing is
coloured onto the brow's outside. The **Hooding** preference is how
much of that shadow is drawn at all, and it defaults to 0.55.

### The cost

A pitched frame costs about **0.9 ms** more than an unpitched one
(5.6 ms against 4.6 ms, with the music's light on it). While the head
is *moving*, the map is worked out again for every half-degree it
passes through — it is built from the perspective model rather than
from a single affine transform — which adds about 0.7 ms a frame, and
the window's hit area is rebuilt with it. The whole movement costs
about 7.9 ms a frame, inside the 16.6 ms that a frame at sixty frames
a second allows. Once the head has settled, the map and the hit area
are kept and the cost is the same as it was.

The pitch is **on by default** at 12° (`RelicOptions.pitch`), and the
Forward Pitch preference takes it from 0° to 24°. At 0° the geometric
effect is off and the picture is drawn as it is.

---

## Notes on the spec's state table

* **Playback transport state is the source of truth**, not button
  clicks. The skull window already follows `AudioEngine.state_changed`
  and `track_changed`, so the awakening is driven from those.
* **Pause holds the awakened posture** as a waiting state, with the
  reactive light settling to a residual glow rather than freezing on
  stale samples.
* **Stop reverses** the awakening smoothly and interruptibly: the
  transition is driven from the current interpolated value, so a
  stop during the awakening reverses from wherever it got to.
* A **natural end with no next track** reverts to dormant; an
  automatic next track stays awakened with no re-nod.

## Existing right-eye effects to retire (M3) — done

* the animated **L/R meter** in the S (`zone_right_meter`), and
* the **spectrum** drawn into the S's letterform.

Their rendering has stopped, not merely been hidden: the renderer's
`paint_spectrum`, the eye-text module's `draw_channel_meter` and the
window's `_paint_channel_meter` are all gone, and the
`zone_right_meter` region has gone from the layout with them. The
analyser itself stays — it powers the illumination. The S keeps its
job as the timer, format and bitrate readout, and the O keeps the
curved title marquee.

## Performance

The M2 lighting was measured against the pre-M1 code and turned out
to be very expensive: the emitter cache was keyed on the *colour*, so
every colour the spectrum passed through rebuilt and kept a copy of
the letterform, and the masks were the size of the whole artwork.
That cost 22.8 ms a frame and about 1.5 GB over 200 frames.

The lighting now costs about 1.4 ms a frame with a flat memory
profile. The emitter is a colourless shape, built once per eye and
scale and cached; the colour is applied to it in a buffer that is
reused. The spill and the socket shadows are baked into images of
their own and laid down with an opacity, rather than filling a
gradient through a clip region of a couple of thousand rectangles on
every frame.

`scripts/profile_skull.py` measures the frame cost layer by layer,
and `scripts/bench_skull.py` measures what the process actually costs
while it sits in its event loop.

The spectral lighting costs about 2.7 ms a frame, against 1.4 ms for
the flat colour it replaced. Most of the difference is the spectrum
itself: the conical gradient is rebuilt every frame, because the
colours it carries change with the music, and the palette is worked in
plain integers rather than in `QColor` to keep that down. The soft
layers — the fill, the scattered light and the spill — are worked at
a fifth of the window's resolution and scaled back up, because a
conical gradient is expensive to work out and those layers are soft
enough for it not to show. The memory profile is unchanged — nothing
is cached per colour, and nothing grows between frames.

The brow's crease is traced from the artwork when the skull is first
drawn and then kept, so it costs nothing per frame. The light's field
is built once, in the artwork's own pixels, and scaled to the window
when it is used: twelve milliseconds per eye, once.

A later cleanup pass took the awakened frame from 9.5 ms to 7.4 ms and
the redraws from forty a second to twenty, and fixed the pale rim
around the awakened silhouette and the colour of a bass-heavy
passage. See `docs/cleanup-pass.md`.

The light itself was then refined: the emission, the reflection and the
bloom are three separate things now, the red family is deep enough to
read as crimson rather than as pink, the eye's colour follows the music
instead of a hue sweep painted across the letter, and the bronze pulses
with the music's own energy. See `docs/lighting-refinement.md`.

The brow's shadow was then made reversible, and the light that was
reaching under it was traced to the socket's fill rather than to the
reflection or the emission. The shadow was standing in for a pose that
the pitch now provides properly, so it, the fill's reach and the
emission's share and floor are all adjustable - at their old values,
until the corrected appearance is chosen. See `docs/brow-lighting.md`.


The light was then put on the right surfaces. The letterform - the one
surface that emits - had the brow in it, because the socket's ellipse
reaches up into the brow, so the brow's own lit ridge was being painted
as if it were part of the letter. That was the mauve patch; the drawn
brow shadow was covering it, and was the black bar. The brow is now
taken off the emitting surface, the light is kept out of the brow's
own mass by a shadow traced from the artwork, and the drawn shadow is
retired. See `docs/physical-lighting.md`.

The letter then stopped being one colour. It carries the spectrum's
own colours now - each part of it stands for a band, and it is that
band's colour and that band's energy that decide what it looks like -
and the light that lands on the bronze around it carries the same
colours, so the bronze under the bass end of the letter is crimson
because the letter's bass end is. See `docs/spectrum-letterform.md`.

The nasal cavity then stopped being a light of its own. It is a hole
in the middle of the face between the two eye chambers, and it is lit
by what comes down the sinuses from the eyes: the O's light down the
left passage and the S's down the right, so the two channels keep
their own sides of the cavity and meet in the middle. See
`docs/nasal-lighting.md`.
