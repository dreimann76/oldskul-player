# The rune rituals

The relic carries nine runes: seven along the jaw and two on the
forehead. They are cut into the artwork that ships, and they were
always going to be more than decoration. This is the first playable
version of the two hidden rituals that hang on them.

- **ColdSkul — The Frost Ritual.** A beginning. The skull shows a
  pattern of runes and asks for it back, and then asks for a pattern
  of the forehead runes.
- **BurnSkul — The Ember Ritual.** The same shape, but the pattern
  is shown backwards, and the last stage asks for one thing in terms
  of another: the forehead runes stand for runes of the jaw.

Neither ritual is advertised. The player finds them by holding a rune,
and the interface says nothing about them until one has been found.

> This is a prototype. It has no finished palette, no cinematic
> transformation, and no third ritual. The Third Encounter is a later
> increment.

---

## 1. How it is put together

The design rule is that the *behaviour* of a ritual knows nothing
about pictures or sound. It is told what the player did and how much
time has passed, and it says what should be lit and what should be
played. The window draws and plays what it is told.

```
     the pointer                 the controller                 the window
  ┌──────────────┐        ┌───────────────────┐        ┌──────────────────┐
  │ a rune was   │───────▶│ what is happening │───────▶│ what to paint    │
  │ pressed      │        │ and what is wanted│        │ and what to play │
  │ a rune was   │        │                   │        │                  │
  │ held         │        │                   │        │                  │
  └──────────────┘        └───────────────────┘        └──────────────────┘
       window.py             puzzle_controller.py          window.py
```

### The files

| File | What it is |
|---|---|
| `src/oldskul/skull/rune_regions.py` | Where the nine runes are and which one is which. The boxes were measured from the production PNG, in source-image pixels, so they scale with the artwork and go through the same transforms as the rest of the hit testing. |
| `src/oldskul/skull/puzzles.py` | The two rituals as **data**: the stages, the sequences, the timings, the colours. Nothing here draws or plays anything. |
| `src/oldskul/skull/puzzle_controller.py` | The **state machine**. No Qt at all: it is given the seconds that have passed and told about presses and holds, and it reports which runes are lit and which sounds should be made. |
| `src/oldskul/skull/rune_sounds.py` | The tones. They are **generated**, not recorded: a metallic tap is a few partials with a fast decay, and the pitches are in a table. |
| `src/oldskul/skull/rune_lighting.py` | The light. It is shaped from the artwork's own ink, so a rune lights up rather than the box around it. |
| `src/oldskul/skull/puzzle_dev.py` | The developer's tools. Behind the developer's panel, and not in the ordinary interface. |
| `src/oldskul/skull/options_dialog.py` | The Rituals section: replay either ritual, forget everything, and the runes' own volume. Shown only once a ritual has been found. |
| `scripts/capture_rituals.py` | Writes the pictures in `docs/images/rituals`, offscreen. |

### The states

| State | What is happening |
|---|---|
| `idle` | Nothing. Holding the initiating rune of a ritual starts it. |
| `initiating` | The sweep along the jaw. |
| `clue` | The skull is demonstrating the pattern. A press during this is ignored. |
| `awaiting` | The player is entering the pattern. |
| `correct` | A right answer, briefly. |
| `wrong` | A wrong answer, briefly. **Only the current sequence is reset**; the stage and the stages before it are not. |
| `stage_complete` | The stage is done. |
| `puzzle_complete` | The whole ritual is done. |

---

## 2. What the player does

| The player does | And the ritual |
|---|---|
| touches a rune | hears a short metallic click |
| holds the leftmost jaw rune for a second | starts **ColdSkul** |
| holds the rightmost jaw rune for a second | starts **BurnSkul** |
| taps a rune while a pattern is wanted | enters it |
| holds the initiating rune during a ritual | sees the clue again — and the hold is *not* counted as an answer |

The two Laguz runes are told apart by their position: the second rune
of the word is on the left, the seventh on the right.

### The two rituals

**ColdSkul — The Frost Ritual** (initiated by jaw rune 1)

1. *Awakening* — the jaw shows runes 2, 4 and 6; the player gives
   them back.
2. *The Echo* — the jaw shows runes 1, 3 and 5; the player gives
   them back.  These are three runes the first stage did not use.
3. *The Frozen Seal* — the forehead shows Raidho, Dagaz, Raidho,
   Dagaz; the player gives that back on the forehead.

**BurnSkul — The Ember Ritual** (initiated by jaw rune 7)

1. *The Reverse Flame* — the jaw shows runes 6, 3, 5 and 2, and the
   player gives them back **the other way round**: 2, 5, 3, 6.
2. *The Reading Flames* — the jaw shows runes 2, 4, 5 and 6, each
   burning at its own level, and then shows all four together. The
   player gives them back **from the dimmest to the brightest**:
   5, 2, 6, 4.
3. *The Twin Seal* — the forehead shows Raidho, Dagaz, Dagaz, Raidho,
   and says that Raidho stands for jaw rune 2 and Dagaz for jaw rune
   7. The player enters them in jaw runes: 2, 7, 7, 2.

### What the player has to work out for themselves

- The player is shown a pattern and asked for it back — the pattern is
  the clue, and nothing is written down.
- BurnSkul's first stage is the pattern backwards, and the forward
  order is wrong. The skull does not say so — a band of light runs
  backwards across the four runes, and the mistake is answered with
  the damped metallic sound of a wrong entry.
- BurnSkul's second stage is read by its light: four runes burn at
  four different levels, and the player has to work out which is the
  dimmest and give them back from there.
- The third stage of BurnSkul is a translation: the forehead runes
  stand for jaw runes, and the player has to work out which is which
  from the demonstration.

---

## 3. The light

The artwork is never changed. It is the picture that ships, and the
runes are already cut into it, so the light is painted **over** the
picture rather than cut into it.

The shape of the light is the shape of the rune, taken from the
artwork's own ink: the cut is dark and the bronze around it is
bright, so the ink in a rune's box is the glyph itself. The ink is
then broken into the separate shapes it makes, and the shapes that run
off the edge of the box are thrown away — those are the dark behind
the tooth, not the rune.

One rune is different. The donor's Dagaz on the crown was transplanted
and is drawn **in light** rather than cut, so it is tinted rather than
lit, and the data says so.

The light is clipped to the skull's silhouette, so a halo never falls
off the edge of the picture into the air behind it.

![The jaw rune lit](images/rituals/03-a-jaw-rune-lit.png)

![The forehead rune lit](images/rituals/04-a-forehead-rune-lit.png)

![The end of a ritual](images/rituals/05-the-end-of-a-ritual.png)

### The two runes on the crown

The crown carries two runes, one on each side of the musical note that
sits between them: **Raidho on the upper left** and **Dagaz on the
upper right**. The crown is symmetrical about the note — the note,
then a pair of strokes, then the rune — and the strokes are ornament,
not a rune.

That is worth saying plainly, because the ornament is where Raidho
was first looked for, and lighting the ornament instead of the letter
is a thing that happened and was fixed. The two are now told apart by
the artwork itself rather than by hand: the runes are found by the
shape of their own ink, in boxes measured from the shipped picture.

The picture below is the crown at the artwork's own size — one window
pixel to one artwork pixel — so that the engraving can be read. The
Raidho is the **ᚱ** at the upper left, and it is the one that is lit.

![Raidho lit, at the artwork's own size](images/rituals/11-the-crown-raidho-lit-large.png)

And the Dagaz is the **ᛞ** at the upper right, which is drawn in
light rather than cut, and so is tinted rather than lit:

![Dagaz lit, at the artwork's own size](images/rituals/12-the-crown-dagaz-lit-large.png)

At the size the player actually draws the relic, the same two:

![Raidho lit](images/rituals/09-the-crown-raidho-lit.png)

![Dagaz lit](images/rituals/10-the-crown-dagaz-lit.png)

### Before and after

The correction kept. The picture on the left is the artwork's own
engraving — the Raidho before anything was lit, with the ornament
strokes that were mistaken for it — and the picture on the right is
the same engraving with the corrected rune light on it.

![Before](images/rituals/13-raidho-before.png)

![After](images/rituals/13-raidho-after.png)

---

## 4. The sounds

The tones are generated, not recorded, so that they can be changed
while the rituals are being played with. A struck metal is a note
with three overtones that are not in step with each other; ColdSkul's
are bright and bell-like, BurnSkul's are low and heavy.

- The seven jaw runes have seven different notes, on a pentatonic
  ladder, so that any two of them together sound like they belong
  together — which matters, because the player is going to be playing
  them in sequences.
- The forehead runes have notes of their own.
- A right entry is a short resonant tone; a wrong entry is damped,
  lower than anything else; the end of a ritual is a short cascade.
- The level is *Medium* by default, and the runes' sounds have their
  own volume and their own mute, separate from the music.

They are played through Qt's own sound effects, which have their own
audio output. **Nothing the rituals do can be heard in the music, and
the music cannot be heard in the rituals.** One effect is made per
sound and kept, so that fifty quick clicks are one effect being
restarted, not fifty effects and fifty devices.

Every sound has a visual equivalent: a sound means a rune is lit, and
a rune that is lit can be seen.

---

## 5. What is remembered

| Setting | Meaning |
|---|---|
| `coldskul_unlocked` | ColdSkul has been found. |
| `burnskul_unlocked` | BurnSkul has been found. |
| `relic_mode` | The look the relic is wearing: `standard`, `coldskul` or `burnskul`. |
| `rune_sounds_enabled` | The runes' sounds are on. |
| `rune_sounds_level` | `off`, `low`, `medium` or `high`. |

The Rituals section of the Awakened Relic's options is **gone**.  The
ordinary options say nothing about the rituals, and the ritual that
has been found is not offered there.

**A ritual is played through the skull itself**, and the ritual that
has been found is not listed in any menu.  What the player is given
instead is the **forehead note**: the musical note engraved between
the two forehead runes, which does nothing at all until something has
been found, and which then opens the selector for the looks that have
been found.  That is in `docs/appearances.md`.

The two resets — giving up on the attempts, and taking every secret
back — are in the developer's panel, and the second one asks first.

---

## 6. The developer's tools

The developer's **panel** — opened by `Ctrl+Shift+F12` whenever
the Skull Relic window has the focus — has the tools: start a ritual,
jump to a stage,
show the clue again, say where the ritual has got to, show the end of
a ritual without playing it, and preview an awakening.

The tools used to be in the options dialog as well, behind a
*Developer tools* switch.  They are **not** there now: the ordinary
options say nothing about the rituals, and the panel is the one place
that does.

The tools are a thin skin over the controller: they do not decide
anything, they only ask the controller to do what it already knows how
to do.

### The music and the awakening

The awakening takes the music away: it fades it out and stops it, so
that the horn is heard on its own.  A **stop, a pause or a change of
track** during the awakening ends it — the player has said no, and no
is taken at once.

A **play** is a different thing.  The relic took the music away, so a
player who asks for it back is asking for what the relic took, and
not saying no to the relic.  The music comes back, at the level it
was at, and the awakening goes on: the transformation is a reward
that has already been earned, and it is not thrown away because the
player wanted their music.

---

## 7. What this is not

- Not the finished ColdSkul or BurnSkul palette, and no cinematic
  transformation of the skull.
- Not a general puzzle editor. The two rituals are two tables of data.
- Not the Third Encounter.
- Not a change to the artwork: the production PNG is byte-identical,
  and nothing in the build regenerates it.

The awkward parts, honestly:

- The forehead's Raidho is drawn with a rim light in the artwork, so
  one of its three strokes is brighter than the others and takes the
  light more faintly than its neighbours.
- The crown's Dagaz is tinted rather than lit, because it is drawn in
  light to begin with and there is nothing to add light to.
- The rites of the runes are told apart by position, not by sound:
  the second rune of the word and the seventh are both Laguz, and
  they sound the same.
