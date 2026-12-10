# The horn audition

Made by `make_the_candidates.py`.  Nothing here is used by OldSkul
Player yet - these are files to listen to.

All three sources are **CC0 1.0**.  The originals are in `source/`,
unchanged, and the credits are in `README.md`.

| The recording | By | Length | What it is |
|---|---|---|---|
| medieval viking horn | Artiom_Constantinov | 53.98 s | thirteen separate calls, real silence between them, 232 Hz |
| War Horn Dark Cinematic | anderson91santos | 12.45 s | one long swell with no silence in it, 78 Hz |
| war horn.wav | adharca | 4.36 s | one short call with a reverberant tail, 308 Hz |

Eighteen candidates: three for each of the six moments.

| The moment | The candidates | The gap it has to fit |
|---|---|---|
| ColdSkul begins | three viking horn calls, 0.94 / 1.48 / 2.10 s | 1.6 s - two of the three fit |
| ColdSkul, a stage done | two viking horn phrases and one war horn, 3.08 / 3.44 / 1.36 s | 1.4 s - only the war horn fits |
| BurnSkul begins | three lengths of the dark horn, 1.15 / 1.60 / 2.10 s | 1.6 s - two of the three fit |
| BurnSkul, a stage done | two dark horn sections and one war horn, 2.90 / 3.00 / 2.66 s | 1.4 s - none of them fit |
| ColdSkul, the last stage | two viking horn and one war horn, 3.04 / 7.66 / 4.30 s | nothing follows it |
| BurnSkul, the last stage | three sections of the dark horn, 3.30 / 6.30 / 11.90 s | nothing follows it |

Every candidate is at **-16.0 LUFS** - the same loudness as the bronze
bell (-16.2) and the shofar (-16.7) already in the game - and every
one has a true peak of -2.3 dBTP or lower, so none of them clips.
Every one starts and ends at silence.

The previews are in `preview/`: one for each of the six moments, one
of all eighteen, and `CUES.txt` saying which is which and when it
starts.

Run `check_the_candidates.py` to check all of it; it exits non-zero
if anything is wrong.

**This stops here.**  The production executable has not been touched.
