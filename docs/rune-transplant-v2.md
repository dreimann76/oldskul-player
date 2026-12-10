# The rune transplant, v2: the donor's pixels

The first transplant took the donor's rune *geometry* and re-rendered
it with the application's own carving technique. It flattened the
donor's engraving, left the master's old carving showing around the
new one, and left the crown's ᛞ alone altogether. The mistake was
keeping the donor's geometry and throwing its appearance away.

This does the opposite. The donor's own pixels - the recessed cut, the
bevel, the bronze beside it, the light falling on it - are taken as a
patch and moved into the master's tooth. Nothing is re-rendered.

**This is phase 1: the Othala alone**, so the method can be judged
before it is applied to the other six teeth.

- the tool: `scripts/transplant_runes_v2.py`
- the figures: `docs/images/rune-transplant-v2/`

## What the first attempt got wrong, and what changed

| | v1 | v2 |
|---|---|---|
| the rune | the donor's shape, redrawn as a flat cut | the donor's pixels, moved |
| the bevel | drawn on, in the master's colour | the donor's own bevel, carried across |
| the bronze | filled flat where the old carve was | the donor's own bronze, over the whole patch |
| the old carve | left visible around the new rune | covered by the donor's bronze |
| the crown's ᛞ | left alone | not yet attempted (phase 3) |

## Finding the donor's Othala

The same trick as before: the donor's bronze is laced with fine dark
cracks that run into the runes and into the gaps between the teeth, so
the dark mask is opened with a 5×5 kernel, which drops the cracks and
leaves the runes' thick strokes. Nine glyph-sized shapes come out of
the jaw band, and the leftmost - at x 480, y 914, 33 × 46 - scores 0.60
against the app's own shape for ᛟ, well clear of the next one.

## Registering the donor's tooth

The donor's rune is scaled **uniformly** to the master's rune height
and turned to the master's angle.

Uniform scaling is the point. The donor draws this rune wider than the
master does - 33 × 46 against the master's 37 × 62 - so scaling the
donor's rune to the master's height and *proportionally* would make it
44 wide, wider than the old carve it has to cover, and the old
engraving would still show at its edges. Scaling it uniformly to the
master's height gives 44 × 62, which covers the old carve and keeps
the donor's proportions and its straight edges. Nothing is stretched.

The turn is found by trying every angle from −20° to +20° and keeping
the one whose ink sits best on the master's own ink: **+1°**, at an
overlap of 0.53.

## The blend

The region that is replaced follows the engraving, not a box: the union
of the master's old rune and the donor's, grown by five pixels and
feathered. A rectangular paste leaves a rectangle of the donor's
bronze on the tooth, and the donor's crackle is finer than the
master's, so the rectangle shows.

The light is matched on the **bronze only** - the engraving is left out
of the match, so the donor's own contrast in the cut is not squashed to
fit - and as a **tint applied at 70%**, with the hue left alone. A
per-channel match drags the engraving's colour with it: the donor's rim
is hot white where the master's is gold, and scaling the channels
separately turns it grey. At 100% the bronze matches exactly but the
cut goes black and starts to look like the master's engraving, which
is the donor's appearance being erased. At 70% the donor's engraving
survives and the bronze comes most of the way across.

## The results

![the comparison](images/rune-transplant-v2/othala-comparison.png)

*top left* the master's tooth, *top right* the donor's, *middle left*
the registered patch, *middle right* the composite, *bottom left* the
same composite made with a seamless clone.

![the skull](images/rune-transplant-v2/skull-preview.png)

## The assessment

**Rune geometry.** The donor's ᛟ, at the donor's proportions, with the
donor's proportions preserved: a hollow diamond with two legs. Scaled
1.35 and turned 1°. The master's rune is 62 tall and 37 wide; the
donor's lands 62 tall and 44 wide, so the transplanted rune is
noticeably wider than the one it replaced. It is the donor's drawing.

**Engraving depth and bevel.** The donor's cut is a recessed dark
groove with a hot rim that catches the light on its upper edges, and
that is what the composite carries: the cut's own depth, the rim's own
brightness. The master engraves a flat cut with a bevel on the
lower-left edge only, so the transplanted rune reads differently from
its neighbours - the rim runs all the way round it rather than along
one side. That is the donor's style, and it is the thing being asked
for.

**Surface texture continuity.** This is the weakest part. The donor's
bronze is finer-crackled than the master's, and scaling the patch by
1.35 does not make the two match. The result is a soft patch of
smoother bronze around the rune, visible when the tooth is enlarged
and barely there at normal size. Removing it would mean synthesising
bronze to the master's crackle, which is the broad texture repair this
work was told not to do.

**Colour and illumination matching.** The tint comes out at
(0.773, 0.831, 0.958) - the donor's bronze is warmer and a little
brighter than the master's - applied at 70%. The bronze reads as the
master's; the engraving keeps the donor's warmth.

**Blending seams.** The seam follows the engraving, so it is an organic
shape around the rune rather than a rectangle, and it is feathered over
about four pixels. There is a faint tonal step where the donor's
tinted bronze meets the master's, most visible along the upper left of
the rune. No hard edge.

**Tooth boundaries.** Untouched. The paste is the engraving and five
pixels around it; the tooth's boundary, its beveled rim, the gap to
the next tooth and the skull behind are all the master's own pixels.
3 706 pixels changed in the whole artwork, 2 126 of them inside the
master's old rune.

**Remnants of the original engraving.** None visible. The donor's
stroke covers 725 of the master's old rune's 2 294 pixels, and the rest
are covered by the donor's own bronze - the old carve is gone, replaced
rather than filled.

## Which blending method performed best

**Ordinary feathered alpha, with the light matched on the bronze and
the hue left alone.** The seamless clone is in the figure for
comparison and it is worse: it solves for a smooth correction field
across the whole patch, and the engraving's contrast goes with it. The
donor's cut comes out flat and hazy, with a grey bloom over its upper
left - very close to the "broken highlights" the first attempt
produced. The brief's suspicion of seamless cloning is justified.

## The report

**Was a convincing donor-pixel transplant achieved?** Yes, for one
rune. The composite carries the donor's own engraving: its recessed
cut, its hot rim, its dimensional shading. Nothing about it is a
re-rendering.

**Which blending method performed best?** Feathered alpha over a
region that follows the engraving, with a partial hue-preserving tint
matched on the bronze. Not the seamless clone.

**Were the original engraving remnants eliminated?** Yes. The old
carve is covered by the donor's own bronze and the donor's stroke, not
by a fill.

**Was the donor's dimensional appearance retained?** Yes. The cut keeps
its depth and its shading, the rim keeps its brightness and its
warmth, and the tint is held at 70% so that the engraving is not
recoloured towards the master's flat black.

**Remaining visual defects.**

- the donor's bronze is finer-crackled than the master's, so a soft
  patch of smoother bronze sits around the rune - visible when
  enlarged, not at normal size
- the donor's rim runs all the way round the rune where the master's
  bevel runs along the lower-left edge only, so the transplanted rune
  reads differently from the six beside it until all seven are done
- a faint tonal step along the upper left of the rune, where the
  tinted donor's bronze meets the master's
- the transplanted rune is wider than the one it replaced, because the
  donor draws ᛟ wider

**Is advancing to phase 2 justified?** Yes. The method is sound: the
engraving survives, the remnants go, the tooth is untouched, and the
defect that remains - the bronze's crackle - is a property of the two
drawings rather than of the method, and cannot be fixed without
synthesising bronze. Phase 2 should use the same registration and the
same blend, with the crown's ᛞ left for phase 3, where the illuminated
plate will need its own colour and lighting match.

Two things phase 2 will need that phase 1 did not.

The fit is uniform and scaled to the master's rune height, and the
donor does not draw every rune at the master's weight. The sowilo
(20 × 49, against the master's 29 × 60) and the kaunan (28 × 51,
against the master's 49 × 68) are drawn much narrower, so their
transplanted runes will be narrower than the ones they replace. That
is the donor's drawing, and the old carve's edges are covered by the
donor's bronze rather than by the donor's stroke - the same thing that
happened with the Othala.

And the ᚢ has to be kept clear of its tooth. At its fit (×1.22) it
lands 38 × 62, and its tooth runs from x 803 to x 869, so it clears
the edges by eight and twenty-one pixels.

## What was not done

Phases 2 and 3 were not started, as the brief asked. Nothing outside
this one tooth was touched, no application asset or code was changed,
and the donor and the executable in `dist/` are as they were.
