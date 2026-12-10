# The crown transplant: the donor's Dagaz, baked in

The relic's crown carried an A-like rune where the Dagaz should be,
and the application cut its own Dagaz over it at run time - a thin
bowtie that barely held its shape at the size the relic is drawn.

The donor - the skull in `source/Bronze Rune Skull with Glowing Futhark
Jaw.png` - draws the same letter, much heavier. The letter has been
taken from the donor's forehead and laid into the master's plate, and
the run-time carving has gone with it.

- the study that led to it: [the crown study](crown-dagaz.md)
- the builder: `scripts/build_artwork.py`
- the capture: `scripts/capture_crown_transplant.py`
- the guard rail: `tests/test_skull_crown_transplant.py`

## What was done

The transplant is the same shape as the jaw's, and it is one step of
the same builder:

- the donor is registered onto the master - ORB, 8,000 features,
  Hamming match, RANSAC homography: **2,682 matches, 2,063 inliers,
  scale 1.1392, turn 0.01°** - and the master's forehead is taken
  from it
- the patch is the donor's Dagaz's own box with a margin:
  **x 875-958, y 186-289**, 84 × 104 pixels
- the donor's bronze is brought to the master's tone by the *median*
  of the ratio, not by least squares. The plate round the crown's rune
  is the brightest part of the artwork and its brightness varies a lot
  over a small area, so a least-squares fit is pulled by the
  highlights; the median is not
- the patch is blended into the master's metal with a feathered seam,
  so that there is no visible edge

The crown's rune was, before this, the master's own baked shape - an
A-like mark. The patch covers it, so it is replaced by the donor's
Dagaz rather than left showing through underneath.

## What was measured

| | |
|---|---|
| the donor's ᛞ | 48 × 66 at (928, 178) in the donor's frame |
| it lands at | x 889-943, y 200-275 in the master's frame |
| the patch | x 875-958, y 186-289 |
| the rune's ink | 1,997 dark pixels, against 1,712 for the master's own rune |
| pixels changed above the jaw | 11,841, in x 867-966, y 178-297 |
| pixels changed below the jaw | 0 |

*The ink is counted in the crown's own window, x 884-948, y 192-282, at a
luminance below 45.*

The pixels that changed are the patch and the seam's feather around it
and nothing else. The master's own rune is the same letter as the
donor's - a bowtie, two triangles meeting at a waist - and the
difference is the weight: the donor draws it with a stroke of 19% of
its height where the application cut 15%.

## The runtime stopped cutting the crown

The application used to find the crown's baked shape, paint it out,
repair the plate with the bronze around it, and cut its own Dagaz into
the patch. With the donor's Dagaz baked in, that would have cut the
donor's letter away and put a thin one on top of it - the double
engraving.

So the run-time engraving has gone:

- `oldskul/skull/artwork.py` draws the artwork as it was loaded. The
  play/pause glyph, the seek groove and the seek marker are still
  prepared at load time; the runes are not touched at all.
- the code that carved the runes lives on in
  `scripts/rune_engraving.py`, beside the transplant scripts that
  need it. The donor is registered against a reference picture of the
  master that has the crown's rune cut into it, because the raw
  artwork has the old lettering baked into it and that would pull the
  match onto the wrong features.
- `oldskul/skull/runes.py` keeps the record of what the artwork
  carries - the word the jaw spells, where each of its letters sits,
  and where the crown's Dagaz is.

## The artwork is committed

`skull_base.png` is the authoritative production artwork and it is
committed. A routine build packages it as it stands; it is never
regenerated, and `scripts/build.ps1` checks its SHA-256 before and
after the build to make sure.

The builder writes to `build/artwork/` unless it is given `--install`,
so that no run of it can change the artwork that ships by accident.
It is deterministic: the random seed is fixed, and running it twice
writes the same picture - the same bytes, down to the SHA-256.

The sources are kept beside the artwork, as historical reference:

| file | what it is |
|---|---|
| `source/skull_base_original.png` | the master's own artwork, before either transplant |
| `source/skull_base_jaw.png` | the artwork with the donor's jaw in it - the composite the jaw was approved as |
| `source/Bronze Rune Skull with Glowing Futhark Jaw.png` | the donor |

## How it looks

Dormant, the relic as it sits:

![the relic before and after](images/crown-transplant/03-dormant-before-after.png)

Awakened, with the bronze darkened and the brow down:

![the relic awake](images/crown-transplant/03-awakened-before-after.png)

The crown, at the size the player draws it:

![the crown](images/crown-transplant/04-dormant-crown-before-after.png)

*enlarged, the same thing:*

![the crown, close](images/crown-transplant/05-crown-close-up.png)

## Reproducing it

```
python scripts/build_artwork.py --install   # the artwork that ships
python scripts/capture_crown_transplant.py  # the before and after pictures
```

The scripts need OpenCV and NumPy, which are in `requirements-dev.txt`
for the tooling; the player itself does not use them.
