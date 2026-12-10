# The brow's shadow, and the light that was reaching under it

Three things were wrong with the awakened relic's eyes: a hard black
bar under each brow, a broad mauve patch in the socket's upper
corners, and a crimson that came out diluted.

All three come from the same place. The brow's shadow was a *lighting*
change standing in for a *pose*, and the pose arrived: the skull now
pitches forward 12°, and the brow genuinely comes down over the eye.
The old shadow was still there as well, and the two together made a
bar.

**Nothing has changed in the default appearance.** Every knob this
pass adds is at the value it had before, and the picture the player
shows is byte for byte the picture it showed. The corrected look is
beside it in the comparison below, waiting to be chosen.

Every number here was measured on the running renderer.
`scripts/capture_brow.py` renders the real window through the real
paint path, writes the pictures, and prints the measurements.

---

## 1. The B-style brow shadow

It is `SkullRenderer.paint_socket_depth`, built by `_build_depth_layer`.
It was one of the three treatments compared in the pitch experiments,
and `docs/forward-pitch.md` records both its strengths and its
artefacts:

> **What it does well.** It is the strongest glare of the three, and it
> is the only one that reaches the eye directly. At 15° the socket is
> genuinely hooded — the eye reads as glaring out from under the brow
> rather than sitting in an open hole.

> Two artefacts appear as the angle climbs. The shadow's upper boundary
> is a straight line across the brow's underside, because the gradient
> starts at the brow's lower edge — at 20° that line is visible as a
> hard edge rather than as an overhang.

The shadow is two gradients. The first falls from the brow's traced
crease down into the socket, at a peak alpha of 190/255 of a warm dark
(`rgb(20, 11, 5)`), reaching half the socket's height. The second
deepens the socket as a whole towards its top.

The crease is traced column by column from the artwork, so the shadow
follows the brow's curve — but the *gradient* starts at the brow's
lower edge, and at 12° that edge is close enough to straight for the
shadow to read as a plank laid across the socket rather than as an
overhang. The pitch's own note puts it at 20°; at 12° the same line is
there, it is just narrower.

So the shadow is now a knob: `RelicOptions.hooding`. At one it is what
it has always been; at zero the brow's shadow is the artwork's own and
nothing is added. The artwork already shades the underside of its own
brow — that is where the overhang comes from now — and the pitch
brings the brow forward over the eye for real.

**Turning it off is not enough on its own**, and that is the second
half of the story. With the shadow gone, the light that had been
stopped at the brow floods the socket's upper region, and the patch
the shadow was hiding is revealed in full.

## 2. What was lighting the brow

The socket's hollow is lit by three things, and each was measured by
taking it away and looking at the strip of socket that sits under the
brow (the top 28% of the socket's own box, 4389 pixels).

| | pixels lit under the brow | the bronze's share of the letter's green |
|---|---|---|
| everything on | 2253 | 24% |
| the shadow off | 2658 | 27% |
| the shadow off, the fill off | 2357 | |
| the shadow off, the bloom off | 2553 | |
| the shadow off, the reflection off | 2655 | |
| the shadow off, the emission off | 2658 | |

Read that carefully, because it says something unexpected:

* **the emission** contributes **nothing** to the strip under the brow.
  It is clipped to the letterform, so it cannot reach the bronze at
  all. The letter glowing was never the problem.
* **the reflection** contributes almost nothing either — three pixels.
  The field it falls through already knows about the brow's crease,
  and the light that bounces off the bronze does not go back under the
  overhang.
* **the fill** is the largest single contributor, and **the bloom** is
  second. The fill is the light arriving in the socket: a radial
  falloff centred on the socket, clipped to the recess, whose radius
  was the socket's own size. So it reached the socket's rim, and the
  rim is where the brow's bevel is.

That bevel is the point. The bronze around the socket is not flat: the
brow's own bevel is a **bright highlight** in the artwork, and a wash
of the eye's colour that reaches it turns that highlight into a broad
coloured surface. The brow stops occluding the light and becomes the
thing the light is painted on.

So the fill is now a knob as well — `RelicOptions.socket_fill` — and it
is the *reach* of the falloff, as a fraction of the socket's own size.
At one it reaches the socket's rim, as it always has. Pulled back, the
light dies out inside the hollow and the bevel keeps its own light.

This is the opposite of the fix the failure invites. Painting a dark
mask over the patch would put the black bar back; the brow's *own*
shadow is already there, and the artwork's own bevel is already the
brightest thing on the brow. What is wanted is for the light to stop
before it gets there, not for something to be drawn over the top of it.

## 3. The crimson

The letterform's own colour is the emissive layer, and it is laid
*over* the bronze rather than added to it, because the metal under it
is bright: added, the colour would simply clip against the metal's own
brightness and never show.

What is left of the bronze shows through as a **warmth** — a green in
the letter that the light itself does not have. So the bronze's share
of the letter's green is the measure of how diluted the crimson is.
The letter's green when the relic is asleep is 124.

| | the letter's colour | the bronze keeps |
|---|---|---|
| A — the current appearance | rgb(129, 34, 20) | 24% |
| B — the shadow off | rgb(135, 38, 22) | 27% |
| C — the corrected look | rgb(139, 28, 22) | **20%** |

Two knobs move it, and both are the relic's own:

* `RelicOptions.emission` — how much of the letterform's own bronze
  the light replaces. It is 0.86 now. The light that leaves a
  letterform is *light*, not a tint: it is not the bronze showing
  through a coloured film, it is the colour itself coming out of the
  metal. So the share can be high, and the bronze that shows through
  is the bevel and the grain of the letter, which is what keeps it
  from looking like a sticker.
* `RelicOptions.emission_floor` — how much of the light a quiet band
  still puts out. The light in a socket reaches the whole letter, not
  only the parts of it that happen to be playing, so the quiet bands
  keep a floor of it. Without a floor, a band that is not playing fades
  out and the letter shows its own bronze there — and bronze is warm
  and bright, so a crimson laid over it reads as orange rather than as
  crimson. The floor is 0.45 now.

Raising the share to 0.97 and the floor to 0.80 takes the bronze's
share from 24% to 20% and the letter's colour from rgb(129, 34, 20) to
rgb(139, 28, 22): less green, and so a purer crimson. The floor does
not flatten the letter — it is the *spectrum's* levels that are in the
emission's alpha, so the letter is still brighter where the music is
louder.

The reflected light stays well behind the emissive source: the
reflection's peak is 52/255 and the emission's share is 0.86, so the
bronze catches about a quarter of what the letter gives out.

## 4. The comparison

![the comparison](images/lighting/brow-comparison.png)

* **A** — the current appearance. The brow's shadow is a bar, and the
  mauve wedge under it is the shadow and the crimson fighting.
* **B** — the same, without the shadow. The bar is gone, and the light
  that the bar was stopping floods the socket's upper region.
* **C** — no shadow, the light kept inside the hollow, and the
  emission saturated.

![A](images/lighting/brow-A-right.png)
![B](images/lighting/brow-B-right.png)
![C](images/lighting/brow-C-right.png)

## 5. What is in the code

* `RelicOptions.hooding` — the B-style brow shadow, 1.0 now.
* `RelicOptions.emission` — the emissive layer's share, 0.86 now.
* `RelicOptions.emission_floor` — the quiet bands' floor, 0.45 now.
* `RelicOptions.socket_fill` — the fill's reach, 1.0 now.

All four are passed down through `paint_relic_light` to
`_paint_eye_light`, and the renderer's own constants
(`EMISSION_SHARE`, `EMISSION_FLOOR`, `SOCKET_FILL_REACH`) are the
defaults they fall back to. The socket's fill is a falloff whose
radius is the reach: at one it reaches the socket's rim, and the
artwork's own shadow does the rest.

The pitch is untouched at 12°, the runes are untouched, the pulse and
the stereo analysis are untouched, and nothing new is cached.

## 6. The performance

Nothing new is allocated per frame: the fill's falloff was already
being built per frame, and a radius is not an allocation. The change
is three numbers being passed along.

| | ms for the whole light |
|---|---|
| before this pass | 2.677 |
| after this pass | 2.743 |

**+2.5%**, which is inside the noise of this machine — the same two
versions measured alternately, best of three each.

**508 tests pass** (six added, for the shadow, the fill's reach, the
emission's share and the floor).

```
.\.venv\Scripts\python.exe scripts\capture_brow.py
.\.venv\Scripts\python.exe scripts\profile_light.py
.\.venv\Scripts\python.exe -m pytest tests\ -q
```
