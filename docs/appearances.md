# The appearances — the note on the forehead

The relic can wear three looks, and a fourth that the Third Encounter
gives it.  Before this increment those looks were chosen in the
Awakened Relic's options, in a section called **Appearance**, and the
options also said — in a section called **Rituals** — which rituals
had been found, and could forget them.

**None of that is there now.**  The ordinary options say nothing about
the rituals, the conversation, the appearances, the awakenings or the
resets: before anything has been found, and after.  What is left is
the skull itself.

| | |
|---|---|
| `src/oldskul/skull/forehead.py` | the note's hold: how long, and what cancels it |
| `src/oldskul/skull/appearance_selector.py` | the selector the note opens |
| `src/oldskul/skull/window.py` | the press, the hold, the replay, the resets |
| `src/oldskul/skull/cinematic.py` | the envelope the replays share |
| `src/oldskul/skull/final_transmission.py` | the transmission, as a soundtrack |
| `src/oldskul/skull/assets/skull_relic/skull_layout.json` | the note's own box |
| `scripts/capture_the_appearances.py` | the pictures below |
| `scripts/record_a_replay.py` | records a replay, and measures it |
| `tests/test_skull_appearances.py` | the fifty-two tests of this increment |

---

## The note

The musical note engraved in the middle of the skull's forehead,
between the two forehead runes, is a control.

**Before anything has been found it is only artwork.**  There is no
light on it, the pointer over it is an ordinary pointer, a click on
it does nothing at all, and nothing in any menu says that it is
there.  The player is meant to find the rituals, not to read about
them.

**Once something has been found**, the note says so: it carries a
quiet accent of the relic's own colour, it brightens under the
pointer, the pointer becomes a hand, and **a single click** opens the
selector.

| | |
|---|---|
| A click | the selector opens |
| A press that moves | a drag of the window, as it always was |
| A click before anything is found | nothing at all happens |
| A second click | the selector that is open comes to the front |

The note's box is **measured from the artwork** — (590, 125) to (707,
264) in source-image pixels — and it is in `skull_layout.json` as a
**decorative** region.  That is what keeps it invisible: the layout's
own hit testing never looks for a decorative region, so there is no
hover and no glow to give it away.  The note is found on its own,
through the window's own transformation, so that it is right at every
scale and in every posture.  **The picture is not changed**: the
engraving was already there.

**The light stays inside the engraving.**  It is clipped to the
note's own box, so it cannot reach the runes beside it or the
knotwork around them.  Measured on the pictures below: the note's
box is brighter when it is lit, and the rune beside it is *exactly*
as bright as it was before.

| | the note | the rune beside it |
|---|---|---|
| Nothing found | 102.0 | 84.2 |
| Something found | 107.6 | 84.2 |
| Under the pointer | 114.9 | 84.2 |

![the note, with nothing found](images/appearances/note-inert.png)

![the note, lit](images/appearances/note-lit.png)

![the note, under the pointer](images/appearances/note-hover.png)

**One pulse, once.**  The first time the relic changes into something
new, the note pulses once, so that the player who has just found
something is shown that there is more to find.  It is said once, and
then never again.

---

## The selector

A small dark dialog, with the appearances that have been found:

![the selector with one found](images/appearances/selector-one.png)

![the selector with two found](images/appearances/selector-two.png)

![the selector with three found](images/appearances/selector-three.png)

**Only what has been found is shown.**  There is no list of the
appearances that have not: nothing is locked, nothing is a silhouette,
nothing is a question mark, and nothing is a hint.  A player who has
found one thing is shown that one thing, and no more.

| | |
|---|---|
| Standard | always there |
| Blizzard | once ColdSkul has been found |
| Inferno | once BurnSkul has been found |
| AlienSkul | once the conversation has been won |

Each appearance can be **activated** — put on at once, with no
awakening, without the music being touched, and remembered for the
next time the player is started — or its **awakening can be
replayed**.  The standard look has no awakening to replay.

Opening the selector does not pause the music, and neither does
closing it.

---

## The direct replay

**The ritual is not played.**  The awakening is played on its own, so
that the change can be seen again without the puzzle in the way.
Nothing about the puzzle is touched: no sequence is made, no mistake
is counted, and nothing that was found is taken away.

The replay has the same envelope as the awakening that follows a
ritual, because **it is the same envelope** — the cinematic is the
same object, and there is one fade and not two:

```
idle → fading_out → holding → playing → settling → fading_in → idle
```

| | |
|---|---|
| 400 ms | the music is faded out and paused |
| 250 ms | the skull is held still and dark |
| the soundtrack | `coldskul-awakening-v4.wav`, `burnskul-awakening.wav`, `final-transmission.wav` |
| 600 ms | the relic settles into the appearance |
| 400 ms | the music is faded back in, where it was paused |

**The Third Encounter's replay begins the Final Transmission itself.**
There is no secret to recognise, no First Contact and no four rounds:
the transmission is started where the encounter would have started it,
and the **1.75 seconds of silence** in the middle of it is still there.

The relic goes back to the standard look while the replay runs, so
that the change can be seen even when the appearance being replayed is
the one it is already wearing.  If the replay is called off, the look
the relic was wearing before is put back, and nothing is left half
changed.  If it finishes, the appearance is the one that is worn, and
it is remembered.

**The player can stop any of it.**  A stop, a pause, a change of
track, a quit or a change of presentation calls the replay off: the
soundtrack stops, the gain goes back, the relic goes back to its look,
everything that was found is still found, and **the music is not
started again** — the player's own command comes first.

A replay can be played again straight away, without the player being
started again.

---

## The resets

Both of them are in the **developer's panel**, and not in the ordinary
options: a reset of the secrets is not an ordinary thing to have in
the open.

| | |
|---|---|
| **Reset puzzle attempts** | gives up on the attempt and clears the failure state.  What has been found is **not** taken away, and neither is the look the relic is wearing. |
| **Reset All Secrets** | asks first, and then takes back the two rituals, the conversation and the looks they gave.  The relic goes back to the standard look, and the note does nothing again until something is found afresh. |

Neither of them touches the music, the playlists, the volume, the
developer's difficulty settings or the ordinary preferences.

---

## What the ordinary options do not say

The Awakened Relic's options are for the relic's light and its
movement, and for the sound of the engraving.  They contain no visible
reference to ColdSkul, BurnSkul, AlienSkul, the hidden rituals, the
secret progress, the cinematic replay or the Easter-egg resets — before
anything has been found, or after.

The developer's tools were in the options once; they are in the
developer's **panel** now, with the difficulty controls.  The panel is
opened by `Ctrl+Shift+F12` whenever the Skull Relic window has the
focus: there is no environment variable to set, nothing to install
and nothing to write down, and nothing in the ordinary interface says
that the key is there.

---

## The recording

`scripts/record_a_replay.py` records a replay the way the player
records one, and then **decodes the audio and measures it**.  A file
with a sound track in it is not enough: what has to be true is that
the music faded out, that the soundtrack is where the recorder said it
would be, that no music is under it, that the music came back
afterwards, and — for the Final Transmission — that the silence in the
middle of it is still silent.

| | the music before | the music under it | the music after | the silence |
|---|---|---|---|---|
| ColdSkul | 4563 | 4 | 2056 | — |
| BurnSkul | 4521 | 9 | 2140 | — |
| The Final Transmission | 4484 | 21 | 2017 | 0.0000 |

The recordings are in `docs/images/appearances/`:

| | |
|---|---|
| `replay-coldskul.mp4` | the Blizzard awakening, replayed on its own |
| `replay-burnskul.mp4` | the Inferno awakening, replayed on its own |
| `replay-thirdencounter.mp4` | the Final Transmission, replayed on its own |

---

## The picture, and the frames

**The artwork is byte-identical**: `skull_base.png` is
`072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9`,
and there is a test that says so.

Adding the note has moved nothing else: every rune is still found
exactly where it was, the jaw's light is still kept inside the skull,
the eyes still light from their own channel, the volume dial still
lights on hover, the sliders and the heart are as they were, the
pitched frame is still cleared before it is painted, and all four
looks are still drawn.

Painting frames does not make a large allocation, and does not hold
on to one: there is a test that measures it.
