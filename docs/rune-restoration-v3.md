# The rune restoration, v3: native engraving

The first transplant took the donor's rune *geometry* and re-rendered
it with the application's own carving technique. It flattened the
donor's engraving, left the master's old carving showing around the
new one, and left the crown's ᛞ alone altogether. The second took
the donor's *pixels* instead, which carried the donor's engraving
across but brought the donor's bronze with it, so a patch of smoother
metal sat around the rune.

This is the third attempt, and it goes the other way: **the master
stays authoritative.** Its bronze, its cracks, its patina, its tooth
boundaries, its bevels and its lighting are untouched. The donor is
used for what it can be trusted on - the shape and weight of the
letters - and nothing else. The engraving is cut natively, with the
conventions the application already uses.

**This is a proof of concept on three runes** - the Othala, the Uruz
and the crown's Dagaz - and stops there.

- the tool: `scripts/rune_restoration_v3.py`
- the figures: `docs/images/rune-restoration-v3/`
- the run log: `docs/images/rune-restoration-v3/report.log`

Nothing in the application was changed. The artwork, the code and the
executable are as they were; the donor in `dist/` was only read.

## Where the runes come from

The master is the artwork with the relic's runes engraved into it -
`oldskul.skull.runes.engrave()` over the base artwork, 1312 × 1199.

The jaw's runes are **vector contours**, in
`oldskul.skull.rune_shapes.RUNES`, normalised to each rune's own ink
box. That matters twice over: they can be rebuilt at any resolution
with no font and no raster, and their weight can be measured
exactly.

The crown's ᛞ is different. It is a **baked raster mask**, shipped
beside the artwork so the player never depends on the font the
letters were drawn from. It is not rebuilt here; its shape is kept
exactly as it is, and only the way it is cut is examined.

## What the donor says about the geometry

The donor's runes are found the same way as before: the donor's
bronze is laced with fine dark cracks that run into the runes, so the
dark mask is opened with a 5 × 5 kernel, which drops the cracks and
leaves the thick strokes.

The donor's Othala is 33 × 46. Its stroke is 15% of its height -
that is, the widest part of the stroke, measured as the radius of the
largest circle that fits inside it, is a fifteenth of the rune's
height.

**The donor's Othala has the same proportions as the application's.**
Its skeleton - the shape under the stroke - is (33 − 13.8) wide by
(46 − 13.8) tall, an aspect of 0.596, against the application's 0.5995.
The two agree to within six tenths of a percent. What differs is the
weight alone: the donor draws the letter at a stroke of 30% of its
height, the application at 19%.

So the donor is not disagreeing about the letter's shape. It is
disagreeing about how heavily to draw it - and it is right to.

## The weight of the jaw's own runes

Measured on the application's own outlines, as the radius of the
largest circle inside the stroke, over the rune's height:

| rune | ᛟ othala | ᛚ laguz | ᛞ dagaz | ᛊ sowilo | ᚲ kaunan | ᚢ uruz |
|---|---|---|---|---|---|---|
| stroke | 7% | 13% | 15% | 8% | 12% | 16% |

The Othala is the lightest rune on the jaw by some way, and it sits
directly beside a ᛚ drawn at 13%. The donor draws its Othala at 15% -
the weight of the ᛞ and the ᚢ. That is the inconsistency the brief
points at, and it is measurable rather than a matter of taste.

**The correction.** The outline is the application's own, opened out
until the stroke reaches 11% of the rune's height - half way to the
donor's 15%, and close to the family's mean of 13%. It is not taken
all the way to the donor's weight, for a reason worth stating: the
donor's rune is 33 pixels across, and tracing that raster gives a
rounded, uneven outline. A dilation, by contrast, is uniform, so the
stroke stays even all the way round.

Going all the way to 15% was tried and rejected. At that weight the
hollow centre - the rune's whole character - falls from 179 × 239
pixels to 109 × 145, and the letter stops being an Othala: the
outline closes into a blob with a notch. The weight is approached,
not imposed.

**The Uruz and the crown's Dagaz are left alone.** The application
draws the ᚢ at 16% and the crown's ᛞ at 17%, against the donor's
11% for both. They are already heavier than the donor draws them, so
there is nothing to correct. The crown's ᛞ is a baked raster besides,
and rebuilding it from vectors would change a rune whose identity and
orientation are to be preserved.

## The three candidates

All three cut the **same corrected outline**, with the same path, the
same antialiasing and the same edges. They differ only in what the
cut is made of.

**A - the application's own carving.** A flat cut in the application's
near-black, with a 1.8-pixel bevel of hot gold along the lower-left
edge, offset one pixel down and to the left. Exactly the two calls
the jaw's other runes are cut with.

**B - the same cut, but carved deeper.** The application's cut, with
the app's bevel left where it is, and the cut itself given what a
groove has and a flat shape does not: a floor that grades from the
dark of the top to the warmth of the bottom, the way the crown's own
groove grades, and walls that shade with the light. The wall that
looks towards the lower left - where the application's own bevel
catches the light - takes it; the wall opposite is in shadow. The
wall is a quarter of the stroke's own width and never more than 2.6
pixels, so a narrow stroke does not turn into a tube, and it is
shaded rather than drawn, so no line is added to the edge.

**C - the skull's own bronze in the cut.** The metal that is already
there, darkened to a quarter and warmed, so the crackle runs through
the rune and it looks like the bronze itself was worked. The same
wall shading as B, so the bronze in the groove still reads as a
recess.

![the three candidates](images/rune-restoration-v3/othala-candidates.png)

*top left* the master, *top right* the donor, *middle left* A,
*middle right* B, *bottom left* C. All at the same scale and the
same light, with no sharpening.

## Which one, and why

**B - the deeper cut.**

- **Edge quality.** The cut is still the application's own vector
  path, so the edges are as crisp as the seven runes beside it. The
  depth is a shading of the pixels inside the cut, not a line drawn
  along it, so nothing is added to the edge to soften it.
- **Surface continuity.** The bronze around the cut is the master's
  own, repaired by the application's own routine. Nothing of the
  donor's metal comes near it.
- **Engraving depth.** The graded floor and the shaded walls turn the
  cut from a shape printed on the tooth into a groove in it. A is
  flat; it carries the corrected weight without any depth, so the
  heavier Othala still reads as a mark on the surface.
- **Material consistency.** The cut is the same near-black as the
  application's, so a restored rune and an untouched one are the same
  material.
- **At the size the application draws the skull**, the change is a
  slight warmth in the lower half of the cut and a soft rounding at
  its edges. It is not a different object.

C was rejected because the bronze in the cut is lit by the tooth's
own light: the cut comes out lighter than the metal around it, so the
rune reads as an inlay rather than a hole, and the crackle showing
through breaks the clean edge of the cut.

A is the safe answer, and it is what the crown's ᛞ keeps - the
application's own treatment is already right for a plate that is lit
from the front. But it is flat, and the brief asked for depth.

## How the old engraving was removed

The artwork carries the relic's runes as *baked* shapes - the ᛟ, ᛚ,
ᛞ, ᛊ, ᚲ, ᚢ, ᛚ of the jaw and the ᛞ of the crown are drawn into
the PNG itself. The application's `engrave()` finds those dark shapes
(`_jaw_mask`, `_crown_mask`), runs the surrounding bronze into them
(`_inpaint`), lays the hammered grain of the metal back over the
repair (`_texture`), and then cuts the vector runes into the metal.

The restoration does the same to the *engraved* rune. It takes the
application's own vector outline for the rune, opens it out by the
correction above, dilates it by three pixels, and hands that mask to
the application's own `_inpaint` - so the bronze around the old cut
is run into the patch and re-textured with the same hammered grain
the application uses to repair the artwork. The new cut is then drawn
on top.

**No remnant of the old cut survives.** The new Othala is the old one
opened out, so the old stroke lies wholly inside the new one; the
Uruz and the crown's ᛞ are the same outlines the application cuts
now. The bronze that fills any gap is the master's own bronze, run
in from around the old rune.

There is one thing the repair does not remove, and it is the
application's own: the artwork's baked runes are repaired by the
application when the artwork is engraved, and that repair leaves a
faint tonal seam where its patch ends. It was looked for closely in
the restored Uruz, whose baked rune sat a few pixels to the right of
the letter the application cuts, and the restored stem is clean - no
seam inside the cut. The seam that is visible on that tooth is the
lit rim of the tooth above the rune and the application's own bevel
along its lower-left edge.

## The results

![the Othala](images/rune-restoration-v3/othala-before-after.png)

![the Uruz](images/rune-restoration-v3/uruz-before-after.png)

![the crown's Dagaz](images/rune-restoration-v3/dagaz-before-after.png)

![the skull at the size the player draws it - 500 pixels wide, the player's default](images/rune-restoration-v3/skull-display-size.png)

## The assessment

**Rune geometry.** The Othala is the application's own outline, opened
from a stroke of 7% of its height to 11%, which brings it into the
family the donor draws it in and leaves its hollow centre open. Its
proportions are the donor's to within six tenths of a percent. The
Uruz and the crown's ᛞ are unchanged, because the application already
draws them heavier than the donor does.

**Engraving depth and bevel.** The cut is the application's, with the
application's bevel on the lower-left edge and the crown's own grade
in the floor of the groove. The depth is real - a graded floor and
walls that shade with the light - but it is quiet, and it does not
fight the bevel.

**Texture continuity.** The best of the three, and the reason the
donor's pixels were abandoned. Everything around the cut is the
master's own bronze; the repair is the application's own, so the
hammered grain carries across the repaired patch the way it does
everywhere else in the artwork.

**Colour matching.** There is nothing to match. The cut is the
application's near-black, the floor grades in the crown's own
colours, and the bronze beside it is untouched.

**Seams.** None at the edge of the cut. The repaired bronze inside the
old rune's footprint is a patch, and its own edge falls outside the
new cut.

**Tooth boundaries.** Untouched. The repair is confined to the rune
and its immediate surroundings: the Othala changes 2 061 pixels in a
43 × 68 box, the Uruz 2 008 in a 43 × 68 box, the crown's ᛞ 6 150 in
a 71 × 92 box. The teeth's edges, their beveled rims, the gaps
between them and the skull behind are all the master's own pixels.

**Remnants of the original engraving.** None. Every pixel the
restoration touches is inside one of the three runes or the bronze
immediately around it: 10 219 pixels of 1 573 088, and none of them
outside those three places.

## What is still wrong

- **The Othala is not drawn as heavily as the donor draws it.** It is
  at 11% of its height against the donor's 15% and the family's 13%.
  The donor's weight cannot be traced from a 33-pixel raster, and
  adopting it outright closes the hollow centre. This is the one
  place where the donor's drawing was not fully taken.
- **A restored rune and an untouched one are not identical.** The
  five jaw runes that were not part of this proof of concept - the
  two ᛚ, the ᛞ, the ᛊ and the ᚲ - are still cut flat. At the size
  the application draws the skull the difference is slight; where a
  tooth is enlarged it is visible, and it is visible along the Uruz,
  whose shape did not change at all and whose cut did. Cutting the
  remaining five with the same method would remove it.
- **The restored rune sits a fraction of a pixel from where the
  application's vector path starts.** The restoration places a rune
  by the ink's own bounding box, and the box of a thresholded outline
  is a little inside the path's own. On the Uruz this shows as a
  one-pixel shift in the bevel line.
- **The crown's ᛞ is a raster and stays one.** The jaw's runes are
  rebuilt from vectors at any resolution; the crown's is the mask
  that ships with the artwork, cut the way it has always been cut. It
  is the one rune whose edges are not the application's vectors'.
- **The application's repair of the artwork's baked runes leaves its
  own faint tonal seams in the bronze.** The restoration inherits
  them rather than removing them; they were looked for in the
  restored Uruz and the cut itself is clean.

## What was not done

- The other four jaw runes were not touched. The proof of concept is
  three runes, as asked.
- The application's code and artwork were not changed, and the
  executable was not rebuilt. Everything here is in the script and in
  the figures.
- The donor in `dist/` was only read.
- The donor's pixels are used nowhere. The donor contributes the
  measurements quoted above and nothing else.

## Reproducing it

```
python scripts/rune_restoration_v3.py
```

The script needs OpenCV and NumPy, which are in `requirements-dev.txt`
for the tooling; the player itself does not use them. It reads the
master from the application's own assets and the donor from
`dist/`, writes its figures to `docs/images/rune-restoration-v3/`, and
prints the measurements it quotes above into
`docs/images/rune-restoration-v3/report.log`. The preferred method is
set by `OLDSKUL_V3_PREFERRED` in the script, and defaults to B.
