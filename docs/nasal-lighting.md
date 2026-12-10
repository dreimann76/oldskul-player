# The light that comes down the sinuses

The nasal cavity is not a light. It never was - it only looked like
one, because it was painted as though it were: a core of the
combined signal's colour, glowing out of the middle of the face with
nothing behind it to explain where the light came from.

It is a hole. It is the dark pear-shaped opening in the middle of the
face between the two eye chambers, and what is in it comes down the
sinuses from the eyes: the O's light down the left passage and the S's
down the right one.

This is the fourth phase of the physical lighting revision. The first
fixed *which surfaces* the light reaches, the second fixed *what
colour* the letter is, and this one fixes the cavity.

Every number here was measured on the running renderer.
`scripts/capture_nose.py` renders the real window through the real
paint path, with the per-channel spectra going in as the analyser
would deliver them, and prints the measurements as well as writing the
pictures.

---

## 1. What the cavity used to be

Three things were wrong with it, and they are worth separating
because they are three different kinds of wrong.

**It was an emitter.** The window asked for three lights - the left
eye, the right eye and the nose - and the nose's was the combined
signal, mixed towards a gold so that it would read as light coming out
of the skull rather than as a coloured gel laid over it. A light with
no source behind it is a lamp, and a lamp in the middle of a face is
the oldest trick in the book.

**It had a frequency mapping of its own.** `spectrum.nose_colour()`
mixed the combined spectrum towards that gold. So the cavity had its
own idea of what the music was, separate from the eyes' - and the
eyes' idea was already the right one. The two could disagree, and
when they did the cavity was the one that was wrong.

**Its shape was wrong.** This is the part that is easy to miss. The
cavity was painted inside the layout's `nasal_aperture` ellipse, and
the light was clipped to the artwork's *dark* pixels. But the ellipse
covers the bright arch of the nose as well as the hole under it, and
the dark pixels it also covers include every shadowed patch of bronze
either side of the nose. The cavity as it was drawn was a shape that
had been guessed at, not one that had been looked at.

## 2. Finding the cavity

The cavity is now found in the artwork, by growing through the
artwork's own dark pixels outwards from the aperture's centre:

```
seeds at the aperture's centre (655, 575)
grow to any neighbouring pixel darker than 70
```

What comes out is the artwork's own pear-shaped opening: narrow at
the top, under the arch of the nose, and wide at the bottom where the
two nostrils are. The arch above it, the septum between the nostrils
and the teeth below are all bronze, and the growth stops at them
because they are not dark. The cavity follows the artwork's edges
because it *is* the artwork's edges.

It is derived once into `derived/nasal_cavity.png` and
`derived/nasal_cavity.json`, alongside the eye masks and the
letterforms, because working it out is not free and the artwork does
not change. `scripts/derive_skull_assets.py` writes it; the renderer
loads it, and falls back to working it out again if the file is not
there.

**The mask is the cavity and the lip just inside it.** The opening is
at full strength; the bronze within six pixels of it fades away from
it, in proportion to how brightly it catches the light. The bridge of
the nose above is not in the mask at all, so no light can get through
it - there is nothing to get through.

The derived file carries the septum as well, as the blade's extent in
each of the rows it stands in.

## 3. The light in it

Each eye's light arrives on its own side of the cavity, from the upper
corner where its sinus opens into it, and falls off from there. The
reach is most of the cavity's own size - it has to be, because the
nostrils are a long way down from where the sinus opens, and a reach
that stopped short of them left the lower half of the cavity dark and
the two colours only in the top of it.

So the two channels stay apart in the cavity, and meet in the middle.

![the cavity's own light](images/lighting/nose-both-layer.png)

That is the nasal layer on its own: the left eye's crimson on the
left, the right eye's blue on the right, and the two mixing where
they meet. Nothing else in the picture is lit - it is only the cavity.

## 4. The septum

The first version of this had the two channels overlapping almost
everywhere in the cavity. The light was in the right place and it was
the right colour, but the cavity read as one open space with a colour
at each end of it rather than as two chambers.

**The septum is the reason.** It is a blade of bone standing down the
middle of the nasal cavity, and the light does not come through it. In
the artwork it is the bright strip between the two nostrils - the
cavity was grown through the *dark* pixels, so the blade, which is
bronze, shows up as a **gap in the opening's rows**.

That is how it is traced: for each row of the opening, the gap nearest
the cavity's middle is the blade, and the longest run of rows that
have one is the septum. The blade is *tracked* down the cavity rather
than looked for afresh in each row, because lower down the gap widens
into the teeth and the narrow gap that is left is not the blade any
more; following it keeps the septum standing in the middle, where the
anatomy says it is. It comes out at x = 655 to 657, from y = 624 to
y = 653, and it carries on down into the nostrils.

**The shadow it casts is what separates the two.** Each eye's light is
stopped across the blade, so the left eye's fills the left chamber and
the right eye's fills the right one. The shadow is not quite opaque -
the two chambers are open to each other at the top - so a little of
the far eye's light does get across, and the shadow deepens as it
goes down the cavity, which is where the blade is.

## 5. The evidence

The four required cases, through the real paint path:

![the four cases](images/lighting/nose-comparison.png)

| | the near side carries |
|---|---|
| **left channel only** | 3.09 times the far side |
| **right channel only** | 3.58 times the far side |
| **both channels, in contrast** | 1.03 times the far side |

So one channel on its own lights its own chamber and leaves the other
one in shadow, and the answer is the same whichever ear it is - the
right eye has no advantage over the left. With both channels playing,
the two chambers carry about the same light and different colours.

| | the cavity's left side | the cavity's right side |
|---|---|---|
| **left channel only** | rgb(210, 25, 30) at 51/255 | rgb(213, 24, 30) at 43/255 |
| **right channel only** | rgb(71, 184, 237) at 43/255 | rgb(72, 183, 236) at 53/255 |
| **both channels, in contrast** | rgb(147, 97, 129) at 87/255 | rgb(144, 106, 132) at 87/255 |
| **silence** | nothing | nothing |

The left channel alone puts crimson in the cavity and puts it in the
left chamber. The right channel alone puts blue in the right chamber.
With both, the two are in the same cavity at once, at the same time,
in their own colours - the middle is where they meet, and it is
violet because that is what crimson and blue make.

Silence puts nothing in the cavity at all.

### The bridge stays dark

The cavity's light is confined to the mask, and the mask does not
cover the bridge:

| | pixels lit outside the mask |
|---|---|
| left only | 0 of 2321 |
| right only | 0 of 2321 |
| both | 0 of 2321 |

The light is inside the hole, and the metal is in the way.

### It is dimmer than the eyes

The letters are the sources. The cavity is lit by what comes down the
sinuses, so it has to stay well behind them:

| | the light itself |
|---|---|
| the letterform puts out | 216/255 |
| the cavity shows | 92/255 |

**43%** of the letters' own light, and the cavity is a hole rather
than a source, which is why.

### In the running application

The same, from the running application with the analyser working on
real signal - the left channel in the bass and the right in the
treble, so the two eyes are never the same colour:

![the running application](images/lighting/nose-live-cavity.png)

Measured on the nasal layer alone, in that live frame:

| | the cavity's left side | the cavity's right side |
|---|---|---|
| above the septum | rgb(141, 91, 129) | rgb(127, 106, 148) |
| below it | rgb(192, 41, 62) | rgb(77, 154, 212) |

Above the septum the two chambers are open to each other and the light
is mixed - mauve, and violet. Below it they are separate, and each
one carries its own channel: crimson on the left, blue on the right.
That is the septum doing its work.

## 6. The performance

Nothing is generated per frame. The cavity's shape, its lip, each
eye's falloff through it and the shadow the septum casts are all
worked out once and kept; what changes from frame to frame is only
the colour they are drawn in.

Two things were worth doing:

* **The eye's colour is worked out once for the frame.** Both the
  eye's own light and the cavity's want the colour of the music, and
  working it out means averaging every band. It was being worked out
  four times a frame - once for each of the two eyes in each of the
  two places - and now it is worked out twice, once per eye.
* **The falloff is a shape, not a gradient.** The radial falloff
  through the cavity does not change from one frame to the next, so
  it is built once per eye and size and kept, and the frame only
  tints it. The septum's shadow is worked into the same shape.

| | ms for the whole light |
|---|---|
| the cavity alone | 0.114 |
| the whole light, with the cavity | 2.462 |
| the whole light, without it | 2.348 |

**The light is no slower than it was.** Measured alternately against
the previous phase, in the same process and back to back, the whole
light comes out at 2.46 ms against Phase 3's 2.54 ms - the same,
within the machine's own drift, and the cavity's own cost is 0.11 ms
before the septum's shadow and 0.15 ms after it.

**528 tests pass** (fourteen added: the cavity is found in the
artwork, the septum is traced in it, the left eye lights the left of
it, the right eye the right, the septum shadows the far side, the two
sides are even, both channels together fill both sides, silence
lights nothing, the bridge stays dark, the cavity is dimmer than the
letters, it follows the eyes without a delay, and it has no mapping
of its own).

```
.\.venv\Scripts\python.exe scripts\capture_nose.py
.\.venv\Scripts\python.exe scripts\profile_light.py
.\.venv\Scripts\python.exe -m pytest tests\ -q
```

## 7. What changed in the code

| | before | after |
|---|---|---|
| `window._eye_lights()` | three lights | two |
| `spectrum.nose_colour()` | the cavity's own colour | gone |
| `renderer.paint_relic_light()` | took a `nose` light | does not |
| `renderer._paint_nasal_light()` | lit from the cavity's centre | lit from the two eyes |
| `renderer._nasal_chamber()` | — | the shadow the septum casts |
| `receiving.nasal_mask()` | a guessed shape | gone |
| `receiving.nasal_cavity()` | — | the cavity and its septum, from the artwork |
| `receiving.load_nasal_cavity()` | — | the cavity, from the derived asset |

## What is not done

* **The cavity is still a 2D approximation.** The artwork has no
  depth, so "down the sinus" is "from the upper corner of the
  opening, falling off". It is not a ray traced through a hollow.
* **The septum's shadow is a band, not a cast shadow.** It stops the
  light at the blade's own extent in each row, rather than working
  out where the blade's shadow actually falls. It does not know that
  the blade leans.
* The bridge is excluded by the mask rather than by an occlusion
  calculation. That is the same kind of approximation the brow's
  shadow is, and it is honest about it.
