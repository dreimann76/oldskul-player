# The rune transplant

The donor skull - `dist/Bronze Rune Skull with Glowing Futhark Jaw.png` -
carries the same eight runes as the relic does, drawn better. This is
the work that moves the donor's runes into the relic's artwork.

Nothing was redrawn and nothing was generated. The donor's own pixels
were moved, one tooth at a time, into the eight rune regions the relic
already has, and the master's pixels outside those regions were not
touched.

![the difference](images/rune-transplant/difference.png)

The picture above is the master's artwork dimmed, with every changed
pixel in red. Only the seven jaw runes changed. Nothing else on the
skull moved by so much as one level.

## The two images

| | what it is | size |
|---|---|---|
| **the master** | `skull_base.png` *after* `runes.engrave()` - the artwork as the player actually shows it | 1312 × 1199 |
| **the donor** | the newly generated skull | 1448 × 1086 |

The master is the *engraved* artwork, not the file on disk, because the
eight rune regions only exist after the app has cut them. The source
PNG carries the baked shapes the app paints over; the regions the app
carves are in the engraved version.

## Finding the donor's runes

The donor's bronze is covered in fine dark cracks, and they run into
the runes and into the gaps between the teeth. A plain threshold finds
one enormous shape, and the gaps between the teeth are as dark as the
runes - so the first thing that has to be settled is which dark parts
are bronze and which are background.

Two things do it:

- The gaps between the teeth are open to the bottom, so they are the
  outside of the skull, not holes in it. A flood fill from the corner
  separates them.
- The cracks are one or two pixels wide and the runes' strokes are
  thick, so opening the dark mask with a 5×5 kernel drops the cracks
  and leaves the runes.

Seven glyphs then fall out of the jaw band, in order, and the crown's
ᛞ out of the brow.

## The inscription

Each of the donor's shapes was matched against the app's own rune
shapes - `rune_shapes.py`, the same paths the app engraves - by shape
overlap, ignoring size and place.

| | the donor's rune | reads as | match |
|---|---|---|---|
| 1 | ᛟ | othala | 0.60 |
| 2 | ᛚ | laguz | 0.60 |
| 3 | ᛞ | dagaz | 0.86 |
| 4 | ᛊ | sowilo | 0.48 |
| 5 | ᚲ | kaunan | 0.68 |
| 6 | ᚢ | uruz / laguz | 0.47 / 0.49 |
| 7 | ᛚ | laguz | 0.77 |
| crown | ᛞ | dagaz | 0.74 |

The donor spells `ᛟᛚᛞᛊᚲᚢᛚ` - the same word the master engraves. The
sixth rune is the one the shape test cannot settle: it scores 0.49
against ᛚ and 0.47 against ᚢ, which is close either way, because both
are single-stroke glyphs and the test cannot tell a narrow ᚢ from a
narrow ᛚ on its own. The donor's drawing settles it - it is the ∩ of
ᚢ, and it sits in the sixth tooth, where the master engraves the ᚢ.

## Registration

Every rune is registered on its own tooth. The jaw is never warped as a
whole.

For each rune the turn is found by trying every angle from −30° to +30°
and keeping the one whose ink sits best on the master's own ink. The
fit is uniform in each axis and sized so the donor's rune fills the
master's slot exactly, the way the master's own runes sit in theirs.
The two are anchored on their bounding boxes: anchoring one on its
centre of mass and the other on its box leaves the rune sitting a few
pixels off its slot.

| | turn | fit | overlap with the master's carve |
|---|---|---|---|
| ᛟ othala | 0° | ×1.12 ×1.35 | 0.55 |
| ᛚ laguz | 0° | ×0.88 ×1.13 | 0.66 |
| ᛞ dagaz | 0° | ×1.05 ×1.27 | 0.79 |
| ᛊ sowilo | 6° | ×1.16 ×1.18 | 0.54 |
| ᚲ kaunan | 0° | ×1.75 ×1.33 | 0.71 |
| ᚢ uruz | 0° | ×1.16 ×1.22 | 0.46 |
| ᛚ laguz | 0° | ×1.05 ×1.22 | 0.82 |

## The composite

The master engraves a rune as a flat cut with a bright bevel along its
lower-left edge. The donor's rune is put in the same way: the donor's
own shape, cut flat in the master's own colour, with the bevel put on
the donor's shape exactly the way the app puts it on the master's. The
rest of the master's carve - the parts the donor's lighter stroke does
not reach - is filled with the master's own bronze, taken from beside
the carve and carried inwards.

![the jaw](images/rune-transplant/jaw-comparison.png)

![every rune](images/rune-transplant/rune-details.png)

![the crown](images/rune-transplant/crown-comparison.png)

## The assessment

**Seams.** None that show. The bevel is continuous with the master's
own bevel, the cut is the master's own black, and the bronze that fills
the rest of the carve is the master's own pixels. The blend is feathered
by about a pixel and follows the soft edges of the shapes.

**Distortion.** The donor draws its runes at a lighter weight than the
master engraves them at - the master's ᛚ is a solid stroke and the
donor's is a thinner one - so each transplanted rune is finer than the
one it replaced, and the master's heavier carve shows as bronze around
it. That is the donor's drawing, faithfully, but it is a change in the
weight of the lettering.

One rune is stretched more than the others: ᚲ kaunan, the chevron, is
drawn narrow in the donor and wide in the master, so it is fitted
×1.75 across. The chevron is wider and flatter than the master's was.
The other six are fitted within ×1.2 in both axes.

**The glyphs.** All seven are the right letters, and they are the
donor's own drawings - the ᛟ is the donor's hollow diamond with the
gold inner line, the ᛞ is the donor's bowtie with its two lozenges
open, the ᚢ is the donor's ∩.

**The ᚢ inside its own tooth.** The uruz was pasted at x 811–847. Its
tooth runs from x 803 to x 869, so the ᚢ clears the tooth's edges by 8
pixels on the left and 22 on the right. It is inside its own tooth.

**The crown was left alone.** The donor draws ᛞ at 78% of the weight
the master engraves it at, and the master's groove reaches 4.6 pixels
past the donor's stroke. Filling that would leave a plate-coloured
patch where the groove was - visible, and a broad texture repair to
undo it. So the crown's ᛞ is as the app engraves it, and the row is
reported in the log rather than papered over. Every other rune's carve
is covered by the donor's to within 3.7 pixels, and the rest is a
1–3 pixel fill.

## The pixels

| | |
|---|---|
| pixels outside the eight masks | 1 547 192, of which **all** are unchanged |
| pixels inside the eight masks | 25 896, of which 12 800 changed |

The eight masks are each rune's own region, grown by four pixels for the
bevel that belongs to the same carving. The composite restores the
master's own pixels outside them afterwards, so the guarantee does not
rest on the blend staying inside its mask.

## Reproducing it

```
python scripts/transplant_runes.py
```

It needs OpenCV and NumPy on top of the project's usual requirements.
It writes its figures to `docs/images/rune-transplant/` and does not
touch the artwork in `src/oldskul/skull/assets/`.

## What was not done

The composite is a separate PNG. It is not wired into the player, and
no application asset was changed - the relic still engraves its own
runes at load time, exactly as it did before. Making the composite the
artwork the player shows would mean replacing `skull_base.png` or
teaching the engraver to use a pre-cut image, and neither was asked
for.
