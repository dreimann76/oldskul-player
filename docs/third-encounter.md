# The Third Encounter

The third ritual is not like the other two.  ColdSkul and BurnSkul are
started by **holding** a rune, and the interface says so the moment
you do it.  The Third Encounter is started by **playing** five notes in
a row, in an order nothing tells you about, and there is no sign of it
anywhere until three of the notes have been right.

This is the documentation for **the first increment**: the secret, the
first contact, and the conversation.  The permanent AlienSkul look and
the final cinematic are the second increment, and are not here.

| | |
|---|---|
| `src/oldskul/skull/encounter.py` | the whole encounter: the secret, the voice, the conversation |
| `src/oldskul/audio/voice.py` | the relic's voice, and the feeding of it to the analyser |
| `src/oldskul/skull/window.py` | the wiring: the tap, the look, the recorder |
| `src/oldskul/skull/palette.py` | the look the relic wears while it lasts |
| `src/oldskul/skull/rune_sounds.py` | the two voices, beside the rune sounds |
| `tests/test_skull_encounter.py` | the controller's forty-six tests |
| `tests/test_skull_encounter_window.py` | the nine tests that go through the window |
| `tests/test_skull_encounter_options.py` | the seven tests of the difficulty's controls |
| `docs/final-transmission.md` | the second increment: the reward for winning |
| `src/oldskul/skull/final_transmission.py` | the Final Transmission: the soundtrack and the sight |
| `tests/test_skull_final_transmission.py` | the twenty-two tests of the reward |
| `scripts/play_the_encounter.py` | plays it through, and records it |
| `scripts/check_the_encounter_recording.py` | looks inside the recording, and measures it |
| `scripts/probe_the_encounter.py` | plays it **inside the frozen build** |
| `experiments/third-encounter/` | where the voices came from |

---

## Nothing is announced

There is no tooltip, no cursor change, no menu entry, no sound for a
wrong guess and nothing in the options.  The relic's own light is the
only sign, and the sign only appears once three notes have been right:

| The note | What happens |
|---|---|
| the first | nothing.  A rune that is touched does what it always does |
| the second | nothing |
| the third | a **faint** green on that rune — faint on purpose, because a player who has found three notes by accident should not be sure of anything yet |
| the fourth | a stronger green |
| the fifth | the whole jaw, and the encounter begins |

A note that is wrong breaks the fragment, and **says nothing**.  There
is no error sound and no change of colour: the relic goes back to
listening.

A fragment that could still begin the secret is **kept**.  A player
who stumbles into the melody, puts one note in the wrong place and
comes back to it does not have to start again from the beginning.

The secret itself is five jaw positions — **3, 4, 5, 2, 1** — which
are the notes D5, E5, C5, C4, G4.  The same five notes an octave
below are what the First Contact answers with.

---

## The first contact

The fifth note stops the music.  It does not stop it dead: the music
fades out over **0.40 s**, is paused where it was, and the skull is
held dark and silent for **0.25 s**.  Then the relic answers.

* The music is faded with a **gain**, not with the volume, so the level
  the player chose is never changed and never has to be put back.
* The pause is the player's own pause, so the position, the queue and
  the shuffle state are untouched.
* The music is put back **where it actually stopped**, not where the
  fade began — the fade takes time and the music keeps playing through
  it, so putting it back at the old place would play the last of the
  fade a second time.
* The music comes back with a **fade of its own**, over the same
  0.40 s, with the same curve the fade out has.  The recording fades
  the music in over the same 0.40 s, so the recording and the live
  playback are the same thing — which they were not, at first: the
  recorder faded the music in and the live music came back at full
  level.

The music is put back when the **encounter** ends — the conversation
won, or the link lost — and **not** when the player says otherwise.
A player who pauses or stops the music during an encounter ends it,
and the music stays where the player put it: the player's own command
comes first, and the relic does not start the music again under it.

A music that was **not playing** when the encounter began is left
alone: it is not started, and it is not paused.

The voice is a **sound effect**, like the rune sounds, so it sounds
over the music without disturbing it and follows the level the sound
effects are set to.

**The voice is fed to the music's own analyser.**  The music has
stopped, so the analyser's own input is silent, and the eyes are meant
to answer the voice that is sounding.  The samples at the voice's own
position are handed to the analyser's channel input and the analyser
does exactly the work it does for the music.  There is no second
analyser, no second set of eyes, and **nothing is captured from the
sound card**.

---

## The conversation

The skull shows a sequence of runes, one at a time, each in **its own
colour**, and the player has to give it back.  Four rounds:

| | Runes | |
|---|---|---|
| 1 | 6 | long enough to be a pattern and short enough to be held in the head |
| 2 | 7 | |
| 3 | 8 | |
| 4 | 10 | not holdable in the head |

**Seven colours**, one for each jaw position, that can be told apart
at a glance, in a row, and against a skull that is almost black:

| | | | | | | |
|---|---|---|---|---|---|---|
| 1 amber | 2 cyan | 3 violet | 4 lime | 5 rose | 6 cobalt | 7 orange-red |

A rune keeps its place, its symbol and its note whatever colour it is
lit in: the colour is the rune's **identity** in the conversation, not
a change of rune.

**The rules of the sequence** are in one place, `make_sequence()`:

* the same note is never played three times in a row;
* a jump of three or more across the jaw happens every fourth note, so
  that the sequence cannot be guessed by sliding along the jaw;
* a note may be repeated, because the player has to be able to hear a
  repeat as a repeat.

**The demonstration** is the shofar at the same pitch as the note, so
that the note the player is shown and the note the player gives are the
same note in two voices.  The **answer** is the bronze bell the rune
makes when it is touched — the encounter asks for no sound of its own
there, or every answer would sound twice.

**Mistakes.**  A wrong answer, or running out of time — the player has
**3.0 s** between runes, and every right answer buys more — is a
failure: the eyes flinch, the damped knock sounds, and **the same
sequence is shown again**.  A different sequence would be a different
question.

**Two failures end the encounter.**  The link is lost: the relic's own
voice gives up, the lights go out, the music comes back, and the relic
goes back to what it was.  Nothing that was unlocked is taken away —
and in this increment nothing is unlocked at all.

---

## The look, while it lasts

While the encounter is under way the relic is wearing a look it does
not otherwise have: the bronze is graded almost to nothing, the key is
an eerie emerald, the eyes are lit in that emerald rather than in the
music's spectrum, and the relic itself goes **dark** — thirty per cent
of its light — because the music has stopped and it is listening to
something else.

**The look is not offered.**  It is not in the options, it is not in
`MODES`, and it is not in `PALETTES`: it is a look the relic *wears*
for as long as the conversation lasts, and then it goes back to what it
was.  A player who never finds the secret never sees it.

---

## Starting again

**An attempt is the secret, the first contact and the conversation**,
and everything an attempt leaves behind belongs to that attempt alone.
The voice's flags, the failures, the round, the sequences, the steps,
the timeouts and the eyes are all put back to nothing when the next
attempt begins.

This is not tidiness.  A flag left behind is a flag that says
something untrue about the attempt that follows, and the voice's flag
was the one that mattered most: **a voice that had already sounded
once would never sound again**, and the encounter would wait for a
voice that was never going to come.

That is exactly what happened, and it was found by playing:

> The encounter was lost, the secret was played again, the green grew
> — and the encounter never started.  The relic was dark and green and
> nothing ever happened.

The green grows whether the encounter starts or not, so **the green is
not the test**.  The test is that the relic *answers* a second time,
and that the conversation begins.

The encounter can be started again after:

| | |
|---|---|
| two wrong answers | the link is lost |
| two run-outs of time | the link is lost |
| one wrong answer and one run-out of time | the link is lost |
| a cancellation — stop, next, previous, pause | the encounter is over |
| a play — the player asking for the music back | the encounter is over, and the music is there |
| the four rounds won | the conversation is over |

and it can be failed and tried again as often as the player likes.

**A player who asks for the music during an encounter gets it.**  The
encounter stops the music, so a player who presses play is asking for
what the relic took, and the encounter gives way: the conversation is
over and the music is playing.  The encounter can be started again
afterwards, in the same way as after any other ending.

**The failures are counted from zero in every attempt.**  They belong
to the attempt and not to the player: an attempt that had already
spent its two mistakes would be lost at its first one.

**What the conversation is worth is the second increment.**  When the
last round is answered, the relic says the last thing it has to say
and it changes while it says it: the Final Transmission, and
AlienSkul for good.  It is in `docs/final-transmission.md`.

**A window that goes away ends the encounter and gives the music
back.**  The presentation swap closes the old window and brings up a
new one, and the encounter that stopped the music is going away with
it — so the music is given back, or it would stay stopped for good.
It comes back **at the level it was at**: the window that would have
run the fade is going away with the encounter, and a music left silent
with nobody to bring it up is worse than one that comes back at full
level.

**The encounter gives back the music it stopped, and no other music.**
The music is put back only if it is still paused where the encounter
left it: a music the player has stopped since, or one the player is
shutting down, is left stopped.

Nothing accumulates over the attempts: the encounter's voices are
**kept**, not remade, and the window's timers, its signals and its
analyser are the ones it always had.

---

## The rules are in one place

Every difficulty number, colour and timing is a module-level constant
in `encounter.py`, and nothing about them is spread across the game:

| | |
|---|---|
| `RECOGNITION` | the secret, as jaw positions |
| `RECOGNITION_TIMEOUT` | 3.5 s — how long a fragment of the secret waits |
| `FADE_SECONDS`, `HOLD_SECONDS` | the music's fade, and the hold before the voice |
| `FADE_IN` | the fade the music comes back with |
| `ROUND_LENGTHS` | 4, 5, 6, 7 — the **default** rounds |
| `INPUT_TIMEOUT` | 3.0 s between runes |
| `FAILURES_ALLOWED` | 5 — the **default** number of mistakes |
| `DEMO_STEP_SECONDS`, `DEMO_GAP_SECONDS` | the demonstration's rhythm |
| `ANSWER_FLASH_SECONDS`, `ERROR_FLASH_SECONDS` | how long a rune burns, and how long the eyes flinch |
| `RUNE_COLOURS` | the seven colours, by jaw position |
| `EMERALD` | the encounter's own light |

The controller keeps **no** pictures and **no** sound: it says which
runes should be lit and what should sound, and the window draws and
plays.  That is the same bargain the puzzle controller keeps, and it
is why the whole of the encounter can be tested with no window, no
artwork and no sound card.

---

## The difficulty

**The rounds and the number of mistakes are not written into the
game.**  They are the encounter's own two numbers, and they may be
changed while the game is running:

```python
encounter.round_lengths = "8, 9, 10, 12"   # or a sequence of numbers
encounter.failures_allowed = "4"          # or a number
```

The defaults are the constants above, and the numbers are checked
before they are used: a round needs at least one rune and at most
thirty, there has to be at least one round, and the mistakes must be
between zero and twenty.  Nonsense is refused with a message that
says what was wrong, and the difficulty is left as it was.

**A round's sequence is made when its round is reached** and not all
at once, so a difficulty changed in the middle of a conversation is
the difficulty the rounds still to come are played at.  The round
*being played* is left alone: the player may be part way through it,
and a round that changes under the player's hands is not a round.

**The number of mistakes takes effect at once.**  A conversation that
is one mistake from being lost can be given another.

The difficulty is the **list** of the rounds, so the number of rounds
is the number of lengths: `4, 5, 6, 7` is four rounds, and `3, 4` is
two.

### Where it is changed

The developer's **panel** — opened by `Ctrl+Shift+F12` whenever
the Skull Relic window has the focus — has all three rituals'
settings in it, and it is in `docs/developer-panel.md`.  The encounter's rounds
and mistakes are two of its knobs:

```
The encounter's rounds   [ 4, 5, 6, 7 ] [Set]
The encounter's mistakes [ 5 ]            [Set]
```

The panel is not part of the ordinary interface: a player is not shown
the rounds, and cannot change them.  The encounter's rules are not
advertised.  The ordinary options do not have the developer's tools in
them either — they used to, behind a switch; the panel is the one
place that has them now.

There is one way in:

- **The key.**  `Ctrl+Shift+F12`, with the Skull Relic window
  focused.  There is no environment variable to set and nothing to
  install; the key is the whole of the gate, and nothing in the
  ordinary interface says that it is there.

```powershell
.\dist\oldskul.exe
```

The script `scripts/play_the_encounter.py` takes the same numbers on
the command line, which is the way to play a demonstration at a
particular difficulty:

```
.\.venv\Scripts\python.exe scripts\play_the_encounter.py --rounds 8,9,10,12 --mistakes 4
```

### Seeing the transmission again

Once the conversation has been won, the **Final Transmission can be
played again on its own**, without the conversation being played at
all: the note engraved in the skull's forehead opens the appearance
selector, and the AlienSkul look's awakening can be replayed from
there.  The transmission begins where the encounter would have begun
it, the music is faded out and brought back in the same way, and the
1.75 seconds of silence in the middle of it is still there.  It is in
`docs/appearances.md`.

---

## What the recorder does with it

The recorder is told about the encounter, in the same way it is told
about an awakening, and the transitions are **announced** rather than
inferred — a recorder that watches the playback position cannot see a
fade that is happening, only one that has happened.

| | |
|---|---|
| The music | Two pieces: the first up to the fade, the second from where it was put back — each delayed to where it belongs, so the recording's music is continuous across the encounter |
| The fade out | Over the last 0.4 s of the first piece |
| The fade in | Over the first 0.4 s of the second piece |
| The voice | As an ordinary sound: the file in the package, at the moment it began to sound, at the level it sounded at, and for as long as it was heard |
| The demonstration and the answers | The rune sounds, through the same path as every other rune sound |

**The recorder was told about the rune sounds by the window, not by the
controller.**  The first version of the prototype called the recorder
directly, and the demonstration's shofars and the answers' bells were
missing from the recording — the window is what reports the rune
sounds, and it only does so while a recording is running.

---

## The measurements

The prototype plays the encounter through the **real window** — the
same paint path, the same controller, the same recorder — and records
it the way the player records one.  The recording is then looked
inside, and what is in it is **measured**, not assumed: a stream that
is the right length can be silent from end to end.

```
.\.venv\Scripts\python.exe scripts\play_the_encounter.py
.\.venv\Scripts\python.exe scripts\play_the_encounter.py --lose
.\.venv\Scripts\python.exe scripts\play_the_encounter.py --rounds 8,9,10,12 --mistakes 4
```

The music is a **real recording** from the library, because that is
the thing the relic has to be right on.  The last two flags are the
difficulty, and they are the same numbers the developer's tools
change.

### The conversation won

| | |
|---|---|
| The music at the start | agrees with the track at **0.96**, from the place the recorder said |
| The voice | found in the recording at the moment it was heard, agreeing at **0.99** |
| The demonstration and the answers | the quiet stretches between them are the gaps between the shofars and the bells |
| The music at the end | agrees with the track at **0.99**, from the place the recorder said |

The agreement is the correlation between the recording and the file it
was made from — the music is *found* in the recording and compared
with the track, and the voice is found and compared with the file in
the package.  A few milliseconds of delay is expected and allowed
for: the recorder's own filters delay the sound a little, and a few
milliseconds is enough to make two copies of the same music look like
different music.

### The link lost

| | |
|---|---|
| The voice that gives up | found in the recording at the moment it was heard, agreeing at **0.99** |
| The music | comes back to exactly where it left off: the first piece ends at the track's 4.20 s and the second piece starts at the track's 4.20 s |

### The music coming back

The fade in is measured on both sides, because they have to agree.

The **live** gain, as the music comes back through the real window —
three samples a tenth of a second apart, and then the rest of them:

| | 1st | 2nd | 3rd | the rest |
|---|---:|---:|---:|---:|
| the gain | 0.500 | 0.896 | 1.000 | 1.000 |

The **recorded** music, in the decoded file, over the same stretch:

| | 48.1 s | 48.2 s | 48.3 s | 48.4 s |
|---|---:|---:|---:|---:|
| the level | −54.7 dB | −39.7 dB | −33.7 dB | −32.0 dB |

The recording's music is silent, and then it is there: the same 0.4 s
fade, the same curve.  The recording is what the player heard.

---

## The pictures

The prototype writes its pictures to the temporary folder as it goes:
the secret, the encounter beginning, the first contact, the sequence
being shown, and the end.  They are the pictures the window paints —
the same path the recorder takes.

The one thing worth saying about them is the **text**: the readouts in
the eyes come out as blocks, because the offscreen platform has no
fonts to draw them with.  The window is built and never shown, and it
is driven with `QT_QPA_PLATFORM=offscreen`, so that nothing touches the
desktop.

---

## Inside the frozen build

The probe is a console executable built from the **real** packaging
specification, with the entry script replaced and the console left on,
so that what the bundle actually contains can be read.

```
$env:OLDSKUL_PROBE = "scripts/probe_the_encounter.py"
$env:OLDSKUL_PROBE_NAME = "oldskul-encounter-probe"
.\.venv\Scripts\pyinstaller.exe --noconfirm --clean --distpath build/probe-dist scripts/probe.spec
Copy-Item build/probe-dist/oldskul-encounter-probe.exe dist/
```

It checks that the two voices are in the bundle **byte for byte**,
that the artwork is the artwork, that the secret is recognised, that
the four rounds are played and the conversation won, that the
recording the frozen application made has the music stopping and
coming back and the voice in it, and that **the encounter can be
played a second time** — the secret again, the relic answering again,
and the conversation beginning again.

What the frozen build says about the second attempt:

```
the second attempt:
   the state after the secret: first_contact
   the relic answered, and the conversation began
```

and the recording the frozen application made holds **two** First
Contacts — one for each attempt.

The build this increment was checked against:

| | |
|---|---|
| `dist/oldskul.exe` | 67.7 MB, sha256 `2e73b74993a3ba127a58c67b1a4c29fda3cb857b266808715a926cff42e4a012` |
| `skull_base.png` | sha256 `072b28b09efc9911f8fdbf965be12e3f84f02ea47026aaa66f9897f2288470b9` — **unchanged by the build**, and md5 `65b426ee058822533e0acb1dfd002cc1` in the bundle, which is the same file |

To play it yourself, without finding the secret first, the
developer's tools are there — behind the key:

```
.\dist\oldskul.exe
```

and then `Ctrl+Shift+F12`, and the **Start the encounter** button
is in the panel, under **Actions** (it used to be in the options,
under **Developer tools**; the ordinary options say nothing about the
encounter now).  There is no button in the ordinary interface, no
menu entry and no hint: the secret is jaw positions **3, 4, 5, 2, 1**,
and finding it is the point.

---

## The voices

| | |
|---|---|
| `first-contact.wav` | 7.10 s, 32 kHz, stereo, 24-bit |
| `lost-contact.wav` | 2.65 s, 48 kHz, stereo, 24-bit |

Both are in the package, under
`src/oldskul/skull/assets/skull_relic/sounds/encounter/`, with the
names the game uses.  The names are stable on purpose: replacing the
file later must not mean changing anything in the game.

**The Lost Contact is original synthesis.**  **The First Contact is
built from a Freesound sample** — 714562, anderson91santos — which
was identified as CC0 when it was auditioned.  **The licence was
checked against the original Freesound metadata on 2026-11-25, before
Release 1:** the page shows "Creative Commons 0", and the original
file's name is the one recorded in the provenance.  The provenance is
kept in `experiments/third-encounter/README.md`; the note masters are
there too, and the original `.m4a` is not in this repository and is
not needed to rebuild them.

Nothing here is a transcription or a sampling of any film's score.

---

## What was not done

* **The permanent AlienSkul appearance is not here.**  The relic wears
  the look while the conversation lasts and goes back to what it was.
  The permanent reward is the second increment.
* **The final cinematic and the Final Transmission are not here.**  The
  transmission was auditioned and is kept in the experiment folder; it
  is not in the package and nothing plays it.
* **The ritual is not in the interface.**  There is no entry in the
  options, no entry in the playlist, and no way to start it but by
  playing the five notes — the developer's tools excepted.
* **A fade that is interrupted is a corner the recorder does not
  model.**  If a new attempt begins within the 0.4 s of the music
  fading back in, the live music fades out from where the fade-in
  had reached it — which is the right sound — while the recording
  applies the ordinary fade.  The recording is then a shade louder
  than what was heard over that half second.  It takes five notes
  inside half a second to reach it.
* **Nothing was captured from the sound card.**  The voice is fed to
  the analyser from the file it is played from.
* **The player's own state was not changed.**  The music's level, the
  playlist, the queue and the shuffle state are all as they were.
* **The puzzle's difficulty, the rune sounds and the approved
  soundtracks were not touched.**
* **The production skull artwork was not modified, regenerated or
  transplanted.**
