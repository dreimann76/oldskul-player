# OldSkul — environmental sound audition (ColdSkul / BurnSkul)

These are **audition/prototype WAVs**, not yet production-integrated. All files 48 kHz stereo PCM 16-bit. Original uploads are unchanged.

| File | Role |
|---|---|
| `01_cold_wind_boosted.wav` | Quiet layered wind raised approximately +25.8 dB; useful alone or as an atmosphere track |
| `02_cold_blizzard_sweep.wav` | Existing loud blizzard transition attenuated for layering |
| `03_cold_wind_to_blizzard.wav` | Suggested ColdSkul reveal atmosphere: wind -> blizzard -> fade, ~7 seconds |
| `04_burn_crackling_fire.wav` | Short fire-crackle bed, smoothed transients |
| `05_burn_ignition.wav` | Short fire ignition, peak-limited |
| `06_burn_embers_extended.wav` | Longer fire/crackle ambience for layering with horn |
| `07_burn_ignition_to_embers.wav` | Suggested BurnSkul reveal atmosphere: ignition + fire/embers, ~12.4 seconds |

## Timing / integration

These contain **no horn** and should be layered under the existing chosen cinematic horn WAVs at the cinematic reveal. Do NOT use for ordinary rune selections or stage transitions. The ColdSkul blend is ~7 s and BurnSkul bed ~12.4 s; final cue timing should be revisited when designing animations. No live ambient loop is requested.

Environmental texture should sit clearly below the horn in final mix; set level by listening **in context** with music playing, as these source recordings have very different dynamics. Do not blindly loudness-normalize all effects to equal LUFS.

## Provenance

- `693460__hyperbloodhell__wind3.wav` — Hyperbloodhell, Freesound 693460, described earlier as CC0; verify license and record URL before distribution. Boosted, faded, layered.
- `dragon-studio-blizzard-transition-463210.mp3` — Dragon Studio, Pixabay 463210, Pixabay Content License; check application redistribution obligations/limitations. Decoded, attenuated, faded, layered.
- `650574__soundofsong__fire-crackling-loop.wav` — soundofsong, Freesound 650574, described earlier as CC0; verify license and record URL before distribution. Saturated softly, faded, layered.
- `739487__qubodup__fire-trap.flac` — qubodup, Freesound 739487; **license not verified here**. Verify rights before packaging. Faded, adjusted level, layered.

Source originals remain with user. Prepared cues are WAV, to avoid lossy re-encoding.

## Processing

Generated with a one-off reproducible Python script using soundfile, numpy, scipy. Original layered wind raised roughly 25.8 dB; blizzard reduced; fire transient control uses a gentle nonlinear function; longer ambience uses crossfades. Waveform boundaries are faded and output peaks held under clipping.
