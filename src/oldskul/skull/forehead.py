"""The forehead's musical note: the concealed appearance control.

The note is engraved in the middle of the skull's forehead, between
the two forehead runes.  Nothing about it is said anywhere: it is not
in a menu and it has no tooltip.

**Before anything has been found it is only artwork.**  There is no
light on it, the pointer over it is an ordinary pointer, and a click
on it does nothing at all.  The player is meant to find the rituals,
not to read about them.

**Once something has been found** the note is a control: it carries a
quiet accent of the relic's own colour, it brightens under the
pointer, the pointer becomes a hand, and a single click opens the
appearance selector.  The first time the relic changes into something
new, the note pulses once, so that the player who has just found
something is shown that there is more to find.

**The note's box is measured from the artwork**, in source-image
pixels - the same space the runes are measured in - and it is tested
through the window's own transformation, so that it is right at every
scale and at every pitch.  The artwork itself is not changed, and the
light on the note is kept inside the engraving, so that it cannot
spill onto the runes beside it or the knotwork around them.
"""

from __future__ import annotations

#: The region's name in ``skull_layout.json``.
#:
#: The region is decorative: it is neither a control nor a drag
#: region, so the layout's own hit testing never finds it.  The note is
#: found on its own, and only when it is wanted.
NOTE_REGION = "forehead_note"

#: How brightly the note is lit once something has been found, 0..1.
#:
#: It is an accent and not a lamp: the engraving is there to be seen,
#: and it is lit just enough to be different from the metal around it.
ACCENT_STRENGTH = 0.22

#: How brightly it is lit under the pointer, 0..1.
HOVER_STRENGTH = 0.50

#: How brightly the discovery pulse lights it, 0..1.
PULSE_STRENGTH = 0.85

#: How long the discovery pulse lasts, in seconds.
PULSE_SECONDS = 2.0
