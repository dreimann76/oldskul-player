"""Find out exactly what each stage of the mix does to the level.

FFmpeg 4.2's ``amix`` divides by the number of inputs, and the
``weights`` option cannot undo it.  This walks the graph one stage at
a time and measures the music's level, so that the compensation can be
the right one rather than a guess.
"""

from __future__ import annotations

import math
import struct
import subprocess
import wave
from pathlib import Path

FFMPEG = Path("C:/Program Files/Shotcut/ffmpeg.exe")
WORK = Path("build/mix-probe")
RATE = 44100


def tone(path: Path, seconds: float, hz: float, amplitude: float = 0.3) -> None:
    total = int(RATE * seconds)
    frames = bytearray()
    for index in range(total):
        value = amplitude * math.sin(2 * math.pi * hz * index / RATE)
        frames += struct.pack("<h", int(value * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(bytes(frames))


def click(path: Path, seconds: float = 0.3, hz: float = 1200.0) -> None:
    total = int(RATE * seconds)
    frames = bytearray()
    for index in range(total):
        t = index / RATE
        value = 0.8 * math.sin(2 * math.pi * hz * t) * math.exp(-t / 0.05)
        frames += struct.pack("<h", int(value * 32767))
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(bytes(frames))


def decode(path: Path) -> list[int]:
    result = subprocess.run(
        [
            str(FFMPEG), "-v", "error", "-i", str(path),
            "-ac", "1", "-ar", "8000", "-f", "s16le", "-",
        ],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120,
    )
    raw = result.stdout
    return list(struct.unpack("<%dh" % (len(raw) // 2), raw[:len(raw) // 2 * 2]))


def rms(samples: list[int], start: float, end: float) -> float:
    rate = 8000
    a = int(start * rate)
    b = min(len(samples), int(end * rate))
    if b <= a:
        return 0.0
    chunk = samples[a:b]
    return math.sqrt(sum(s * s for s in chunk) / len(chunk))


def try_graph(name: str, graph: str, inputs: list[str]) -> float:
    """Run a graph and report the music's level in the result."""
    out = WORK / f"{name}.wav"
    command = [str(FFMPEG), "-hide_banner", "-loglevel", "error", "-y"]
    for path in inputs:
        command += ["-i", str(path)]
    command += ["-filter_complex", graph, "-map", "[a]", str(out)]
    result = subprocess.run(
        command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180
    )
    text = result.stdout.decode("utf-8", "replace").strip()
    if text:
        print(f"  {name}: ffmpeg said {text[:200]}")
        return 0.0
    samples = decode(out)
    return rms(samples, 3.0, 4.0)


def main() -> int:
    WORK.mkdir(parents=True, exist_ok=True)
    music = WORK / "music.wav"
    one = WORK / "one.wav"
    tone(music, 6.0, 220.0, 0.3)
    click(one)

    raw = decode(music)
    base = rms(raw, 3.0, 4.0)
    print(f"the music on its own:            {base:8.0f}")

    pad = "apad,atrim=0:6.000,asetpts=N/SR/TB"
    cases = [
        ("stereo only",
         f"[0:a]aformat=channel_layouts=stereo,{pad}[a]",
         [music]),
        ("stereo + volume 1",
         f"[0:a]aformat=channel_layouts=stereo,{pad},volume=1[a]",
         [music]),
        ("one event, amix only",
         f"[0:a]aformat=channel_layouts=stereo,{pad}[m];"
         f"[1:a]aformat=channel_layouts=stereo,adelay=1000|1000,{pad}[e];"
         f"[m][e]amix=inputs=2:duration=longest:dropout_transition=0[a]",
         [music, one]),
        ("one event, amix + volume 2",
         f"[0:a]aformat=channel_layouts=stereo,{pad}[m];"
         f"[1:a]aformat=channel_layouts=stereo,adelay=1000|1000,{pad}[e];"
         f"[m][e]amix=inputs=2:duration=longest:dropout_transition=0,"
         f"volume=2[a]",
         [music, one]),
        ("one event, amix + weights + volume 2",
         f"[0:a]aformat=channel_layouts=stereo,{pad}[m];"
         f"[1:a]aformat=channel_layouts=stereo,adelay=1000|1000,{pad}[e];"
         f"[m][e]amix=inputs=2:weights='2 2':duration=longest:dropout_transition=0,"
         f"volume=2[a]",
         [music, one]),
        ("one event, amix + volume 2 + limiter",
         f"[0:a]aformat=channel_layouts=stereo,{pad}[m];"
         f"[1:a]aformat=channel_layouts=stereo,adelay=1000|1000,{pad}[e];"
         f"[m][e]amix=inputs=2:duration=longest:dropout_transition=0,"
         f"volume=2,alimiter=limit=0.95:level=disabled[a]",
         [music, one]),
        ("no aformat at all",
         f"[0:a]{pad}[m];"
         f"[1:a]adelay=1000|1000,{pad}[e];"
         f"[m][e]amix=inputs=2:duration=longest:dropout_transition=0,volume=2[a]",
         [music, one]),
    ]
    for name, graph, inputs in cases:
        level = try_graph(name.replace(" ", "_").replace(",", ""), graph, inputs)
        ratio = level / base if base else 0.0
        print(f"{name:34} {level:8.0f}   x{ratio:.3f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
