# The letter that carries the spectrum

The bronze O and S are supposed to be light: not one colour laid over
a letter, but the music's own distribution drawn on the metal. A
bass-heavy passage puts the deep red of the bass on one part of the
letter and leaves the rest of it dim; a treble-heavy passage does the
reverse; and the two eyes follow their own channels, so the same
moment can show a red O and a blue S.

This is the second phase of the physical lighting revision. The first
fixed *which surfaces* the light reaches; this one fixes *what colour*
it is. The nasal cavity, which should be lit from the eyes through the
skull rather than being an emitter of its own, is the phase after this
one, and is now done - see `docs/nasal-lighting.md`.

Every number here was measured on the running renderer.
`scripts/capture_spectrum.py` renders the real window through the real
paint path, with the per-channel spectra going in as the analyser
would deliver them, and prints the measurements as well as writing the
pictures.

---

## 1. What the letter used to be

The emission was one colour - the music's colour as a whole - with the
spectrum's *levels* in its alpha. So the letter was lit in a single
hue and was brighter where the music was loud. That was deliberate:
an earlier version carried the whole spectrum's hue sweep across the
letter, and the eye read as a rainbow in every passage.

The trouble with one colour is that it throws away most of what the
analyser knows. A passage with a hard bass line and a bright hat in
the treble came out as the same colour as a passage with only the
bass, just a little brighter. The letter was showing the music's
*loudness*, not its *shape*.

So the emission is the spectrum's own colours now.

## 2. How the spectrum is put on the letter

`spectrum.pattern()` used to return the levels in a single colour. It
now returns **every band's own colour, at that band's level** - the
colour in the RGB and the level in the alpha - and the colours are
placed *by band* rather than spread out, so the bottom of the spectrum
is the deep red `#8C0010` and the top is the teal. The palette is the
one the relic has always used; only the way it is used has changed.

Those stops go into the conical gradient that was already there, the
one arranged round the socket. Each part of the letter stands at some
angle round the socket, and the band at that angle is the colour that
part of the letter is lit in.

**Every band lands on the letter.** Measured over both letterforms:

| | bands that fall on the metal |
|---|---|
| the O | 32 of 32 |
| the S | 32 of 32 |

So nothing in the spectrum is lost: the treble reaches the metal even
though the treble's bands sit at one end of the socket.

## 3. The floor, and why it is low

The letter carries a colour for *every* band, so a band that is not
playing still has a colour to show. How much of it it shows is the
**floor**: how much of the light a quiet band keeps.

It has to be low. The floor was 0.55, which was right when the letter
was one colour - it stopped the letter going dark where the music was
not. But with a colour for every band, a floor that high makes the
whole letter glow at once and the levels stop reading: the eye would
be a rainbow whatever the music was doing.

It is **0.30** now, and the levels read: a band that is playing is
more than twice as bright as one that is not.

## 4. The light around the letter

The reflected light on the bronze used to be pulled towards the music's
average colour, so that the eye read as one colour rather than as two
arguing. That was there to solve the problem the single-colour letter
caused, and it is gone: the reflection now carries **the same hues as
the emission**, so the bronze under the bass end of the letter takes
the bass's crimson because the letter's bass end is crimson.

The bloom - the radiance in the air around the emitter - carries them
too, for the same reason: a flat halo round a multicoloured letter
would be a halo of a colour that was in no part of it.

## 5. The evidence

![the spectrum on the letter](images/lighting/spectrum-comparison.png)

Four signals, through the real paint path. The pictures are of the S;
the asymmetric case has the left channel in the bass and the right in
the treble, so its S is the treble one and its O (below) is the bass
one.

| | what the letter shows |
|---|---|
| **bass** | the letter is crimson and orange where the bass is, dim elsewhere |
| **mid** | violet, with the red and the teal either side of it |
| **treble** | blue and cyan, with the bass's crimson a faint trace |
| **asymmetric** | the O crimson and the S blue, from the same moment |

![the whole relic, asymmetric](images/lighting/spectrum-asymmetric.png)

The measurements, taken from the finished pixels - the picture with
the emission and the picture without it, so that what the letter adds
is what is measured:

| | the O | the S |
|---|---|---|
| **bass** | red 18, orange 43, yellow 15, green 21 | red 70, orange 3, violet 71 |
| **mid** | orange 34, violet 46 | violet 157 |
| **treble** | green 44, cyan 23, blue 6 | green 16, cyan 6, blue 3, violet 75 |
| **asymmetric** | red 27, orange 40 | green 16, cyan 6, blue 3, violet 75 |

The asymmetric case's S is the treble case's S, and its O is the bass
case's O: the two eyes are following their own channels.

### The real thing, playing

The same, from the running application with a real record playing - four
frames a couple of seconds apart. The S carries a teal band, a violet
middle and a crimson top at the same time, and the O is crimson above
and cooler below, and both change as the music moves.

![the running application](images/lighting/spectrum-live.png)

## 6. The performance

Nothing is cached per colour, and nothing new is generated per frame.
The emission was already a conical gradient and still is - only the
colours in its stops are different. The bloom was already going
through the same machinery.

The one thing that had to be arranged is that the emission and the
bloom use the *same* stops: they are built once per eye per frame and
handed to both, rather than each asking the spectrum for its own set.
The stops are the same objects from one frame to the next, so asking
twice would have meant the second call overwriting the first's
colours under the first's gradient.

| | ms for the whole light |
|---|---|
| before this phase | 2.510 |
| after this phase | 2.447 |

**No measurable cost** - if anything a little cheaper, because the
socket's fill is now a cached shape rather than a gradient and a clip
region worked out on every frame. Measured alternately, back to back,
best of nine each; the machine's timing moves by a millisecond between
runs, so a single measurement of either would have meant nothing.

**515 tests pass** (four added: the emission's colours, the
reflection's colours, the levels still reading, and the two eyes
getting their own spectrum).

```
.\.venv\Scripts\python.exe scripts\capture_spectrum.py
.\.venv\Scripts\python.exe scripts\profile_light.py
.\.venv\Scripts\python.exe -m pytest tests\ -q
```

---

## The thin red rim

The review of the last phase asked for one correction: the thin red
rim that survived along the brow's lower edge, where the artwork's
crack confused the crease.

It was not the crease after all - it was the **letterform mask**. The
mask is "the bright pixels inside the socket's ellipse", and the
socket's rim is a bright line along the edge of the hollow. The line
is only a pixel or two thick, so it was swept into the mask and
painted as if it were part of the letter.

The correction is in the mask's derivation, and it is small: a pixel
counts as part of the letter only if it is bright *and has bright
neighbours*. A letter is a stroke with some body to it; a line along
the edge of the hollow is not.

The masks were re-derived, and only the two letterform masks changed -
the silhouette and the eye masks came out byte for byte the same.

## What is not done

* **The nasal cavity was still its own emitter.** `_paint_nasal_light`
  mixed the nasal colour from the combined spectrum and lit it from
  its own centre, with the bridge of the nose blocking what escapes
  upwards. That was a light with no source behind it, and the nasal
  opening on the diagnostic map was marked as "lit from both eyes"
  when it was not. It is lit from both eyes now, down the sinuses -
  see `docs/nasal-lighting.md`.
* **The brow's shade is still a 2D approximation.** The artwork has
  no depth, so "line of sight" is "below the crease" and distance.
* A few small pink patches remain where the brow ridge dips below the
  crease at a crack. They are a handful of pixels, and they are a
  tracing problem rather than a lighting one.
