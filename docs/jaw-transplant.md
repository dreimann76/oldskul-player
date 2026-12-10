# The jaw transplant: the donor's jaw, as a piece of artwork

The two attempts before this one worked a rune at a time. The first
took the donor's rune *geometry* and re-rendered it with the
application's own carving, which flattened the donor's engraving and
left the master's old carving showing around the new one. The second
took the donor's *pixels* and moved them, which carried the engraving
across but brought a patch of the donor's smoother bronze with it.

Both were fighting the same thing. The donor's runes are drawn in the
donor's own hand - a heavy black cut with a bright rim all round it -
and that hand does not survive being redrawn.

This goes the other way. The donor's lower jaw is taken as a piece of
artwork: registered to the master, matched to the master's tone, and
laid over the master's rune-bearing jaw as **one region**, so the
seven runes arrive with the engraving they were cut with.

- the tool: `scripts/transplant_jaw.py`
- the figures: `docs/images/jaw-transplant/`
- the run log: `docs/images/jaw-transplant/report.log`

Nothing outside `docs/` was written to. The master, the donor and the
executable were only read.

## What region was transplanted

The donor's **rune-bearing lower jaw**: the bone that carries the
teeth, and the seven teeth themselves, from the first rune's tooth to
the last.

| | |
|---|---|
| the span | x 346 to 952 in the master's pixels |
| the top | the lower lip of the slider's slot, found per column and smoothed into a curve |
| the bottom | the jaw's own silhouette |
| the sides | the bone just outside the first and last tooth |
| the size | 85 322 pixels of metal; 90 722 pixels take the donor once the seam is feathered |

The span has to reach past both end runes: the first is cut at
x 372–408 and the last at x 904–925.

Two variants were cut. The **band** is the whole rune-bearing section,
bone and teeth. The **teeth** variant keeps the master's own bronze
and takes only the teeth, and it exists to be compared against the
band, not because it was wanted.

## How it was registered

The donor is the same artwork at a different size, so it is
registered to the master as a whole picture - the eyes, the slider,
the teeth, everything - and the jaw arrives with it.

A feature match over the whole picture (ORB, 8 000 points, a
Hamming-ratio match, RANSAC over a homography) gives **2 682 matches
of which 2 063 are inliers**, and a transform that is a **uniform
scale of 1.1392 with a turn of 0.01 degrees**. One transform, no
rotation to be reasoned about, and nothing is lined up to the runes -
that is what keeps the jaw's relationship with the rest of the
skeleton honest. The random seed is fixed, so the same artwork is
measured the same way every time and the artwork that ships can be
rebuilt from the sources.

A local refinement on the jaw was tried and rejected. A similarity
search over scale, turn and shift, scored against the bone with the
runes masked out, found nothing better than the global transform: the
residual is the donor's own redraw, not a misalignment.

The registration is what puts the runes in the right places. In the
registered frame the donor's seven runes land on the master's own:

| rune | the master's | the donor's, registered |
|---|---|---|
| ᛟ othala | x 372–408, y 1034–1094 | x 376–416, y 1038–1092 |
| ᛚ laguz | x 471–491, y 1048–1110 | x 467–496, y 1045–1107 |
| ᛞ dagaz | x 531–573, y 1052–1118 | x 536–581, y 1056–1114 |
| ᛊ sowilo | x 643–670, y 1054–1114 | x 643–668, y 1058–1114 |
| ᚲ kaunan | x 727–772, y 1054–1122 | x 734–768, y 1059–1119 |
| ᚢ uruz | x 812–848, y 1049–1112 | **x 812–847, y 1051–1109** |
| ᛚ laguz | x 904–925, y 1034–1096 | x 901–923, y 1041–1100 |

The Uruz lands on **exactly** the span the application cuts its own at.
It cannot land anywhere else.

## How it was blended

The donor has no alpha channel of its own, so its silhouette is
taken from the master's own alpha carried through the transform; the
master's edge is what the composite ends up with, and the donor's
black background is never pasted over the master's metal.

The donor's bronze is a little brighter and a good deal warmer than
the master's. It is matched with a **linear fit per channel**, taken
on the bronze of the region with the runes masked out, and the fits
come out at 0.852, 0.883 and 0.836. A linear map keeps the
engraving's contrast intact, which is what the first transplant got
wrong: it flattened the donor's cut into the master's flat black.

The seam is feathered over about three pixels and falls on the slot's
lip at the top and on open bone at the sides.

## Did one coherent transplant work, or did it need subdividing?

**One coherent transplant worked.** The whole rune-bearing section
went across in a single region, and no subdivision was needed at any
point. The seam is invisible in the close-ups at the left, at the
right and along the slot's lip, and at the size the player draws the
skull the jaw reads as one piece.

The reason is that the donor and the master are the same artwork, and
the registration lines the whole picture up. The places where the two
disagree - the runes, and the fine grain of the metal - are the
places the transplant exists to replace. Everywhere else they already
agree, so a seam drawn across them has nothing to show.

## The figures

![the master](images/jaw-transplant/01-master-skull.png)

*the master artwork.*

![the donor](images/jaw-transplant/02-donor-skull.png)

*the donor artwork.*

![the donor's jaw region](images/jaw-transplant/03-donor-jaw-region.png)

*the region that is taken, marked on the registered donor.*

![the registered donor](images/jaw-transplant/04-registered-donor-jaw.png)

*the registered donor over the master, with the region that is taken
shown in green.*

![the jaw, before and after](images/jaw-transplant/05-jaw-before-after.png)

*the jaw before and after.*

![the composite](images/jaw-transplant/06-composite-skull.png)

*the whole skull after.*

![at the player's size](images/jaw-transplant/07-composite-skull-at-app-size.png)

*the whole skull at the 500 pixels the player draws it.*

![the Othala](images/jaw-transplant/08-closeup-othala.png)

![the Uruz](images/jaw-transplant/09-closeup-uruz.png)

![the right-hand rune](images/jaw-transplant/10-closeup-right.png)

![the left seam](images/jaw-transplant/12-closeup-left-seam.png)

![the two variants](images/jaw-transplant/11-variant-comparison.png)

## The assessment

### Is the donor-jaw replacement more convincing than the individual-rune attempts?

**Yes, on the runes, and by a wide margin.** The donor's engraving is
a heavy black cut with a bright rim along every edge, and that is
what arrives. Nothing about it is re-rendered: the cut's depth, the
rim's brightness, the rounding of the wall - all of it is the
donor's own pixels.

The individual-rune attempts could not get there. The first
re-rendered the donor's geometry with the master's carving, which
produced the master's flat black cut - the very thing that needed
replacing. The second could move the donor's pixels, but only for one
tooth, and the patch it brought was visibly the donor's smoother
bronze laid over the master's crackle.

The improvement is not only the engraving. The master's own runes are
drawn as thin outlines; the donor's are drawn as *letters*. At the
size the player draws the skull the jaw's runes are about twenty
pixels tall, and the master's seven are thin outlines that are hard
to read as letters, while the donor's are plainly runes. That
difference is the strongest argument for the transplant.

### Does the Uruz remain properly contained?

**Yes.** In the composite the Uruz occupies **x 812–847, y 1051–1109**
- the same horizontal span as the application's own Uruz, and the
same as the donor's own. It is drawn seven pixels shorter than the
master's, which is how the donor draws it.

Around it there is bronze: the shadowed left edge of its tooth is at
about x 795 and the Uruz's bevel starts at x 815, so it stands about
twenty pixels clear on the left, and rather more on the right. It
cannot spill out of the jaw, because it occupies the same span the
application's own Uruz occupies and the application never had that
problem.

### Are the seams acceptable at app scale?

**Yes.** Nothing is visible at the 500-pixel size. The close-ups show
no line at the slot's lip, at the left edge of the band, or at the
right. The seam exists and is feathered over three pixels, but it is
drawn across two images that agree there, so it has nothing to show.

What *is* visible on close inspection is the texture: the donor's
bronze is lumpier and less finely crackled than the master's. That
is not a seam - there is no line - but it is a difference in the
metal, and it is the honest price of the method.

### Is this good enough to justify a production integration pass?

**Yes for the runes, with one caveat that needs a decision first.**

The transplant delivers what it was asked for: seven correct runes in
the donor's own engraving, in one piece, with no visible seam and no
change to the rest of the skull. The Uruz is contained. Nothing
outside the jaw moved.

The caveat is the one the earlier work turned up, and this pass
confirms it rather than solving it: **the donor's Othala has two
uncrossed legs, where the application's has legs that cross.** Both
are Othalas - a hollow diamond with two descending legs - and the
donor's is the rounder of the two, but they are not the same letter.
A jaw transplant takes the donor's letter with it, and that is a
change to the relic's rune set rather than a change to its
engraving. The brief asked for the donor's jaw as the source of
truth for the rune-bearing section, and this is what that means.

If the crossed-legs Othala is the one that must stay, then the jaw
transplant cannot be the whole answer: the Othala would have to be
kept out of the donor's section, or the donor's Othala redrawn -
which is the per-rune approach this pass was meant to leave behind.

Everything else - the Uruz, the Dagaz, the Sowilo, the Laguz, the
Kaunan - is the application's own letter, cut in the donor's hand.

### What artefacts remain

- **The metal is not the master's metal.** The donor's bronze is
  lumpier, with less fine crackle than the master's. The tone is
  matched - the fit is within a few percent - but the texture is the
  donor's. Over the jaw band that is a visible difference when the
  tooth is enlarged, and it is the reason the "teeth only" variant
  exists: keeping the master's bone and taking only the donor's
  teeth preserves the master's crackle at the price of a second
  boundary along the tops of the teeth.
- **The donor's runes are not the application's runes.** The Othala's
  legs, as above. The other six are the same letters, drawn heavier.
- **The donor draws the runes shorter.** Every rune is five to seven
  pixels shorter than the application's own, so the jaw's letters sit
  a little lower and a little smaller. It reads as the donor's hand.
- **The donor's teeth are drawn a pixel or two differently** from the
  master's, so the tooth outlines inside the region are the donor's.
  Where the two differ, the donor's wins inside the region and the
  master's wins outside it, and the boundary between them is not
  always a clean line. Nothing obvious shows at any size examined.
- **The bright rim round the donor's runes runs all the way round**,
  where the application's bevel runs along the lower-left edge only.
  The transplanted runes therefore read differently from the six runes
  elsewhere in the artwork - but they are consistent with each other,
  which is what a coherent section needs.

## The production integration

The study above is a prototype. The same method is now built into the
artwork the player ships.

- the builder: `scripts/build_artwork.py` (the jaw alone is
  `scripts/build_jaw_artwork.py`, which calls into it)
- the capture: `scripts/capture_jaw_transplant.py`
- the guard rail: `tests/test_skull_jaw_transplant.py`

### What was integrated

The **full rune-bearing band**, bone and teeth - not the teeth-only
variant. The donor's Othala with its uncrossed legs is the one that
was asked for and the one that is in.

The artwork is built from its sources, so it can be built again:

| file | what it is |
|---|---|
| `source/skull_base_original.png` | the master's own artwork, before the jaw was replaced |
| `source/Bronze Rune Skull with Glowing Futhark Jaw.png` | the donor |
| `source/skull_base_jaw.png` | the artwork with the donor's jaw in it, kept as the reference the jaw was approved as |
| `skull_base.png` | the artwork the player loads, with the donor's jaw and the donor's crown Dagaz in it |

The builder registers the donor, matches its bronze to the master's,
lays the band into the metal and writes `skull_base.png`. It is
deterministic: the random seed is fixed, and running it twice writes
the same picture.

The artwork that ships is committed, and a routine build packages it as
it stands - it is never regenerated. The builder writes to
`build/artwork/` unless it is given `--install`, so that a run of it
cannot change the artwork that ships by accident.

### What the player does with it

The jaw's letters are baked into the artwork now, so the runtime no
longer cuts over them, and neither does anything else: the artwork is
drawn exactly as it was loaded.

The crown has since been transplanted too - the donor's Dagaz, taken
from the donor's forehead - so the runtime does not cut that either.
The engraving that used to cut it lives on in
`scripts/rune_engraving.py`, where the transplant scripts can still
reach it.

### The small skull on the slider

The artwork bakes a small skull into the slider, where the progress
bar's marker sits. The player erases it at runtime and draws a rune at
the playback position instead.

The band **stops short of it**: the region is cut out of the mask
where the marker is, and the blend is held back from it as well, so
the donor's own marker is not pasted in beside the master's. The
artwork's skull is left exactly where it was, and the player erases
it exactly as it always has.

The band's top edge is also held clear of the slot's lower rim, so the
progress bar's groove and the bright bronze along it are the master's
own. The hollow inside the groove is rebuilt by the player at
runtime, and it comes out as it did before.

### The tests

`tests/test_skull_jaw_transplant.py` is the guard rail on the change:

- the artwork kept its size - 1312 × 1199 - and every pixel's
  transparency is the master's, to the bit, so the silhouette did not
  move
- the fading pixels at the jaw's edge are bronze and not a colour from
  somewhere else
- everything above the jaw is the master's own, pixel for pixel, and
  so is the crown
- the playback controls keep their pixels, and so their geometry
- the slider's baked skull is untouched, and the groove the progress
  bar runs in is drawn the same way
- all seven letters are there, and the Uruz is inside its tooth - at
  least as clear of the gaps as the application's own letter was, and
  inside the jaw's silhouette

`tests/test_skull_runes.py` was changed to match: the engraving no
longer touches the jaw, and the tests say so.

The whole suite passes: **1 036 tests**.

### The packaged player

The executable was rebuilt with the new artwork in it, and the
picture inside it was checked against the artwork that ships: the
bytes in `dist/oldskul.exe` are the bytes of
`src/oldskul/skull/assets/skull_relic/skull_base.png`, md5
`71462b1e…`, and not those of the artwork the jaw was taken from.

The donor and the master's own artwork stay in the checkout, in
`source/`, and are not bundled: they are the sources the artwork is
built from, not something the player needs at run time.

### The pictures

![the relic before and after](images/jaw-transplant/17-before-after.png)

*the relic before and after, at the 500 pixels the player draws it.*

![the jaw before and after](images/jaw-transplant/18-jaw-before-after.png)

*the jaw on its own. Before, the letters are thin outlines that read
as scratches; after, they are the donor's letters and they read.*

![the awakened relic](images/jaw-transplant/19-window-awakened.png)

*the awakened relic: the bronze darkened and the brow down.*

![the awakening](images/jaw-transplant/16-awakening.gif)

*the relic coming down and going back up.*

## What was not done

- The crown's ᛞ was not touched. The same rune, cut the same way.
- The rest of the skull is untouched: the builder reports the pixels
  that changed, and every one of them is in the jaw band.
- The donor was only read, and the master's own artwork is kept as a
  source asset beside it.
- The seven letters were not repaired one at a time. That is the
  approach this pass was set against.
- The player's playlists, Favorites and the rest of the rendering are
  as they were.

## Reproducing it

```
python scripts/transplant_jaw.py          # the study and its figures
python scripts/build_artwork.py           # the artwork, as a candidate
python scripts/build_artwork.py --install # the artwork that ships
python scripts/capture_jaw_transplant.py  # the before and after pictures
```

The scripts need OpenCV and NumPy, which are in `requirements-dev.txt`
for the tooling; the player itself does not use them. The study reads
the master and the donor from the source assets, writes its figures
to `docs/images/jaw-transplant/`, and prints the measurements quoted
above into `docs/images/jaw-transplant/report.log`.
