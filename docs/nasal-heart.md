# The bronze heart in the nasal cavity

A small bronze artifact lies in the hole between the eyes. Resting the
pointer on the cavity brings it out; clicking it marks the track that
is playing as a favourite, which lights the recess inside it. A small
gemstone sits in the nose either way, and says whether the track is a
favourite.

The marking is the player's own collection of favourites, kept in
`collections.json` beside the settings — see `docs/collections.md`. The
heart does not keep a marking of its own; it is told what the
collection says.

| | |
|---|---|
| `docs/images/heart/heart-gem.png` | the cavity with the heart still down in it, with the gem dark and with the gem ruby |
| `docs/images/heart/heart-out.png` | the heart out of the cavity, unmarked |
| `docs/images/heart/heart-favourite.png` | the heart out and marked |
| `docs/images/heart/heart-nose.png` | a close-up of the nose, marked |
| `docs/images/heart/heart-sequence.mp4` | the whole sequence — 5 s at 30 fps |
| `docs/images/heart/heart-before-after-*.png` | the same shots, before and after the polish pass |
| `docs/images/heart/before/` | the pictures as they were before the polish pass |
| `scripts/capture_heart.py` | the script that makes all of them |

Regenerate them with:

```
.\.venv\Scripts\python.exe scripts\capture_heart.py
```

## The artwork, and the masks that go with it

The artwork is `dist/Bronze Heart.png`: a bronze heart *frame*, a
raised metal rim around a recessed, gently domed panel. It is copied
into the package as
`src/oldskul/skull/assets/skull_relic/heart_bronze.png` **byte for
byte** — it is not re-encoded, because the original carries a signed
C2PA record of how it was made, and re-encoding would throw that
away.

The supplied `Heart Mask.png` is kept at
`src/oldskul/skull/assets/skull_relic/source/Heart Mask.png`. It is
not shipped and nothing needs it: the recess is found in the artwork
itself. It is worth keeping the file, though, because it is the
original drawing of the same heart and the artwork alone does not say
what the artist intended by it.

Two masks are derived from it, and both are worked out by
`scripts/derive_heart_emission_mask.py`.

**The recess.** At a brightness of 80 the frame is a **closed bright
ring** all the way round — the dark patina on the metal does not reach
down far enough to break it. The panel is therefore simply the hole
that ring encloses, and the frame's own dark patches, which come out
with it, are left behind as separate islands. The recess is found
this way rather than from a map, because the artwork describes itself
and a map only ever describes one drawing of it.

**The light.** The recess is wider at the top, where the lobes are, so
a light that followed the recess's own shape would sit high in it. The
light is an ellipse inscribed in the recess instead, and it is kept a
little inside it and moved down, so that the centre of the light comes
to rest in the middle of the panel rather than up among the lobes.
The mask stops at the crease, so the metal never emits.

**The bevel.** A narrow band along the upper edges of the heart,
which is what tells it apart from the skull behind it. It is worked
out at the artwork's own size, because the heart is drawn at about a
twentieth of that, and a band a pixel wide would come out as a scatter
of single pixels.

So the package carries:

| | |
|---|---|
| `heart_bronze.png` | the artwork |
| `masks/heart_emission.png` | where the light comes out of the recess |
| `masks/heart_bevel.png` | the highlight along the upper edges |

The derivation reads the artwork from `dist/` if it is there and from
the package if it is not, so the command still works after `dist/`
has been cleaned.

## The interaction

| | |
|---|---|
| **180 ms** | how long the pointer has to rest on the cavity before the heart comes out. A pointer merely passing over the nose does not set it in motion. |
| **500 ms** | how long the emergence takes. |
| **180°** | how far the heart turns. It lies upside down in the cavity and turns upright as it comes out. |
| **45%** | how much the heart grows, which is the "towards the viewer" part of the emergence. |

The pointer is picked up over the cavity *or* over the heart, and the
two are tested together — so moving off the cavity and onto the heart
it is hiding in does not flicker. The cavity is given a margin of 24
artwork pixels, because it is a hole in the middle of a face and the
pointer has to find it.

The heart goes back into the cavity when the pointer leaves, and the
pointer leaving the window entirely is handled too.

## The gem

The status of the current track is a small faceted stone, drawn from
scratch in `src/oldskul/skull/gemstone.py` rather than from a picture,
so that it stays crisp at whatever size the skull is drawn at.

It is cut as a round brilliant seen from above: a flat table in the
middle, a ring of crown facets running out to the girdle, and a bronze
setting around it. Each facet is shaded from the direction it faces,
so the stone reads as a solid rather than a flat shape.

Unmarked it is dark, smoky charcoal and bronze, and darker than the
metal around it, so that it stays a quiet thing in the nose. Marked it
is deep ruby, with a little light inside it. It is drawn over the
heart, and it is where the heart comes up out of.

The stone is very small on the screen, so its geometry is worked out
once for each size and kept; only the colours change from frame to
frame. Without that it cost 0.32 ms a frame on its own, and with it
0.17 ms.

## The two lighting states

Both are drawn from the same bronze artwork, and the way they are lit
follows the same principles as the Awakened Relic's light — separate
artwork, emission, reflection and bloom.

**Unmarked.** Dark aged bronze, subdued reflections, and only a trace
of crimson in the recess — enough to say that it is warm down there,
and no more.

**Marked.** Rich deep-crimson illumination in the recessed centre, a
subtle reflection on the metal, and a highlight along the upper
bevels. The light is a deep ruby rather than a pink: it is metal
glowing, and it has to stay clear of the bronze it is coming out of.

Clicking sets off a **confirmation pulse** — the light swells for a
moment and dies away.

There is also a **contact shadow**, which follows the heart and
spreads and softens as the heart comes out, because a thing further
from the surface throws a wider and less certain shadow. It is kept
inside the nose, so that it cannot leave a dark blotch on the face —
a test checks that the skull's forehead is exactly the same whether
the heart is out or not.

The shadow is **the heart's own shape**, worked out from the artwork's
alpha and softened, rather than a disc drawn in the nose. A disc is
noticeable for what it is: it shows as a circle in the middle of the
face at the moment the heart starts to move and again as it settles
down, which reads as a smudge rather than as a shadow. The heart's
own outline cannot do that, because it is the shape of the thing that
is casting it.

The heart is drawn in the skull's own darkness, so that it sits in the
same light as the face around it, and it works whether the relic is
dormant or awake.

## The click

Clicking the heart **answers the click**, whichever way it goes:
marking it swells the light in the recess, and unmarking it pulls the
light in. The pulse is signed, so it says which way the light went.
Before this, turning the heart off did nothing at all — there was no
way to tell the click had been made.

The click marks **the track that is playing**, and the marking is
written down as soon as it is made. With no track loaded there is
nothing to mark, so the click does nothing at all — which is better
than marking a track that is not there.

When the track changes, the heart shows **that** track's marking and
not the last one's: the gem changes colour to suit the track that is
now playing.

The heart is about the music, not about the list. It works on the
track that is playing whichever collection is being looked at, and the
list shows the result — a small heart beside every favourite, and the
marking changing in every place it is shown the moment it is made.

The marking is also **temporary in the way it looks**. The gem's
colour and the light in the recess are both animated, and turning the
heart off puts both back to how they were before it was marked.

That animation runs on the relic's own timer — there is only ever one
clock in the window — so **a click has to start that timer again**.
The heart settles when it has come to rest, and the timer stops then.
Without a click restarting it, the state would change underneath while
the picture never followed: the gem would not change colour, and the
heart would never go back to its unmarked look. The test
`test_a_click_starts_the_clock_again` covers this.

## How it is put together

| | |
|---|---|
| `src/oldskul/skull/heart.py` | the state: the wait, the emergence, the rotation, the marking, the pulse and the gem's colour. No Qt widgets, so it can be tested on its own. |
| `src/oldskul/skull/gemstone.py` | the gem, drawn from scratch. |
| `src/oldskul/skull/renderer.py` | `paint_heart` — the shadow, the artwork, the emission, the reflection, the bevel and the gem. |
| `src/oldskul/skull/window.py` | the pointer, the click, and the call to paint. |
| `src/oldskul/skull/assets.py` | the loaders, cached like the rest of the artwork. |

**There is only one animation loop.** The heart's state is driven from
the relic's own 16 ms timer, so the window's timer is kept running
while the heart is moving, and stops when both the relic and the heart
have settled. The blend moves at a constant rate and the easing is
applied to the whole movement, so an interruption reverses from wherever
it had got to rather than starting again — which is what keeps a
pointer moving back and forth over the nose from throwing the heart
about.

**The nasal cavity's own lighting is not touched.** The heart is
painted *before* the relic's light, so the light coming down the
sinuses falls on it as well, rather than the cavity's lighting being
changed to accommodate it.

## What it costs

Measured through the real paint path, on the median of 150 frames:

| | |
|---|---|
| a frame with no heart at all | 3.36 ms |
| a frame with the heart still down in the cavity | 3.68 ms |
| a frame with the heart out | 3.88 ms |

So the heart costs about **0.52 ms a frame**, and the whole skull
still paints well inside a 16 ms frame. Its layers are built once for
each size and then only tinted.

## What is not done yet

- The heart is drawn at a fixed size and place in the cavity, worked
  out from the artwork's own recess rather than from a region in
  `skull_layout.json` — the `nasal_light` region there covers the
  whole nose and is not used by the renderer.
- There is no list of the favourites anywhere in the interface yet.
  The collection is there, and both presentations can mark a track, but
  nothing yet shows the collection itself — that is the next increment.

## A note on `dist/`

The build used to empty `dist/` before it wrote to it — PyInstaller's
`--noconfirm` does that to the folder it is given — and it took the
two assets that were sitting there with it. The build now goes to
`build/dist` and only `oldskul.exe` is moved across, so anything else
in `dist/` survives a build. Both assets are back where they were,
and both are now kept in the repository as well, so `dist/` can be
cleared whenever you like.

The derivation reads the artwork from `dist/` if it is there and from
the package if it is not, so it works either way.

