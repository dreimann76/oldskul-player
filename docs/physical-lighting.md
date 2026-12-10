# The Awakened Relic: a physical lighting revision

The relic's eyes are supposed to be *light*: bronze letters glowing
from within, throwing coloured light onto the metal around them, and
casting or keeping their shadows where the bronze is in the way. What
they were instead was a letterform with colour painted over it, and a
set of washes laid on the socket that did not care what was in front
of them.

This is the first phase of that revision. It is split because the
geometry and the colour are different problems, and the geometry is
the one that has to be right before the colour can be judged.

* **Phase 1 — inspect and map.** What the light is actually made of,
  and which part of it is responsible for what.
* **Phase 2 — correct the receiving geometry.** Which surfaces each
  eye can light, and making the light obey it.

**Phases 2 is where this stops.** The multicoloured letterform, the
nasal cavity lit from the eyes, and the final tuning are the later
phases, and they are not started.

Every number here was measured on the running renderer.
`scripts/capture_receiving.py` draws the diagnostic map, renders the
real window through the real paint path, and puts the two together.

---

# Phase 1 — the map

The eye's light is five layers, painted back to front inside
`_paint_eye_light`. They are different things and they were mostly
right; what was wrong was that one of them was painting the wrong
surface, and another was covering the evidence.

| layer | what it is | verdict |
|---|---|---|
| the **emission** | the light *leaving* the letter, clipped to the letterform | kept — but the letterform was wrong |
| the **fill** | the light *arriving* in the socket, a falloff over the hollow | adjusted — it now carries the brow's shadow |
| the **reflection** | the light *bouncing off* the bronze, through a field of reach, brightness and occlusion | kept — it was already right |
| the **bloom** | the radiance in the air around the emitter | adjusted — its leak above the crease is closed |
| the **hooding** | a *drawn* shadow of the brow over the socket | **retired** |

And the nose, which is a sixth thing: `_paint_nasal_light` made the
nasal cavity an emitter in its own right, with its own colour mixed
from the combined spectrum. That is not how a nose works — the light
in there comes from the eyes through the skull — and it was Phase 4's
work. It is left alone here.

## Where the wrong light was coming from

The letterform is where the light leaves the skull, so it is the one
surface that is an *emitter*, and the mask that says so is baked from
the artwork by `scripts/derive_skull_assets.py`:

> The bright letterform inside an eye ellipse, as a mask.

*Bright pixels inside the socket's ellipse.* And the socket's ellipse
reaches up into the brow. So the brow's own lit ridge — a broad,
bright, flat wedge of bronze — was in the letterform.

| | the letterform | the brow's share of it |
|---|---|---|
| the O | 26896 px | 4776 px (18%) |
| the S | 25684 px | 2425 px (9%) |

The emission was then painting that ridge in the music's colour, at
the emission's full strength, as if it were part of the letter. A
bright, flat, roughly rectangular patch of red laid across a broad
bronze surface is exactly what reads as a "large, unrealistic magenta
patch". It was not a wash that had reached too far: it was the
letterform itself, in the wrong place.

## Why it looked like a bar as well

The **hooding** — `paint_socket_depth`, the B-style treatment from the
pitch experiments — lays a dark shadow from the brow's lower edge down
into the socket, at a peak alpha of 190/255. It was covering most of
the ridge's wrong light, and in doing so it put a hard, straight-edged
bar across the socket's top.

So the two faults were one fault and its cover. Take the bar away and
the patch underneath it comes out in full:

| | above the crease, outside the socket | the brow's underside | the socket's interior |
|---|---|---|---|
| with the drawn shadow | 167 px | 33 px | 16371 px |
| without it | 2297 px | 2387 px | 19233 px |

*(measured against the same skull awake and pitched but with no music
in it, so that the 12° warp is not counted as light)*

## Which parts were already right

Two things were right, and are left alone:

* the **reflection** already fell through a field — how far the light
  reaches, how much of it the bronze catches, taken from the
  artwork's own luminance, and whether the brow is in the way. It
  obeyed the brow.
* the **emission** was already clipped to the letterform. It was only
  painting the wrong thing because the letterform was wrong.

So the light was not reaching round the skull. It was reaching *into*
the brow, because the brow had been mistaken for a letter.

---

# Phase 2 — the receiving geometry

The rule the geometry now follows:

> The brow is bronze in front of the socket. Nothing that is part of
> the brow can be an emitter, and nothing that is part of the brow can
> be lit from inside the socket.

That is one rule, applied to three surfaces:

| surface | role | before | after |
|---|---|---|---|
| the letterform | **emitting** | the bright pixels in the socket's ellipse, brow and all | the same, with the brow taken off |
| the socket's hollow | **receiving** | a radial gradient over the whole ellipse | a shape: the falloff, times the brow's shadow |
| the brow's own mass | **occluded** | a wash of dark drawn over it | nothing — the light is not there |

## The brow's shadow

`src/oldskul/skull/receiving.py` is new. It holds one thing: the
brow's **crease**, the line where the ridge of lit bronze turns over
into its own shadow, traced from the artwork column by column. Above
the crease the brow's mass is in the way and nothing gets past; below
it the light comes back over the depth of the shadow the brow casts.

It is a *shadow*, not a wash: nothing is drawn over anything. The
surfaces the light cannot reach keep the light the artist gave them.
That is the whole difference between this and the treatment it
replaces — the drawn shadow was the same shape, with the wrong cause,
and it put a bar across the brow rather than a shade under it.

The same shadow is used by all three layers — the fill, the reflection
and the bloom — so they agree about where the brow's shade begins.

## The emitting surface

The letterform is now intersected with the region below the crease, so
the brow's ridge is not part of the letter. The O keeps 22120 px of
its 26896, and the S keeps 23259 of its 25684.

## The diagnostic map

![the diagnostic map](images/lighting/receiving-map.png)

* **cyan** — the surfaces the O's light can reach: its socket, and the
  underside of its brow.
* **magenta** — the same for the S.
* **dark red** — the brow's own mass. Nothing gets past it.
* **cream** — the emitting surface: the letterform, with the brow
  taken off it.
* **yellow** — the nasal opening, which is lit by both eyes through
  the skull. It is marked but not yet lit that way: that is Phase 4.

## The comparison

![before and after](images/lighting/receiving-comparison.png)

The brow's ridge was a red slab; it is bronze again, and the socket's
upper region is dark where the brow shades it rather than painted.

| | above the crease, outside the socket | the brow's underside | the socket's interior |
|---|---|---|---|
| before | 2297 px | 2387 px | 19233 px |
| after | **184 px** | **37 px** | 11907 px |

**92% less light on the wrong side of the brow**, and the light that
is left in the socket is the letter's own.

![before](images/lighting/receiving-before-left.png)
![after](images/lighting/receiving-after-left.png)

## What is in the code

* `src/oldskul/skull/receiving.py` — the brow's crease and the shadow
  it casts. One shadow, shared by every layer that has to obey it.
* `SkullRenderer._below_brow` — the region below the crease.
* `SkullRenderer._letterform_region` — the emitting surface, with the
  brow taken off.
* `SkullRenderer._fill_shape` — the light arriving in the socket, as
  a cached shape: the falloff from the emitter, times the brow's
  shadow, over the hollow. It replaced a radial gradient and a clip
  region that were worked out again on every frame.
* `SkullRenderer._bloom_mask` — the same shadow, so the radiance and
  the reflected light agree.
* `RelicOptions.hooding` — the drawn shadow, now **off**. It is kept
  so that the drawn one can be put back and compared with the real
  one.

## The performance

Nothing is computed per frame that was not before, and one thing that
was is gone: the socket's fill was a radial gradient and a clip
region of 761 rectangles on every frame, and it is now a cached shape
that is only re-tinted.

| | ms for the whole light |
|---|---|
| before | 2.666 |
| after | 2.472 |

**−7.3%**, measured alternately and back to back, best of three each.
No new cache: the fill's shape is keyed on the eye, the scale and the
reach, and the reach is a constant, so it is one entry per scale.

**512 tests pass** (three added, for the emitting surface, the brow's
shadow and the fill's shade).

```
.\.venv\Scripts\python.exe scripts\capture_receiving.py
.\.venv\Scripts\python.exe scripts\profile_light.py
.\.venv\Scripts\python.exe -m pytest tests\ -q
```

---

## The limits of this

* **The crease is traced, and the trace has artefacts.** Where a crack
  crosses the brow, the trace can step down onto the letter below it,
  and a sliver of the ridge survives the cut in a few columns. It
  turned out not to be the trace but the *letterform mask*: the
  socket's rim is a bright line along the edge of the hollow, and a
  line a pixel or two thick was swept into the mask and painted as if
  it were part of the letter. A pixel now counts as part of the
  letter only if it is bright *and has bright neighbours*. See
  `docs/spectrum-letterform.md`.
* **This is a 2D approximation.** The artwork gives the brow's
  silhouette, the socket's shape and the bronze's own shading, and
  that is enough to say which surfaces can see the eye. It does not
  give a depth, so "line of sight" is approximated by "below the
  crease" and by distance. A true simulation would know that the
  brow's underside at the far end of the socket sees the letter at a
  grazing angle and sees very little of it; this one says it sees all
  of it, gradually.
* **The nose is still its own emitter.** `_paint_nasal_light` mixes
  the nasal colour from the combined spectrum and lights it from its
  own centre, with the bridge of the nose blocking what escapes
  upwards. That is a light with no source behind it. It is Phase 4's
  to fix, and it is fixed now — see `docs/nasal-lighting.md`.
* **The letter is still one colour.** The emission is the music's
  colour as a whole, with the spectrum's levels in its alpha. The
  brief asks for several colours to coexist inside each letter, which
  the current emission cannot do — that was Phase 3, and it is done
  now: see `docs/spectrum-letterform.md`.
