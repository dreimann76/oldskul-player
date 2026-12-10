# The Awakened Relic's lighting, refined

Three things were wrong with the light: it did not separate what
*leaves* the letter from what *bounces off* the metal, a bass-heavy
passage came out pink rather than crimson, and the bronze did not
answer the music at all.

Every number here was measured on the running renderer, not on a model
of it. `scripts/capture_lighting.py` renders the real window with the
real paint path and prints the measurements as well as writing the
pictures.

---

## 1. Where emission and reflection were mixed

`_paint_eye_light` painted four layers, and three of them shared *one*
gradient - the spectrum's:

| layer | the shape | the colour | the mode | the strength |
|---|---|---|---|---|
| the core fill | the socket's recess region, clipped | one flat colour | over | 0.34 |
| the letter | the letterform | the spectrum's gradient | over | 0.86 |
| the bloom | the blurred letterform | the spectrum's gradient | plus | 0.20 |
| the spill | the field | the spectrum's gradient | plus | 0.37 |

So the whole spectrum's hue sweep was painted across the letter
itself, in every passage: the eye read as a rainbow whatever the music
was doing. And the *core fill* was a flat wash of the music's colour,
clipped to the recess - and a flat wash stops dead at a clip, which is
a hard geometric edge and a broad pink patch on the bronze.

## 2. Why the eye's colour changed so little

Measured over a real track, decoded and fed through the real analyser
with the display's tilt taken back off as the relic does:

* the mixed colour's hue moved between **258° and 354°** - violet to
  magenta, and **never red**;
* the loudest band was usually band 8-18 (130 Hz - 700 Hz), not the
  bass;
* the level sat between **0.82 and 0.96**, because the automatic gain
  has normalised it, so the eyes' *brightness* was nearly constant too.

Two causes, and both were in the palette:

* **The stops are placed by band, and the bands are logarithmic.** A
  stop at 0.16 is 78 Hz and a stop at 0.34 is 176 Hz. The music's
  energy sits at 130-700 Hz, which the old ramp put on the *ruby* stop
  `#AB235C` -> `#E64C8C` - magenta. The reds only reached 78 Hz.
* **The reds had blue in them.** `#A00018` and `#E02030` are not deep
  reds, and averaged with the ruby they are pink.

## 3. What was changed

### The palette

The red family is now deep - almost no blue in it - and reaches further
up the spectrum:

| | before | after |
|---|---|---|
| the bottom | `#A00018` crimson | `#8C0010` deep red |
| | `#E02030` scarlet | `#B00016` crimson |
| | `#FF5C4A` scarlet | `#EB1820` scarlet |
| the bridge | `#AB235C` ruby | `#7E0C30` deep rose |
| the violet | `#8137D9` | `#8137D9` |
| the blue | `#365CEB` | `#365CEB` |
| the cyan | `#16CDE5` | `#16CDE5` |

The violet, blue and cyan are untouched: they are still what a
treble-heavy passage shows.

The bands are mixed with a **sharper weight** - `MIX_POWER` from six to
nine. At six the loudest band still lost to the handful of middle bands
that were only a little quieter, and the colour came out a rose.

The nose's gold share came down from 0.55 to 0.34, so the nasal cavity
carries the music's colour instead of being an orange lamp that was the
same whatever was playing.

The result, measured:

| | before | after |
|---|---|---|
| the bass's own colour | rgb(204, 22, 40) - pink | **rgb(167, 0, 19)** - deep crimson |
| the middle's own colour | rgb(175, 67, 169) - magenta | rgb(162, 38, 103) |
| the treble's own colour | rgb(108, 107, 238) | rgb(118, 103, 238) |
| a real track's hue range | 258° - 354° | **246° - 354°** |

### The three layers

They are three different things now, and they are painted separately:

* the **emission** is the light *leaving* the letter. It is one
  colour - the colour of the music as a whole - with the spectrum's
  *levels* in its alpha. So the letter glows in the music's colour and
  is brighter where the music is loud, and it does not carry a hue
  sweep across itself.
* the **reflection** is the light *bouncing off* the bronze. It is
  weak (its strength came down from 95/255 to 52/255), it is local, and
  it carries the spectrum's *local* colour: the bronze under the bass
  end of the letter takes the bass's crimson and the bronze under the
  treble end takes the treble's cyan. It goes through the field, which
  is built from the bronze's own brightness, so it catches the texture
  and the shadows rather than painting over them.
* the **bloom** is the radiance in the air around the emitter. It is
  the letterform's own shape that spreads, in the music's colour, and
  it is kept out of the brow's shadow by a **feathered mask** - the
  brow's crease followed down over the depth of the crease - rather
  than by a clip. A clip has an edge, and the radiance stopped dead
  against the brow and left a hard line across it.

The socket's flat wash is a **falloff** now, centred on the socket, so
it fades out into the hollow instead of stopping at the recess's edge.

And the colour is **followed**, not snapped to: the loudest band can
change from one analysis to the next, and a colour that snapped to it
would flicker. It moves quickly towards a new one and lets go of an old
one slowly.

![the bass, before](images/lighting/lighting-crimson-before-socket.png)
![the bass, after](images/lighting/lighting-crimson-after-socket.png)

---

## 4. The body pulse

`RelicOptions.pulse` and `RelicOptions.sensitivity` were declared in
`awakened.py` and **used nowhere in the project**. The awakened bronze
was darkened by a constant and never answered the music.

The pulse needed one thing the analyser was not offering: the
automatic gain exists so that the spectrum display reacts to the shape
of the music rather than to how loud the recording is, and it does its
job so well that the level it reports sits close to full all the time.
A bronze that is always the same brightness is not answering anything,
so the analyser now also reports the music's **raw** energy - the
loudness without the gain - and the pulse follows that.

The first version of that answered the music by adding the artwork's
own light back over the artwork, which multiplied the whole picture by
a factor. It was a brightness control wearing the name of a pulse: the
skull got lighter as the slider went up, the resting brightness moved
with the slider, and the music's own movement was a small wobble on
top of a large and dull shift.

The breath now works the other way round. The bronze is drawn
**between two grades** - the darkest the breath goes and the
brightest - and the music says how far between them the bronze sits.
The two ends are pulled apart around the resting grade, so the middle
of the breath is exactly where the bronze rests and the strength
decides how far it may travel. Turning the strength up makes the
movement bigger and leaves the resting brightness where it was.

What the bronze follows is the music's *shape*: the breath is the
music's level measured against the level it has been keeping over the
last few seconds, so the relic swells when the music rises above where
it has been and sinks back when it falls. Music that never changes has
nothing to breathe with, which is the honest answer for a breath.

| | the bronze's brightness |
|---|---|
| the breath at its lowest | 72 |
| the breath at rest | 91 |
| the breath at its highest | 110 |

So the **full range of the option is a 38% difference**, and the
slider changes how much of it the music reaches for: the resting
brightness measures 91 at every setting of the strength, and only the
distance between the two ends changes.

![the breath at its lowest](images/lighting/lighting-pulse-0.png)
![the breath at its highest](images/lighting/lighting-pulse-1.png)

---

## 5. The performance

The earlier cleanup pass took the frame from 9.49 ms to 7.39 ms and
the redraws from forty a second to twenty. That work is intact, and
this pass adds to it:

| | ms a frame |
|---|---|
| before this pass | 7.518 |
| after this pass | 7.594 |

**+1.0%** for the whole set of changes. The two were measured
alternately, back to back, and each is the best of six runs of 150
frames - the machine's timing moves by a millisecond or more between
runs, so a single measurement of either would have been meaningless.
Nothing was cached per colour, nothing grew between frames, and no
mask is worked out per frame: the bloom's feathered mask is built once
per eye and scale, as the field and the letterform's region already
were.

The pulse costs one extra blit of a picture that was already cached,
and the two ends it is drawn between are graded pictures that are
rebuilt only when the relic wakes or the slider moves.

**502 tests pass** (two updated for the new palette and the pulse's
default, three added).

```
.\.venv\Scripts\python.exe scripts\capture_lighting.py
.\.venv\Scripts\python.exe scripts\profile_skull.py --live --frames 200
.\.venv\Scripts\python.exe -m pytest tests\ -q
```
