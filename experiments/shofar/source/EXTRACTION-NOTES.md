# OldSkul shofar source selection — audition

Original: `223368__sauron974__small-shofar.wav` (Sauron974, Freesound sound 223368). Verify the CC0 license on the source page before distributing. The original is included unchanged for CC.

## Selected source

**Second natural horn call**, original timeline **13.405–15.500 seconds**. The audible call begins around 13.45 seconds and lasts until roughly 15.40 seconds. Its pitch is approximately **716 Hz**, with low amplitude variation across the sustained section. Its natural attack is preserved.

* `shofar_master_second_call.wav` — 2.095-second, source for CC to retune into seven rune notes. Includes a smooth ~15 ms opening and ~120 ms release.
* `shofar_short_rune_preview.wav` — 0.660-second shortened version using the same attack and early sustain; ~125 ms fade-out. **Audition only**; adjust duration after listening and retuning.
* `shofar_alt_long_first_call.wav` — 5.620-second first natural call (original ~0.04–5.66 s), around 710 Hz. Optional longer ceremonial source, not the primary tuner source.

All excerpts are **stereo 44.1 kHz 24-bit PCM WAV**, with the peak gently levelled to **−9 dBFS**, no EQ, reverb, denoising or pitch shift. No processing occurs on a normal app build. The original WAV is preserved byte-for-byte. `extract_shofar.py` recreates the excerpts.

## Next CC task

Please audition the source, then render seven pitches using the existing *provisional* jaw mapping G4, C4, D5, E5, C5, A4, F4. Produce both a short-note audition and a recognizable five-note sequence in positions 3–4–5–2–1. Do not change OldSkul code, asset selection, or production build yet. Measure pitch, audible artifacts and attack quality, especially lower-pitched C4 and F4. Be alert that a shofar's natural attack is relatively slow; if interactive taps feel laggy, consider a short physical strike layer rather than aggressively distorting the horn.
