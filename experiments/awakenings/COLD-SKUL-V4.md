# OldSkul — ColdSkul Awakening v4 (listening candidate)

This version increases the horn by **another 1.5 dB relative to v3**, or **+4.5 dB relative to v2**, before the common peak-protection gain. The blizzard waveform and automation, horn entrance (~1.18 s), room reflections, and ending are otherwise unchanged. BurnSkul is untouched.

## Included
- `coldskul-awakening-v4.wav` — 7.65-second stereo 48 kHz PCM24 audition file.
- `make_coldskul_v4.py` — reproducible script.

## Verified measurements
- Integrated loudness: ~−15.5 LUFS (FFmpeg ebur128).
- True peak: ~−2.9 dBTP.
- No clipping; output has the same peak-protection bound as v3.

## Reproduce from approved source materials
```
python make_coldskul_v4.py --wind experiments/awakenings/source/03_cold_wind_to_blizzard.wav --horn experiments/horns/reserved/cold-final-war-horn.wav --output coldskul-awakening-v4.wav
```
Requires numpy, scipy, soundfile. Sources are not modified.

## CC handoff
Stage v4 as another candidate beside v1–v3; do not overwrite previous versions or change player code, puzzle logic, or executable. If the user approves this balance, update the visual-sync timing notes as needed and use this final approved audio in the cinematic integration increment. BurnSkul's approved soundtrack remains unchanged.

## Licensing
Horn source: adharca Freesound #539956 (CC0). Environmental source combines CC0 wind and a DRAGON-STUDIO blizzard sound licensed via Pixabay Content License. Preserve provenance; review redistribution handling of derived mix versus standalone source assets before shipping.
