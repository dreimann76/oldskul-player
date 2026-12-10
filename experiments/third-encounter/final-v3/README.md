# OldSkul — Third Encounter Final Transmission v3 (audition)

This version replaces only the **final transmission** candidate. It is not approved for the application until listening review. The approved-for-now First Contact v2/call-and-reply files remain unchanged.

## Timing

| Interval | Event |
| --- | --- |
| 0.00–1.14 s | One recognizable horn-derived voice, playing the five-note motif |
| 1.14–3.24 s | New voices enter rapidly, offset in pitch, tempo and stereo position |
| 3.24–7.08 s | Further voices accumulate; phrases overlap increasingly |
| 7.08–10.00 s | Up to twelve concurrent repeating voice *streams*, rapid and densely overlapping; then a sharp, clean fade to zero |
| 10.00–11.75 s | **1.75 seconds of exact digital silence** |
| 11.75–18.45 s | The retained deep five-note response, boosted in relation to the cacophony |

The build contains 212 discrete horn-derived note events across 12 staggered repeating voices (not all 12 playing at precisely the same instant). Each event uses an individual pitch-shifted, bounded note, with no continuous background war-horn recording. Several voices traverse the five-note pattern at increasingly fast rates, with intervals and stereo positions varied.

## Files

- `third_encounter_final_v3.wav` — main 32 kHz stereo PCM24 master
- `third_encounter_final_v3.mp3` — 224 kbps listening copy
- `v3_cacophony_only.wav` — the opening ten seconds for comparison
- `v2_final_deep_five_reference.wav` — preserved original v2 climactic phrase; v3 uses it at 1.16× gain
- `source_notes/` — five horn-derived v2 note masters, preserved
- `make_final_v3.py` — deterministic source generator (numpy, scipy, soundfile and ffmpeg)

## Validation

- 18.45 seconds total
- Exactly silent samples during 10.00–11.75 seconds
- No clipping; headroom retained
- Opening starts with only one voice; a second enters at 1.14 s
- Final five-note response is louder than the dense buildup in RMS/peak

The underlying horn-derived notes originate in the earlier hybrid v2 experiment; maintain original source licensing records. No film soundtrack audio is used. Do not integrate until the user approves this version.
