# The awakening — an offline prototype

An animation of the relic waking up, made from the existing artwork and
nothing else. It is a **prototype for review**: nothing here is wired into
the renderer, the playback engine or the hit tests.

| | |
|---|---|
| `docs/images/pitch/awakening.gif` | the animation — 57 frames at 30 ms a frame, 520 × 475 |
| `docs/images/pitch/awakening-poses.png` | four moments of the sequence, side by side |
| `scripts/prototype_awakening.py` | the script that makes both |

Regenerate them with:

```
.\.venv\Scripts\python.exe scripts\prototype_awakening.py
```

## The sequence

| | |
|---|---|
| **0 – 540 ms** | the awakening: the shading comes up and the head dips |
| **540 – 1140 ms** | the awakened pose is held |
| **1140 – 1680 ms** | the reverse, back to the dormant skull |

The awakening is 540 ms, which is inside the 450–600 ms the brief asked
for. The timing is otherwise the brief's to change.

**The frame interval is 30 ms, not 33.** A GIF's delay is counted in
hundredths of a second, so a 33.3-millisecond frame cannot be written
down — the file would have played back about a tenth faster than it was
drawn, and the timings above would have meant nothing. Everything is on
the GIF's own grid instead: the phases are whole numbers of frames, and
the file plays at exactly the timing it was designed with.

## What it is trying to show

**The head-lowering is a motion, not a pose.** The static study
([`forward-pitch.md`](forward-pitch.md)) found that a tilted skull does
not read as tilted: a single frame contains no change, so there is
nothing in the picture saying the skull was upright a moment ago. A
pitch therefore has to be sold by the *change*.

So the head comes down as the relic wakes, stays down while it is
awake, and lifts back up as it sleeps. The pose the skull holds while
awake is the artwork plus the brow hooding and the perspective; the
pitch is in the difference between that and the dormant skull.

**The movement and the light are one gesture.** They run on the same
curve. The head lowering and the glare coming up are the same motion,
not a nod with a light bolted onto it — and the return is a mirror of
it, the head lifting as the light fades.

**The shadow follows the artwork.** The earlier brow treatment started
its gradient at a straight line under the brow, which read as a cut
across the bronze. Here the shadow's upper boundary is traced from the
artwork itself, per column, and the shadow falls from *that* edge.

**The geometry is drawn in strips.** The perspective is rendered as 160
horizontal bands, each with its own affine transform taken from the exact
perspective at that band's height. Qt draws an affine transform exactly
and quickly, so the bronze's texture stays crisp — which the per-pixel
resampling of the static study did not manage.

## The motion

Both the shading and the tilt are smoothsteps over the same interval, so
they start together, peak together and stop together, and neither has
any velocity at the moment it changes over:

| | |
|---|---|
| **awakening** | the shade and the tilt rise together, 0 → 1 and 0 → 8° |
| **hold** | both steady: fully shaded, head down |
| **sleeping** | both fall together — the head lifts as the light fades |

**The last frame is pixel-identical to the first.** The sequence does not
end a fraction of a degree short of the dormant skull, and it does not
linger on one: frames 0 and 56 differ in no sampled pixel. That is the
check that there is no rubbery rebound at the end of the return.

**How far the head comes down is the one number.** It is `--peak-angle`,
defaulting to 8°. It can be raised — 12° or more — if the movement
still reads as convincing, or taken to zero for a skull that never
moves.

### A note on the resting pose

Holding the head down means the awake skull is a *warped* artwork, which
the static study warned about — but that warning was about technique A's
per-pixel resampling, and it does not apply here. The strips are drawn
with affine transforms, which Qt renders exactly, so the bronze's
texture is not softened.

What it does mean is that the player would have to **bake** the tilted
artwork rather than draw 160 strips a frame, and that the hit tests
would have to follow the warp. Neither is in scope for this prototype.

## The shadow's trace

Tracing the brow turned out to be the hard part of this, and the first
version of it was wrong in a way worth recording.

The bronze is speckled. The first scan looked for the first row below
each column that was darker than half the *running* peak, and a single
bright speckle anywhere above the real ridge was enough to convince it
that the ridge had turned over. The shadow then began high on the brow,
and where the brow curved away to the right it began over the flat of
the skull — a hard-edged rectangle across the bronze, which is exactly
the artefact the brief asked to be removed.

Three changes fixed it:

1. **The luminance is smoothed down each column** before anything is
   measured, so a speckle cannot be a crest.
2. **The crest is the brightest smoothed row in the brow**, and the edge
   is the bottom of the *lit band that crest belongs to* — the crease
   where the brow's lit surface turns over. Stopping at the first row
   below a fraction of the peak, as the first version did, latched onto
   whatever happened to be bright just above the real crease.
3. **The trace is not allowed to jump.** Each column is held within a
   pixel of its neighbours' mean, which walks a step out over the
   columns that caused it. A 21-pixel jump became a 2-pixels-per-column
   ramp.

The shadow is also **clipped to the brow and the socket**, so it cannot
spill onto the flat of the skull beside the brow, and its leading edge
is feathered over four pixels so it does not begin on a hard line.

## The GIF

The animation is written by a hand-written GIF89a encoder in the script,
because there is no encoder in the standard library and no ffmpeg on this
machine. Three things about it are worth knowing:

* **The LZW code width grows one code late.** The decoder is a step
  behind the encoder when it widens, and widening early desynchronises
  the two — the image decodes as noise from about the 250th dictionary
  entry onwards, which is why a small test image passes and a real one
  does not.
* **The palette is a median cut over the frames' own colours.** Qt's
  own 8-bit conversion is a fixed 3-3-2 colour cube, which bands a
  bronze gradient badly: a mean error of 15.5 levels a channel on the
  artwork, against 4.8 for the median cut.
* **The frames are opaque**, so the GIF has no transparency and sits on
  the same dark ground as the review sheets.

## What has not been decided

* **How far the head comes down.** 8° is where it stands; it can be
  raised to 12° or beyond if the movement still reads as convincing.
* **How strong the hooding should be.** The shading here closes the
  socket's upper-left noticeably, and the O and S stay legible. More is
  possible, but the socket's interior detail is wanted back for the
  spectral illumination.
* **What an adjustable pitch means.** If the control is a 0–100 %
  intensity, then on this evidence it is the *hooding* that it
  controls, with the movement behind it.
