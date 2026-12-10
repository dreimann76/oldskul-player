# Ritual balancing — Release 1

This is the increment that sets the difficulty of the three hidden
rituals for the release.  It changes what the player is asked to do,
and nothing else: the artwork, the sounds, the awakenings and the
skins are all as they were.

---

## ColdSkul — the second stage

ColdSkul is meant to be the easy one, so its second stage was still
a repetition of its first: the same three runes, in the same order.
The second stage now asks for three runes that the first stage does
not use.

| | runes |
|---|---|
| stage one, "Awakening" | jaw2, jaw4, jaw6 |
| stage two, "The Echo" | jaw1, jaw3, jaw5 |

The four jaw runes stage one leaves alone are jaw1, jaw3, jaw5 and
jaw7, and the stage takes three of them.  **jaw7 is left out**,
because jaw7 is the rune that starts BurnSkul: a stage that asks for
a rune which starts a different ritual is a trap, and holding it
would take the player out of ColdSkul and into the Ember Ritual.

The order is the same order the runes were demonstrated in.  The stage
is still an order and not a reversal, and the third stage — the
forehead — is untouched.

---

## BurnSkul — the three stages

BurnSkul is meant to be harder than ColdSkul, and to be different
from it.  It now has three stages that are three different kinds of
question.

### Stage one, "The Reverse Flame"

The skull shows four runes and asks for them **backwards**.

**The defect.**  The stage used to finish by itself.  The cause was
not an input leak: it was that the stage was declared with
`awaits_input=False`.  A stage with that flag is a stage the player
only watches — the controller's `_advance_step` finishes it the moment
its demonstration is over, and nothing the player does can change
that.  The old first stage ("The Hidden Ember") was one of those, so
BurnSkul began with a stage that nobody had to play, and the
reversal was a second stage.

**The fix** is that the first stage is now the reversal, and it waits
for the player like any other stage.  The four runes and the order
they are demonstrated in are exactly the ones that were there:

```
shown:   jaw6  jaw3  jaw5  jaw2
wanted:  jaw2  jaw5  jaw3  jaw6
```

The initiation is untouched.  A hold starts the ritual and a tap
answers it, and the hold is never an answer: the controller only
takes presses while it is *awaiting*, and the hold that starts a
ritual has already been consumed by the time the player lets go.  The
old "The Reversal" stage is gone — it was the same question, asked
one stage later.

**The sign that it is backwards.**  The player is not told anything.
After the four runes have been demonstrated, a band of light runs
**right to left across them** — the band that opens a ritual, over the
four runes rather than over the whole jaw.  It is the way BurnSkul's
own opening sweep runs, and the other way round from ColdSkul's: the
ritual that runs its light backwards is the ritual whose answers run
backwards too.

### Stage two, "The Reading Flames"

A stage that is read by its light.  Four runes burn at four different
levels, and the player has to give them back from the dimmest to the
brightest.

| rank | rune | how it burns |
|---:|---|---|
| 1 | jaw5 | dim, deep crimson |
| 2 | jaw2 | a stronger, darker red |
| 3 | jaw6 | bright orange-red |
| 4 | jaw4 | bright amber |

The runes are **jaw2, jaw4, jaw5 and jaw6** — the ones that are
neither ritual's initiating rune, for the same reason jaw7 is left out
of ColdSkul's second stage.  jaw3 is left out as well, so that the
two rituals' second stages share only one rune.

They are demonstrated **from the left**, in the order they sit on the
jaw, and the ranks along the jaw are then **2, 4, 1, 3**:

```
along the jaw:   jaw2   jaw4   jaw5   jaw6
the rank:         2      4      1      3
```

So the answer is neither the order they were shown in nor its
reverse, and it is not the left-to-right order either.  The answer is
the runes from the dimmest to the brightest:

```
wanted:  jaw5  jaw2  jaw6  jaw4
```

**How the stage is shown.**  Each rune is lit on its own, at its own
level, from the left.  Then all four are lit together, each at its own
level, for a moment long enough to compare them — that moment is
silent, so that the comparison is not helped along by the sound.

**How it is read.**  The light of a rune of this stage is kept close to
the rune: the bloom of an ordinary rune reaches far enough to touch
its neighbour, and four levels that touch each other are four levels
that cannot be told apart.  The light of the *engraving* is the same
light every other rune in the relic uses — the artwork is not changed,
and the production PNG is byte-identical.

**It is fixed.**  The same four runes burn at the same four levels
every time the stage is played, and a clue that is shown again shows
exactly the same thing.  The levels are the table `FLAME_RANKS` in
`puzzles.py`, and there is one of them.

### Stage three, "The Twin Seal"

**Unchanged.**  The forehead runes are asked for in jaw runes, with
the same mapping, the same timing and the same difficulty.

---

## The Third Encounter — the shipping difficulty

| round | runes |
|---:|---:|
| 1 | 4 |
| 2 | 5 |
| 3 | 6 |
| 4 | 7 |

**Five mistakes** are forgiven.

These are the numbers in `encounter.py` — `ROUND_LENGTHS` and
`FAILURES_ALLOWED` — and they are also the defaults in the
developer's panel, so that a fresh installation is played at them.

**A developer's own settings are not overwritten.**  The numbers the
panel shows come from `developer.json`, and a file that has the old
numbers in it keeps them: the file is the developer's own bench, and
an upgrade does not reach into it.  **Reset to Defaults** puts the
new numbers back, because the reset clears the file's values and the
defaults are what is left.

Nothing else about the encounter has changed: the secret, the
recognition, the colours, the clock, the moment between the rounds,
the failure and retry, the Final Transmission and AlienSkul are all
as they were.

---

## The ColdSkul hint

Before ColdSkul has been found, the leftmost rune of the jaw is
ordinary bronze like the rest of them, and nothing says where to hold.

After the player has **tapped three of the jaw's runes**, that rune
flashes in an **icy cyan**: two hundred milliseconds to come up, a
second at its brightest, and a slow fade out.  If ColdSkul is still
not found, the hint comes back after **seven more** taps, and after
that every seven.

**What is counted.**  Deliberate taps on a jaw rune: a press and a
release, and not a hold.  A click that is part of a ritual, of the
encounter or of a cinematic is not counted, and neither is a click
made by the developer's tools.

**What stops it.**  Once ColdSkul has been found, the hint is never
given again.

**While the rune is held** there is a faint cyan on it, so that the
player can see that the hold has been noticed.  The hold is what
starts the ritual, and it is unchanged: the same rune, for the same
second, and the same sweep afterwards.

The light is the relic's own light over the engraving that is already
there, with a short bloom so that it stays on the rune.

The hint can be switched off altogether with `OLDSKUL_HINT=0`, which
is how the scripts that click the runes for their own reasons keep it
out of what they show.

---

## The pictures

`scripts/capture_the_flames.py` writes them to `docs/images/flames`:

| | |
|---|---|
| `01-…` | BurnSkul's first stage as it was, finishing by itself |
| `02-…` | BurnSkul's first stage as it is now, waiting for an answer |
| `03-…` | the reading stage, one rune at a time, from the left |
| `04-…` | the reading stage, all four at their own levels |
| `05-…` | the reading stage answered, from the dimmest to the brightest |
| `06-…` | the ColdSkul hint |

They are at the size the player sees the relic at.  The script prints
the artwork's hash before and after, and it is the same hash.

It also prints what the ritual was doing, with nothing entered:

```
the old ritual, with nothing entered: state: clue; ... stage 2: The Reversal; ...
the new ritual, with nothing entered: state: awaiting; ... stage 1: The Reverse Flame; ...
```

The old one had moved on to its second stage by itself.  The new one
is still on its first, waiting for an answer.
