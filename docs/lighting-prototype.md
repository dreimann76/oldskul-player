# The relic's spectral lighting — an offline prototype

How the awakened relic should be lit: light coming out of the eyes and
the nose, falling on the bronze around them.

This is a **prototype for review**. Nothing here is wired into the
renderer, the playback engine or the hit tests. The images are the
evidence; this document is the reading of them.

> **The palette here is the one the study was done with.** It was
> revised during the integration — a deeper crimson rather than this
> magenta-heavy ramp — and the palette that ships lives in
> `skull/spectrum.py`. The *method* is what this document is about, and
> the method did not change.

> **The method was not the whole of it.** When the study was compared
> against the player, it turned out that the runtime was not doing
> what this document describes. The light was not falling through the
> artwork's own shading — it was a flat wash with a hard edge — and
> the colour of the light was the *average* of the spectrum rather
> than the colour of the music, which for a bass-heavy recording came
> out pink. The findings are in `docs/awakened-relic.md`, and the
> runtime's own renders are in `docs/images/runtime/`.

| | |
|---|---|
| `docs/images/lighting/lighting-comparison.png` | the refined Dramatic setting, with variations in darkening and bloom, and Intense as the top of the range |
| `docs/images/lighting/lighting-spectrums.png` | the same setting under three different fixed spectra |
| `docs/images/lighting/lighting-detail.png` | the left socket and the nose, magnified |
| `scripts/prototype_lighting.py` | the script that makes them |

Regenerate them with:

```
.\.venv\Scripts\python.exe scripts\prototype_lighting.py
```

## What is being modelled

The artwork is treated as lit by light that has to *travel* to get
anywhere. Nothing is a blur and nothing is a circle.

**The sources are the letterforms.** The eyes' O and S are cut into
wedges around each socket's centre, and each wedge is lit by one band
of the spectrum. The colour runs the whole way round the socket, and it
is *interpolated*, so the socket reads as a spectrum rather than as a
pie chart of flat sectors.

**The amplitudes decide what you see.** A band that is quiet does not
merely get dimmer — it is cut back hard, so it fades out of the picture
almost entirely. What the eye shows is therefore the music rather than
a permanent rainbow, and the `lighting-spectrums.png` sheet is the
evidence: the same Dramatic setting under a bass-heavy spectrum, a
middle-heavy one, and one where only a few bands are loud at all. In
the third, the rainbow has collapsed into a few lit arcs.

**The palette is a deliberate set of colours.** The sweep runs from
amber at the bottom of the spectrum, down through red and magenta and
violet and blue, to the teal at the top. It never passes through the
yellows and the greens: on bronze they read as lime paint rather than
as light. Amber sits at the very bottom, so it only shows when the
bass is loud — which is what "occasional amber" has to mean if the
amplitudes are to mean anything.

**The spectrum is fixed.** The band levels are hard-coded in the
script, so the same images come out every time. The left channel is
bass-heavy and the right is weighted to the middle and the top, so the
two sockets do not show the same colours.

**The light is transported.** Every pixel of the skull works out how
much light reaches it:

* *distance* — the falloff, which is steep enough that the forehead
  and the teeth stay the artwork's own bronze;
* *facing* — how lit the bronze there already is, taken from the
  artwork's own luminance. A surface in shadow still catches some, so
  the hollows are lifted out of the dark rather than flattened;
* *the brow* — the light is cut back through the brow's own crease,
  which is traced from the artwork, so the shadow the brow casts under
  itself survives the new light falling into the socket;
* *the socket's hollow* — it sits behind the letterform, so the
  letterform's own light is mostly stopped by it. The hollow keeps its
  depth instead of filling in;
* *the nose* — the nasal light mostly comes down out of the nose, and
  is cut back above it, where the bridge is in the way.

**The light sits in the bronze.** A reflection off metal is tinted by
the metal, so what lands on the bronze is the spectral colour mixed
with the bronze's own colour. The letterform is the one place the pure
colour is used, because that is light *leaving*, not light arriving —
and even there the bronze's own bevel and texture are kept, and the
hottest parts wash towards white.

**The scattered light.** On top of the emission and the reflections
there is a soft radiance around the sockets and the nasal aperture. It
is the emission itself, blurred, so it takes the shape of the
letterform it came from — it is not a circle drawn over the socket —
and it is clipped so that it cannot cross the brow.

**The bronze is darker.** The awakened relic's bronze is darkened
before the light goes on, so that the light has somewhere to come
from. It is a multiplication, so the surface texture and the
engravings come down with it rather than being flattened out.

## The panels

| | |
|---|---|
| **dramatic** | the setting the relic wakes at |
| **dramatic, darker bronze** | the baseline darkening taken further |
| **dramatic, more bloom** | more scattered light around the sockets |
| **intense** | the top of the range |

Intense is available but is not the resting setting: it washes out too
much of the bronze, and the sockets' colours start to go with it.

## The findings

**The falloff is the whole thing.** The first version threw a broad
halo from each wedge, and the result was a skull made of glowing jade:
the light washed over the forehead, the cheeks and the teeth, and the
metal went with it. The light has to stop at the socket's
neighbourhood, and the falloff has to be steep enough to get there.

**The light was falling on the paper.** The prototype composites the
artwork over a background before lighting it, so the background is
opaque and the light was landing on it — a halo of light around the
skull, in mid air. The light has to know where the silhouette is.

**The accumulation is a trap.** Sixteen overlapping wedges add up, and
the first version's spill was calibrated against a single wedge and came
out several times too strong. It is now divided back down, so the
number of wedges does not set how bright the whole thing is.

**The spectrum wants interpolating, not banding.** The first version
assigned each wedge one band outright, and the sockets came out as
pie charts of flat sectors.

**The scale was wrong in a way that hid everything.** The light is
carried in the same 0–255 scale as the artwork's colours, and for a
while it was being carried in 0–1 and added to 0–255 values. The spill
was therefore about one-sixtieth of its intended strength, and the
sockets showed nothing but the letterform's own colour — which looked
like the model working, when in fact the transport was doing nothing
at all.

**`spectral_mix` was multiplying by 255 when it should not have.**
The band colours are already on the 0–255 scale, so dividing their
weighted sum by the total weight gives the average directly. Dividing
by the total and then multiplying by 255 as well made the nose's
colour 255 times over range, and it was being clipped to white. The
nose was therefore throwing a pale white light rather than the colour
of the combined signal.

**The darkening has to carry the alpha.** Qt's blend modes change the
alpha as well as the colour, so multiplying the skull by a grey made
the whole image opaque and the background came out light grey. The grey
has to carry the skull's own alpha.

## What has not been decided

* **How much of the spectrum a socket shows.** The palette is now
  deliberate, but it still runs the whole way round the socket. It
  could be narrowed, so that each eye shows a smaller range of hues.
* **Whether the socket's hollow should take any light at all.** It
  catches a little now, which gives the eye a glow from within. It
  could be left dark, so that the O reads as a ring of light around a
  hole.
* **How much bloom is right.** The sheet shows two settings; the
  amount in between is a matter of taste.
