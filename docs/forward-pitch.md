# Forward pitch — an offline study

How to make the skull appear to lower its head and glare from under a
heavier brow, without touching the player.

This is a set of **static experiments**, not an implementation. Nothing
here is wired into the renderer, the playback engine or the hit tests.
The images are the evidence; this document is the reading of them.

## The images

| | |
|---|---|
| `docs/images/pitch/pitch-comparison.png` | the three techniques at 5°, 10°, 15° and 20°, with the original for comparison |
| `docs/images/pitch/pitch-detail.png` | the same set, magnified on the left socket, where the pitch has to read |

Regenerate them with:

```
.\.venv\Scripts\python.exe scripts\prototype_pitch.py
```

The script writes one PNG per cell as well as the two sheets. Those
per-cell files are intermediates and are not kept in the repository.

## The question

The relic is meant to *lower its head* — roughly 5–7° in the original
brief — and glare outward from under a more prominent brow. Those are
two different things:

* a **pose**, which is geometry, and
* a **glare**, which is light.

A flat illustration cannot really be tilted, so the pose has to be
faked, and the way it is faked decides everything else. The three
techniques below fake it in three different ways.

---

## A — a perspective-assisted pitch

**The method.** The artwork is treated as a surface with relief — the
face is convex, the brow stands proud of it, the sockets are hollows
in it — and that surface is tilted about a horizontal axis and viewed
from the front. The result is resampled through the warp.

The relief is what makes this work at all. A flat plate tilted six
degrees is a geometric change of about one percent, which is
invisible. The skull is not a flat plate: its brow is roughly sixty
millimetres proud of its cheekbones, and when the head tips forward
that difference becomes visible as the brow looming over the eye.

**What it does well.** It is the only technique that changes the
*silhouette*. The whole skull shifts and leans, and the O and S, the
engravings, the rune band and the teeth all stay exactly where the
artist put them. Nothing is re-shaded, so the bronze's own lighting
survives untouched — which matters, because the artwork's lighting is
one of its best features.

**What it does badly.** The resampling softens the bronze. The
texture that carries the skull's metal is the first thing to go, and
by 20° the whole form has lost some of its bite. There is also no
new shading to go with the new pose: the skull tilts, but the light
still falls exactly as it did, so the movement reads as a picture
being distorted rather than as a head being turned.

**The measurements.** The script reports how far the geometry actually
moves at each angle, which is the honest measure of the cost:

| Angle | Largest displacement | As a share of the width |
|---|---|---|
| 5° | 9.9 px | 1.9 % |
| 10° | 20.2 px | 3.9 % |
| 15° | 31.1 px | 6.0 % |
| 20° | 42.6 px | 8.2 % |

**Where it starts to go wrong.** At 15° it is still clean. At 20°
the softness is noticeable across the whole cranium, and the skull
reads as slightly rubbery. **The threshold is about 20°.**

---

## B — a brow and socket treatment

**The method.** Nothing moves. The brow's lower edge is given a deeper
cast shadow that reaches further into the socket, the socket is
deepened towards the top, and a lid shadow is laid across the upper
part of the pupil. The shadows are warm-dark rather than black,
because shadow on bronze keeps a little of the light bouncing inside
it; a grey wash reads as dirt, a warm dark reads as shadow.

**What it does well.** It is the strongest glare of the three, and it
is the only one that reaches the eye directly. At 15° the socket is
genuinely hooded — the eye reads as glaring out from under the brow
rather than sitting in an open hole. The bronze's texture is
completely preserved, and nothing about the skull's structure, the
lettering or the controls changes.

**What it does badly.** It is a *lighting* change, not a pose. On its
own the skull is still standing bolt upright; it merely looks
threatening. And the shadow is anchored to the brow's position, so it
cannot by itself suggest that the brow has come forward.

Two artefacts appear as the angle climbs. The shadow's upper boundary
is a straight line across the brow's underside, because the gradient
starts at the brow's lower edge — at 20° that line is visible as a
hard edge rather than as an overhang. And the socket's interior
progressively loses its detail: at 20° the O's upper ring is close to
being swallowed by the shadow.

**Where it starts to go wrong.** At 15° it is strong but intact. At
20° the socket's interior detail is going and the shadow's edge is
showing. **The threshold is about 20–25°**, which is the highest of
the three.

---

## C — a recomposed second pose

**The method.** The skull is cut into a cranium, a midface and a jaw,
and the three are re-assembled with different offsets and angles: the
cranium shortened and tipped forward, the jaw drawn up and tucked. The
joins are feathered.

**What it does well.** In principle it is the right answer. A real
second pose changes proportions — the cranium foreshortens, the jaw
tucks — and only a recomposition can do that from a single
illustration. The proportions do say "the head is down" in a way the
other two cannot.

**What it does badly.** It is a cut-and-paste, and the artwork was not
drawn to be cut. At 5° the teeth are already visibly smeared. By 10°
the rune band on the forehead has slid against the brow, and the
mandible's engravings no longer line up with the teeth they belong
to. At 15° the brow's relief is doubled where the cranium overlaps
the midface. At 20° the volume dial is smeared into a streak and the
jaw is unrecognisable.

**Where it starts to go wrong.** Immediately. **The threshold is below
5°.** Technique C is only worth pursuing with genuinely new artwork,
not with a recomposition of this one.

---

## Could A and B be combined?

**Yes, and the two are unusually well suited to it.** They are
independent in a way that matters:

* A changes the **geometry** — where the brow is.
* B changes the **light** — how that brow reads.

Together they could give a skull that has genuinely come forward
*and* a glare that comes from underneath the brow, which neither
produces alone. A on its own tilts without explaining itself; B on
its own explains without moving.

The combination is not simply additive, and that is the interesting
part. A's warp already brings the brow down over the eye, which means
B's shadow would be falling on a brow that is *already* lower — so
the two have to be composed rather than stacked. The plausible
arrangement is a restrained A (5–10°, where it is nearly free of
artefacts) with B doing most of the visible work at 10–15°, where B is
strongest and still clean. A full-strength A at 20° combined with a
full-strength B would almost certainly be too much shadow.

**Three things would have to be solved before this could be built:**

1. **The shadow has to follow the warped brow.** B's shadow is
   anchored to the brow's position in the layout file. If A warps the
   artwork, that anchor has to be warped too, or the shadow will be
   laid across the wrong part of the socket.
2. **The hit tests have to follow the warp.** A changes where every
   pixel is, so `region_at()` would need the inverse mapping, and the
   region shapes with it. That is real work, not a rendering detail.
3. **The angle has to be adjustable without a stall.** A is a warp of
   the whole artwork; as prototypeed it is a per-pixel resample that
   takes seconds. In the player it would have to be either a baked
   image per angle or a cheap analytic transform.

---

## The hybrid — A and B together

`docs/images/pitch/pitch-hybrid.png` compares the original with B at
15°, B at 20°, and the two hybrids.

**The order of operations is the whole trick.** The brow's shadow is
laid on the artwork *in the artwork's own space* — where the brow and
the socket actually are — and the whole **shaded** skull is then
tilted. The shadow therefore travels with the brow, instead of being
left behind on the socket as it would be if the artwork were tilted
first and the shading applied afterwards.

### Does it look like the skull lowers its head?

**No — not at these angles.** What the hybrid delivers is a better
*glare*, not a pitch. At 5° and 10° the skull's proportions are
essentially unchanged; what has moved is the brow, which has come
down over the eye. In the magnified socket that reads exactly as
intended. On the whole skull it reads as *angry*, not as *head down*.

The reason is worth stating plainly, because it bears on the whole
idea: **a static picture of a tilted skull does not read as tilted.**
It reads as a skull drawn that way. A forward pitch is a statement
about a *change*, and a single frame contains no change — there is
nothing in the picture saying the skull was upright a moment ago. The
only cue available is the player's own posture, which is exactly the
thing being questioned.

So a resting pose cannot sell a pitch. A pitch can be sold by the
*awakening* — by the transition, where the skull visibly moves — or by
a much larger geometric change than 10°.

### The measurements

| Variant | Silhouette bounds | Bronze contrast |
|---|---|---|
| Original | 28, 0 – 491, 469 | 53.16 |
| B at 15° | 28, 0 – 491, 469 | 53.16 |
| B at 20° | 28, 0 – 491, 469 | 53.16 |
| A at 5° + B at 15° | 31, 5 – 488, 464 | 50.25 |
| A at 10° + B at 15° | 35, 11 – 485, 458 | 48.53 |

*Nothing is clipped.* The warp pulls the silhouette slightly inward —
the bounds gain a margin at the top — so the tilt cannot lose any of
the artwork. (The shipped artwork is already cut off at the top of
its canvas, at y = 0, before any treatment is applied.)

*The bronze is softened.* The warp resamples, and the bronze's local
contrast — the speckle texture that makes the skull read as metal —
falls by 5.5 % at 5° and 8.7 % at 10°. It is visible on the
magnified socket, and it is the price of the movement.

*The shadow stays attached*, which is the point of shading before
tilting. But its leading edge is a hard straight line, and after the
tilt that line is a straight diagonal cut across the brow's underside
rather than a curve following the brow. This is B's own artefact
carried into the hybrid, and the tilt makes it a little easier to see.

*One alignment change is real and intended*: the O's ring no longer
sits concentrically in its socket. The gap above it grows and the gap
below it shrinks, because the brow has come down. The lettering, the
engravings, the rune band, the teeth and the controls are all intact
and in place.

### What this means for an intensity slider

If the control is a **0–100 % Forward Pitch Intensity** rather than an
angle, then it should be named for what it does. What it actually
controls, on this evidence, is the *hooding of the glare* — how far
the brow closes over the eye — with a small amount of whole-skull
movement behind it. The head-down reading has to come from the
awakening's animation, not from the resting image, or from a larger
geometric change than the artwork's face can carry without smearing.


The three techniques have very different costs, and this matters more
than the pictures do.

**A can be nearly free, if it is done without the relief.** A *flat
plate* pitch is a projective transform, and Qt's painter can apply one
directly — so a flat-plate A could be drawn every frame at any angle
for almost nothing. But a flat-plate A is also the version that reads
least well, for the reason given above. The relief is what makes it
read, and the relief is what makes it expensive: it cannot be
expressed as a transform, so it has to be baked.

**B is cheap.** It is a handful of gradients clipped to a region, all
of which the renderer already does. Making it adjustable is a matter
of scaling the gradient's strength.

**C is not viable from this artwork**, at any angle.

**If the pitch is to be adjustable from 0 to 25°**, then A has to be
baked, and baking is the constraint. Baking at the window's real size
takes seconds in pure Python; in C++ it would be fast enough to do on
release of the slider, but not per frame. The practical answers are
either to bake a small set of angles and cross-fade between them, or
to accept that the slider moves in steps.

**A and B compose well for this**: A supplies the movement, which can
be baked at a handful of angles, and B supplies the glare, which can
be animated continuously and cheaply.

---

## The neck-pivot hybrid (D) — the technique that was built

The study above compared three ways of faking the movement, and ended
by saying that the pitch was "a lighting problem far more than it is
a geometry problem". That was true of the three techniques it tried,
and it was the reason the pitch had not been built: technique A was
expensive and soft, B was a lighting change standing in for a pose,
and C was a dead end.

The way out was a fourth technique, one the study had not tried: model
the skull as a **surface with a neck under it** and turn it.

### The model

The picture is a surface. It has a depth, and the depth is not
nothing: the brow's ridge stands proud of the face, and everything
else is flat. The surface is rotated about a horizontal line *below*
the picture — the joint the head turns on — and looked at from a
camera standing thirty-two picture widths away.

* **The neck pivot** is what keeps the lower face from being
  squashed. A head nods about the joint under it, so the face is
  foreshortened by the turn and by nothing else. Turning the picture
  about the line of the eyes instead compresses everything below the
  eyes, and the skull comes out smaller.
* **The relief** is what brings the brow over the eye. The ridge is
  modelled as a smooth bump — a cosine lobe, so that the map has no
  crease where the relief ends — and the rest of the face is left
  flat, so the lower face is turned but not recessed.
* **The distant camera** keeps the perspective a suggestion. A close
  camera magnifies the skull as it comes towards the viewer, and the
  fit that keeps it in the frame then shrinks it again.
* **The drop** takes away the movement the turn leaves behind. The
  face is foreshortened, so the picture is shorter once the head has
  come down, and the face is put back exactly where it was. The drop
  is worked out from the map itself, so it holds at every angle rather
  than at the one that was measured.

The map is drawn in **bands**, each with its own affine transform, so
the bronze's texture is never resampled and the bands tile without a
seam. The cost is the same as the flat plate's.

### The measurements

At twelve degrees, against the map that used to ship:

| | the shipped map | D |
|---|---|---|
| the brow, against the eye | +0.4 px | **+6.4 px** |
| the chin | −18.6 px | **−7.6 px** |
| the face drifting up the frame | +7.7 px | **0.0 px** |
| how much the skull shrinks | 1.28 % | **0.73 %** |
| the jaw's width | −3.9 % | **−0.6 %** |

The brow's movement is the point of the whole exercise: fifteen times
the old map's, and it is a movement *down over the socket*, which is
what a glare from under a heavy brow looks like. Everything else is
the skull not being damaged on the way.

### What was rejected, and why it is still rejected

* **A's per-pixel resample** softened the bronze and took seconds a
  frame. The banded map gives the same geometry for the price of a
  flat plate's.
* **C's recomposition** smeared at five degrees and is not to be
  retried on this artwork.
* **The old shipped map** turned about the eyes. It is not a
  candidate; it is the thing D replaces.

### The before and after, at twelve degrees

| | |
|---|---|
| `docs/images/runtime/runtime-pitch-neck-before.png` | the map that used to ship, at twelve degrees |
| `docs/images/runtime/runtime-pitch-neck-after.png` | the neck-pivot map, at twelve degrees |
| `docs/images/runtime/runtime-pitch-neck-before-socket.png` | the same two, on the left socket |

Both are frames from the real renderer, recorded by
`scripts/capture_awakening.py` on the same music.

### Where it lives now

D is the player's pitch: `src/oldskul/skull/pitch.py`. The study
script builds the *production* map for its own measurements, so the
two cannot drift apart. The offline comparison is still there, in
`scripts/prototype_pitch_study.py`.

The recordings of the real renderer — the player as it is now and the
player as it was, on the same music — are made by
`scripts/capture_awakening.py`:

```
.\.venv\Scripts\python.exe scripts\capture_awakening.py awakening-now
```

It plays the music, lets the relic wake and the head come down, stops
the music and lets the head come back up, and writes the result to
the temporary folder. The window is never shown and the recorder's
dialogs are suppressed, so nothing appears on the desktop.


## Where this leaves it

The evidence says:

* **B is the technique to build.** It survives the whole 0–25° range,
  it produces the glare the relic is after, and it costs almost
  nothing at runtime.
* **A is worth adding on top of it, but sparingly** — 5–10°, where it
  is free of artefacts — if the movement is wanted. It brings the
  silhouette with it, which nothing else does.
* **C is a dead end** without new artwork.
* **A alone is not enough**, and that is the finding worth carrying
  forward: on a flat illustration, a pitch is a lighting problem far
  more than it is a geometry problem.
