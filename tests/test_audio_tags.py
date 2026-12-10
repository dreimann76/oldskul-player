"""The tag reader, read against real files.

The player reads the tags of a file it is about to play: the title,
the artist, the album, how long it is, how good it is and how many
channels it has.  These tests build **real** MP3 and FLAC files -
small ones, made of the few bytes the formats need - and read them
through the production code, so that the reader is proved against
the formats themselves rather than against a stand-in.

The reader is TinyTag.  It replaced Mutagen, which is GPL: a copyleft
library inside the shipped executable would make the whole of the
player a GPL work, and the player is MIT.
"""

from __future__ import annotations

from pathlib import Path

import pytest


# ---- Building the files ------------------------------------------------


def _id3_frame(name: bytes, text: str) -> bytes:
    """One ID3v2.3 text frame."""
    payload = b"\x00" + text.encode("latin-1")
    return name + len(payload).to_bytes(4, "big") + b"\x00\x00" + payload


def _syncsafe(size: int) -> bytes:
    """An ID3 size, in the four syncsafe bytes it is written in."""
    return bytes([
        (size >> 21) & 0x7F, (size >> 14) & 0x7F,
        (size >> 7) & 0x7F, size & 0x7F,
    ])


def _an_mp3(frames: int = 8) -> bytes:
    """A small MP3: an ID3v2.3 tag and a few frames of silence.

    The frames are real MPEG-1 Layer III frames at 128 kbit/s and
    44.1 kHz, stereo - which is enough for a reader to work out the
    length, the bitrate and the channel count.
    """
    frames_tag = b"".join([
        _id3_frame(b"TIT2", "Song Title"),
        _id3_frame(b"TPE1", "Song Artist"),
        _id3_frame(b"TALB", "Song Album"),
    ])
    tag = b"ID3" + b"\x03\x00" + b"\x00" + _syncsafe(len(frames_tag))
    tag += frames_tag

    # 0xFFFB: MPEG-1, Layer III, no CRC.  0x90: 128 kbit/s, 44100 Hz.
    # 0x00: stereo.  A Layer III frame is 144 * 128000 / 44100 bytes.
    header = b"\xff\xfb\x90\x00"
    frame = header + bytes(144 * 128000 // 44100 - len(header))
    return tag + frame * frames


def _a_flac() -> bytes:
    """A small FLAC: a STREAMINFO block and a Vorbis comment."""
    samplerate = 44100
    channels = 2
    bits = 16
    total_samples = 44100          # one second

    packed = (
        (samplerate << 44) | ((channels - 1) << 41)
        | ((bits - 1) << 36) | total_samples
    )
    streaminfo = (
        (4096).to_bytes(2, "big") + (4096).to_bytes(2, "big")
        + (0).to_bytes(3, "big") + (0).to_bytes(3, "big")
        + packed.to_bytes(8, "big") + bytes(16)
    )
    # The STREAMINFO block is not the last one: the comment block is.
    first = bytes([0x00]) + len(streaminfo).to_bytes(3, "big") + streaminfo

    vendor = b"oldskul test"
    entries = [b"TITLE=Flac Title", b"ARTIST=Flac Artist", b"ALBUM=Flac Album"]
    comment = (
        len(vendor).to_bytes(4, "little") + vendor
        + len(entries).to_bytes(4, "little")
    )
    for entry in entries:
        comment += len(entry).to_bytes(4, "little") + entry
    second = bytes([0x80 | 4]) + len(comment).to_bytes(3, "big") + comment

    return b"fLaC" + first + second


# ---- Reading them ------------------------------------------------------


def test_the_reader_reads_an_mp3(tmp_path: Path) -> None:
    """The tags, the length, the bitrate and the channels of an MP3."""
    from oldskul.audio.player import Track

    path = tmp_path / "a song.mp3"
    path.write_bytes(_an_mp3())

    track = Track.from_file(path)

    assert track.title == "Song Title", track.title
    assert track.artist == "Song Artist", track.artist
    assert track.album == "Song Album", track.album
    assert track.format == "MP3"
    assert track.channels == 2, track.channels
    assert track.bitrate == 128, track.bitrate
    # Eight frames of 1152 samples at 44100 Hz.
    assert track.duration == pytest.approx(8 * 1152 / 44100, rel=0.02), (
        track.duration
    )


def test_the_reader_reads_a_flac(tmp_path: Path) -> None:
    """The tags, the length and the channels of a FLAC."""
    from oldskul.audio.player import Track

    path = tmp_path / "a song.flac"
    path.write_bytes(_a_flac())

    track = Track.from_file(path)

    assert track.title == "Flac Title", track.title
    assert track.artist == "Flac Artist", track.artist
    assert track.album == "Flac Album", track.album
    assert track.format == "FLAC"
    assert track.channels == 2, track.channels
    assert track.duration == pytest.approx(1.0, rel=0.01), track.duration


def test_the_reader_falls_back_to_the_file_name(tmp_path: Path) -> None:
    """A file with no tags at all keeps its name as its title."""
    from oldskul.audio.player import Track

    path = tmp_path / "just a name.mp3"
    path.write_bytes(b"not an mp3 at all")

    track = Track.from_file(path)

    assert track.title == "just a name", track.title
    assert track.artist == ""
    assert track.album == ""
    assert track.duration == 0.0
    assert track.bitrate == 0
    assert track.channels == 0


def test_the_reader_is_tinytag_and_not_mutagen() -> None:
    """The reader is TinyTag, and Mutagen is nowhere to be seen.

    Mutagen is GPL.  If it were still imported it would be inside the
    shipped executable, and the whole of the player would have to be
    GPL as well.
    """
    import importlib.util

    from oldskul.audio import player

    assert player._TinyTag is not None, "the tag reader is missing"
    assert importlib.util.find_spec("tinytag") is not None
    assert importlib.util.find_spec("mutagen") is None, (
        "mutagen is still installed, and it would be bundled"
    )


def test_mutagen_is_not_in_the_source() -> None:
    """Nothing in the source imports Mutagen any more."""
    import re

    root = Path(__file__).resolve().parent.parent / "src" / "oldskul"
    offenders = []
    for path in root.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            if re.search(r"\bimport\s+mutagen|\bfrom\s+mutagen", stripped):
                offenders.append(f"{path.name}: {stripped}")
    assert not offenders, offenders
