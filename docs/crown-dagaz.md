# The crown's Dagaz: the donor's own, against the master's

The jaw was replaced with the donor's, and the crown's Dagaz was left
alone - it is the other letter, on the plate above the eyes, and the
crown was out of scope for that work. This is a study of it, and of
four questions about putting the donor's Dagaz in.

- the tool: `scripts/study_crown_dagaz.py`
- the figures: `docs/images/crown-dagaz/`

Nothing in the application was changed when this was written. The
artwork that ships, the code and the executable were as they were.

**This was acted on afterwards.** The donor's Dagaz is now baked into
the artwork, the runtime no longer cuts one on top of it, and the
artwork is committed and frozen. What was done is in
[the crown transplant](crown-transplant.md).

## 1. Does the donor's Dagaz have a better, more recognisable shape?

**No - it is the same letter, drawn bolder.**

![the two Dagaz](images/crown-dagaz/01-the-two-dagaz.png)

Both are bowties: two triangles meeting at a waist, the Elder Futhark
Dagaz. The donor draws it with a stroke of **19% of its height**; the
application cuts one of **15%**. The application's is crisper - it is a
mask cut from a baked letter, so its strokes are even and its points
are sharp - while the donor's is a raster, with a rougher edge.

The donor's Dagaz lands at **x 889-943, y 200-275** in the master's
frame, and the application cuts its own at **x 891.5-941.5, y 198-276**.
They are the same place to within two pixels.

So the donor's Dagaz is worth having for the same reason the donor's
jaw was: it is drawn in a heavier hand, and it reads better at the
size the relic is drawn. It is not a better *shape* - it is the same
shape, in more of it.

## 2. How well does the donor's forehead line up with the master's?

**To within about a pixel, everywhere on the crown.**

The donor is registered to the master as a whole picture - the same
transform the jaw uses - and then each feature on the crown is measured
on its own, by correlating the master against the registered donor in
a small window round it:

| feature | where | the donor is off by | correlation |
|---|---|---|---|
| the musical symbol | x 600-700, y 40-120 | -1.75, -1.17 px | 1.03 |
| the knotwork, upper left | x 250-370, y 60-180 | -1.15, -0.85 px | 0.84 |
| the knotwork, upper right | x 985-1080, y 60-180 | -0.31, -0.07 px | 0.82 |
| the eyebrow, right | x 840-960, y 320-380 | -0.44, +0.78 px | 0.95 |
| the eyebrow, left | x 380-500, y 320-380 | -0.09, -0.07 px | 1.01 |
| the forehead beside the rune | x 880-980, y 120-180 | -0.43, -0.41 px | 0.92 |
| the forehead, centre | x 430-550, y 150-230 | -0.97, -0.30 px | 0.96 |

![the forehead](images/crown-dagaz/02-forehead-alignment.png)

The crackle and the plate's edges fall on the same places.

The *colour* is a different matter: the donor's forehead is warmer
and smoother than the master's, which has a finer crackle. Over the
crown the two differ by a mean of 9.3% of the colour range, and 5.8%
of that is the rune itself - the rest is the donor's metal being a
different brown. That is the same trade the jaw was given, and it is
handled the same way: a linear fit per channel over the region, which
brings the tone together without touching the engraving.

## 3. Can the region be blended without disturbing the neighbours?

**Yes. The Dagaz's own patch is well clear of all three.**

![the region](images/crown-dagaz/03-the-region-and-its-neighbours.png)

The region that would be taken is the rune's own box with a margin:
**x 875-957, y 186-289**, 82 × 103 pixels.

| neighbour | where | clear of the region by |
|---|---|---|
| the knotwork | x 971 onward | 14 px |
| the eyebrow's ridge | y 372 onward | 83 px |
| the musical symbol | x 600-700 | 175 px |

Nothing is disturbed, because nothing is touched: the region is the
rune and the plate immediately round it. And the registration's error
at each of those features is under two pixels, so even a patch grown
to reach them would land almost on top of the master's own.

## 4. Does it look better at the player's size?

**Yes, and by more than the jaw's did - the master's Dagaz is very
thin at that scale.**

![the crown at the player's scale](images/crown-dagaz/06-crown-at-player-scale.png)

![at the player's size](images/crown-dagaz/05-prototype-at-player-size.png)

At 500 pixels wide the crown's Dagaz is about seventeen pixels tall.
The application's is a slim bowtie with a thin rim, and it barely
holds its shape; the donor's is a heavy bowtie with a hot rim and a
glow round it, and it reads as a letter at a glance.

![the close-up](images/crown-dagaz/04-prototype-close-up.png)

*enlarged, the same thing.*

The prototype changes 11 543 pixels, all of them within the rune and
the plate round it. The rest of the crown is the master's own.

## What it took to put it in

The jaw's letters are baked into the artwork now, and the application
does not cut over them. The crown's Dagaz was still cut at run time,
from a mask, with a hot rim and a glow - so the donor's Dagaz could
not simply be laid into the artwork while that continued to happen:
the two would have been on top of each other.

The change was the same shape as the jaw's, and it is done:

- the artwork was built from its sources again, with the donor's crown
  patch taken into the forehead
- the runtime stopped cutting the crown as well, and the routines that
  found the crown's baked shape and repaired it went with it - they
  live on in `scripts/rune_engraving.py`, where the transplant scripts
  can still reach them
- the artwork's own shapes round the Dagaz - the knotwork, the musical
  symbol, the eyebrows - are left exactly as they are, and the tests
  say so

The one thing to weigh was the lighting: the crown's plate is a **lit**
surface, and the master's Dagaz is cut with a rim that belongs to that
lighting. The donor's is baked, with the donor's own rim and glow. The
prototype above shows the donor's, and it is hotter than the master's,
but it does not disagree with the plate the way a flat patch would.
The tone was fitted by the median of the ratio rather than by least
squares, because the plate round the crown's rune is the brightest
part of the artwork and a least-squares fit is pulled by the
highlights.

## What was not done

- The study changed nothing by itself: when it was written the
  artwork, the code and the executable were untouched.
- The jaw was not touched.
- The donor was only read.

## Reproducing it

```
python scripts/study_crown_dagaz.py
```

The script needs OpenCV and NumPy, which are in `requirements-dev.txt`
for the tooling; the player itself does not use them. It reads the
master and the donor from the source assets and writes its figures to
`docs/images/crown-dagaz/`.
