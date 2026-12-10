# The spectrum's visibility

The relic's eyes show the music's *shape*: a band of the spectrum
stands for a part of the letterform, and it is that band's colour and
that band's energy that decide what it looks like. A passage with a
hard bass line and a bright hat in the treble should look different
from a passage with only the bass.

It did not. The eyes read as crimson and magenta, and the cool end of
the palette — the blue, the cyan, the teal — was barely there. This is
what was wrong with it, what was measured, and what was changed.

---

## 1. The pipeline

| | |
|---|---|
| Decoded PCM | stereo, tapped from the player; the two channels are transformed **separately** |
| FFT | 1024 points, Hann window, 32 log-spaced bands from 30 Hz to 16 kHz |
| Band levels | `db = 20·log10(magnitude) + gain + tilt`, scaled onto 0..1 over a 60 dB window |
| Light | `10^(0.75·dB/20)` — light is proportional to the amplitude, raised to three quarters |
| Colours | one per band, from a ramp in `skull/spectrum.py`, each placed round the socket by a conical gradient |
| Emission | the letterform, painted over the bronze at `strength × 0.86`, each band's colour at that band's alpha |
| Reflection | the same hues, added to the bronze around the socket |
| Bloom | the letterform's own shape, blurred, in the same hues |
| Fill | a flat wash of the ramp's *average*, in the socket's hollow |

---

## 2. What was measured

The measurements were made on real music — the recordings in the
player's own library — and on the pixels of the rendered eye, because
the band values on their own say nothing about what the eye shows.

### The palette and the geometry were sound

With a **flat spectrum** — every band equally loud — the O and the S
show the whole ramp, and the hue sweeps evenly round the socket:

| angle | 0° | 90° | 180° | 270° | 345° |
|---|---|---|---|---|---|
| hue | 0.80 | 0.99 | 0.51 | 0.63 | 0.76 |

Fifty to sixty per cent of the letter's coloured light was cool. The
geometry was not the problem, and neither was the palette's *hues*.

### The analyser was not the problem either

The music's own spectrum was measured with no gain and no tilt. The
analyser **flattens** it: a spread of 52 dB across the passage comes
out as 16 dB. The automatic gain and the 1.5 dB/octave tilt are
already doing a great deal of levelling. The music really is
bass-heavy; that is not a fault in the analysis.

### Two things were wrong

**The stops were in the wrong place.** The ramp is placed by band, and
the bands are logarithmic from 30 Hz to 16 kHz, so a stop placed
evenly along the ramp lands at a frequency nobody chose. The cyan came
out at **9093 Hz** and the teal at 16 kHz — where an ordinary
recording carries almost nothing. The cyan was a colour the relic
could never show.

**The midrange came out magenta.** The loudest band of a bass-heavy
recording — 569 to 693 Hz — landed in the middle of the interpolation
from the rose to the violet, and that interpolation passes through the
magentas. Its colour was `#BE4EA6`. Sixteen to twenty-one per cent of
the letter's light measured as magenta or pink, where the design
wanted violet.

**And the cool light did not read as cool.** The emission is laid
*over* the letter's own bronze, and bronze is a warm gold. A cool
light that is only a tenth of the way up is not a dim cyan over gold —
it is a greenish grey. Measured round the letter, the cyan wedge came
out at hue 0.11–0.30: the yellow-greens, the one colour the palette
deliberately excludes ("on bronze they read as lime paint rather than
as light").

The hollow told the same story. It is four fifths of the eye's area,
and it is lit by a flat wash of the ramp's *average* — and the average
of a ramp that runs from crimson to teal is a mauve, so the hollow
was magenta whatever the music was doing. (Giving the hollow the ramp
as well was tried: it puts hard radial seams through it that read as a
pie chart, not as light, and was dropped.)

---

## 3. What was changed

Two constants, both in the relic's own palette path.

**The stops are now placed by frequency** rather than by eye along the
band index:

| | 30 Hz | 90 Hz | 190 Hz | 330 Hz | 560 Hz | 1.5 kHz | 4 kHz | 16 kHz |
|---|---|---|---|---|---|---|---|---|
| | deep crimson | crimson | scarlet | deep rose | violet | electric blue | cyan | teal |

The rose was **deepened** as well — `#7E0C30`/`#C82650` became
`#6E0826`/`#9C1442` — because a bright rose is what turns the
midrange into magenta.

**The emission's floor was raised** from 0.30 to 0.45: the quiet bands
keep more of the light, so the cool hues are strong enough to be
*their own colour* rather than a greenish grey over gold.

### The result

Measured on the rendered letterform, at the loudness the relic
actually runs at (the analyser's level sits between 0.89 and 1.00
while the music plays):

| | | before | after |
|---|---|---|---|
| **Now We Are Free** | cool | 10.3% | **23.3%** |
| | lime | 0.8% | **0.0%** |
| **Orinoco Flow** | cool | 0.4% | **13.8%** |
| | lime | 1.1% | **0.1%** |
| **Swimming** | cool | 0.3% | **15.0%** |
| | lime | 0.9% | **0.1%** |
| **The Less I Know The Better** | cool | 17.7% | **35.6%** |
| | lime | 0.7% | **0.0%** |

*(the "cool" and "lime" shares are of the letter's *saturated*
pixels — a pixel that is half bronze and half light is the metal
showing through, not a colour the palette put there. Measured over
*all* the pixels, which counts the bronze, the cool share goes from
13.7% to 32.2% on the same passage.)*

| | |
|---|---|
| ![before](images/spectrum/eye-before.png) | ![after](images/spectrum/eye-after.png) |

The two films are the same passage of the same recording, through the
real recorder and the real encoder:

* `images/spectrum/eye-before.mp4`
* `images/spectrum/eye-after.mp4`

---

## 4. The trade-offs

**The floor costs some of the contrast.** A playing band is still
more than twice as bright as a quiet one — 2.04:1, where the old
floor gave 2.85:1 — and the bright parts of the letter still move
with the music: a bass passage lights the crimson end and a treble
passage the cyan end. The floor was pushed further, to 0.55, and
rejected there: the letter then read much the same whatever the music
was doing, which is the permanent rainbow the design warns against.
At 0.45 the bass, middle and treble passages are still plainly
different from one another.

**The hollow is unchanged.** It is still a flat wash of the ramp's
average, so it is still a mauve. It is four fifths of the eye's area
and it carries no spectral information. This is left alone
deliberately: the alternative puts visible seams through the hollow.

**Nothing else was touched.** The analyser's gain, tilt and window;
the per-channel spectra and the eyes' independence; the body pulse;
the pitch; the runes; the brow's occlusion; the nasal lighting; the
socket fill; the reflection; the bloom.

**No measurable cost.** The frame time for the whole light was
measured alternately, best of five runs of sixty frames each:

| | before | after |
|---|---|---|
| Now We Are Free | 1.79 ms | 1.78 ms |
| Orinoco Flow | 1.80 ms | 1.78 ms |
| Swimming | 1.77 ms | 1.78 ms |

Both changes are constants: the stops are worked out once per band
count and cached, and the floor is one subtraction.

---

## 5. The tests

`tests/test_skull_spectrum.py` covers:

* that the cool colours are at frequencies the music can reach, and
  that the violet is across the midrange;
* that the rose is deep rather than a bright pink, and that a band in
  the middle of the music reads as **violet** and not as magenta;
* that the palette still has no lime in it;
* that a real spectrum puts the cool colours on the letter, that a
  bass-heavy passage still shows the width of the ramp, and that
  neither puts a lime cast on the relic;
* that a playing band is still more than twice as bright as a quiet
  one — the property the floor must not take away.

Seven of them fail against the old palette and floor.
