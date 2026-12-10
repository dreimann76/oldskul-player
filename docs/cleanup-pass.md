# The cleanup pass

Three things were looked at in one pass: the white rim around the
awakened skull, the colour of a bass-heavy passage, and the CPU the
whole thing costs while the music is playing.

Every number below was measured on the running renderer, not on a
model of it. The renders are in `docs/images/cleanup/`, and the
runtime captures in `docs/images/runtime/` were taken with the same
tool (`scripts/diagnose_relic.py`) before and after.

---

## 1. The white rim

### What it was

The awakened skull wore a pale grey halo, a couple of pixels wide, all
the way round its silhouette. It was clearest against a light
background, and it was not there in the dormant state — the dormant
state is not graded.

| | the near-transparent edge | the solid bronze |
|---|---|---|
| before | rgb(172, 168, 165) — pale grey | rgb(78, 47, 23) |
| after | rgb(59, 16, 2) — the artwork's own colour | rgb(80, 45, 22) |

(The edge figures are the mean of every pixel whose alpha lies between
2 and 96. The bronze figures are the mean of every pixel at full
alpha. The bronze is the same bronze before and after.)

![the crown, before](images/cleanup/border-before-crown.png)
![the crown, after](images/cleanup/border-after-crown.png)

### What caused it

The grade was a **multiply** blend:

```python
painter.setCompositionMode(QPainter.CompositionMode_Multiply)
painter.setPen(Qt.NoPen)
painter.setBrush(QBrush(shade))
painter.drawImage(0, 0, pixmap)
```

`Multiply` is a *source-over* blend with the W3C multiply formula: the
source and the destination are multiplied and then composited over one
another by their alphas. The shade was opaque, so it was composited
over the artwork with an alpha of 1 — and that alpha is applied to the
artwork's *near-transparent* pixels as well as its opaque ones.

The artwork's edge pixels carry a colour but almost no weight. A
multiply with an opaque shade hands those pixels the shade's own
brightness, and the artwork's alpha — which is nearly zero — then
hides most of it. What is left is a faint grey ring: the shade, at
the artwork's own edge, showing through.

There was a second thing wrong with it. The grade was built by
`setAlphaChannel` with an opaque alpha to restore the artwork's
transparency afterwards, and `setAlphaChannel` does not touch the
alpha channel at all — it sets the *pixels'* alpha, which for a
pixmap with an existing alpha channel is a no-op. So the grade ran
with the wrong semantics as well as the wrong blend.

### What was done

The artwork is **premultiplied**: its colour and its weight are one
number, and scaling the three colour bytes scales the colour and
leaves the alpha alone. A darkening grade is exactly that, so the
grade is now done to the bytes:

```python
def _dim(image: QImage, factor: float) -> QImage:
    table = bytes(min(255, int(value * factor + 0.5)) for value in range(256))
    raw = bytearray(image.constBits())
    for channel in range(3):
        raw[channel::4] = bytes(raw[channel::4]).translate(table)
    return QImage(bytes(raw), ...).copy()
```

The edge pixels now keep the artwork's own colour, scaled down with
their weight, and the ring is gone. The bronze's texture survives,
because the grade is still a multiplication of the colour and not a
grey card laid over the skull.

---

## 2. The crimson

### What it was

A bass-heavy passage came out as bronze with a red smear on it, rather
than as a red eye. The emitter's own colour was never wrong — for the
diagnostic's bass case it is rgb(197, 35, 70), and the loudest band
alone is rgb(203, 21, 40) — but the light that reached the metal was
not that colour.

| measured in the rendered window | before | after |
|---|---|---|
| the socket's hollow | rgb(73, 38, 17), hue 22.5° | rgb(82, 30, 18), hue 11.2° |
| just under the brow | rgb(64, 38, 24), hue 21.0° | rgb(82, 27, 23), hue 4.1° |
| the cheek below the socket | rgb(73, 45, 22), hue 27.1° | rgb(75, 43, 22), hue 23.8° |
| the forehead | rgb(99, 66, 35), hue 29.1° | rgb(98, 65, 33), hue 29.5° |

Hue 0° is red and 30° is orange, so the socket went from orange to
red. The cheek and the forehead — bronze that is not lit much — are
where they were.

![the socket, before](images/cleanup/crimson-before-socket.png)
![the socket, after](images/cleanup/crimson-after-socket.png)

### What caused it

The spectrum is laid **round** the socket, so the letter shows a dozen
of the spectrum's colours at once. Each stop carries its band's level
in its alpha, so a quiet band fades out of the picture and the bronze
under it shows through.

That is right for the spectrum, and wrong for a bass-heavy passage.
Where the music is quiet the gradient is transparent, the bronze shows
through, and the bronze is warm and bright — and **red over warm
bronze reads orange**. The light was being laid over a warm metal
that was brighter than the light itself.

Layer by layer, the loss was confirmed: turning the spill off, the
bloom off, the shadow floor off or the emission share down changed
nothing, and only flattening the spectrum moved the hue. The problem
was never the colour that was chosen; it was the colour that arrived.

### What was done

Three changes, all in the compositing:

* **The spectrum's stops are pulled towards the music's own colour**
  (`SPECTRUM_BIAS`, 0.55). The light that lands on the metal is a mix
  of the band's colour and the music's colour as a whole — the metal
  carries some of its own colour into the reflection — so a passage
  with a strong bass and a strong middle does not put a cold violet
  next to a cold crimson. The spectrum stays legible: the cooler bands
  keep their own hue, just a warmer one.

* **The socket's fill is one colour, not a gradient.** The light
  arriving in a hollow is the light of the music as a whole, and the
  gradient was covering the letter's own colours.

* **The letter is washed in the music's colour before the spectrum
  goes on top of it** (`LETTER_BASE_SHARE`, 0.62). The light in the
  socket reaches the whole letter, not only the parts of it that
  happen to be playing; the spectrum goes on top of that and still
  says where the music is loud, because a loud band is brighter than
  the wash underneath it. The wash is scaled with the music's level, so
  a silent relic shows no wash at all.

The passages stay apart: the bass case reads hue 4° under the brow,
the middle case 342°, and the treble case 291° — the treble is still
cool, and a treble-heavy passage is not made red.

---

## 3. The CPU

### What it cost

| | before | after |
|---|---|---|
| the frame | 9.49 ms | 7.39 ms |
| redraws a second | 40.3 | 20.1 |
| painting, per second | 382 ms | 149 ms |

The painting was **61% of what it was**. The frame's own top
contributors, before:

| layer | ms a frame |
|---|---|
| the light (`paint_relic_light`) | 3.39 |
| the pitch blit (96 bands) | 2.8 |
| the eye text (`_paint_eye_text`) | 2.06 |
| everything else | 1.2 |

### What was changed

**The window was being redrawn about forty times a second when the
music only asked for thirty.** The light changes on the analyser's
33 ms tick, and the scrolling title moved on its own 40 ms tick; the
two rarely landed in the same event loop pass, so each asked for its
own repaint. The title now scrolls with the music's own tick — timed
rather than counted, so it moves at the same speed whatever is asking
for the redraw — and the idle tick only takes the title over once the
music has stopped asking.

**The marquee was re-deriving everything, every frame.** It asked the
font for the width of every character of every copy, looked every
character's outline up in the glyph cache, and looked the halo around
it up again — and then *stroked* that halo, which is several times
more expensive than filling a shape. The title's advances, outlines
and halos are now worked out once and kept; the halo is filled rather
than stroked, which looks the same and is several times cheaper; and
only the copies that actually reach the arc are drawn, which is three
copies rather than seven.

**The light's soft layers were worked at too high a resolution.**
The fill inside the socket, the radiance around it and the light on
the bronze are worked at 0.35 of the window's resolution; they are
now worked at 0.22. At the softest edge the light has, the two differ
by less than one part in fifty — a maximum difference of five parts in
255 across the whole picture.

**The palette was being asked for every band of every frame.** Where a
band sits in the spectrum depends on how many bands there are and not
on the music, so the palette's colours at each band's place are now
worked out once for each band count.

**The readout layer's cache grew by an entry every second.** The clock
is part of its key, so the cache was never emptied and every entry
held a picture. It is bounded now.

**The analyser's bit-reversal was worked out afresh for every
transform.** It is the same for every transform of the same length, so
it is a table now, and the samples are read straight into their
places: 1.68 ms → 1.44 ms for the 1024-point transform, which is
about sixty of them a second.

### What was measured and rejected

* **Fewer pitch strips.** 64 bands instead of 96 saves 0.6 ms a frame,
  but the perspective is then approximated more coarsely inside each
  band, and the discontinuity shows in the bronze's own texture as
  horizontal seams. 96 bands stay.
* **A real-input FFT.** The analyser's 1024-point transform is
  pure Python at 2 ms, and about sixty of them a second. Halving it
  would save 30 ms a second, but the untangling costs a third of that
  back and the arithmetic is easy to get subtly wrong.

  The transform itself was left alone apart from its bit-reversal,
  which is now a cached table rather than a loop worked out afresh for
  every transform: 1.68 ms → 1.44 ms. A slice-based rewrite and a
  table-based one were both measured and both were slower than the
  loop they replaced.
* **numpy.** Not a dependency, and not worth tens of megabytes in the
  frozen executable for a 1024-point transform.

### The measurement

```
.\.venv\Scripts\python.exe scripts\profile_skull.py --live --frames 200
.\.venv\Scripts\python.exe scripts\diagnose_relic.py --case bass --pitch 12
```
