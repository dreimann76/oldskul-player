"""Tests for the M3U / M3U8 import-export."""

from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from oldskul.playlist.m3u import export_m3u, import_m3u


@pytest.fixture
def audio_dir(tmp_path: Path) -> Path:
    """A directory with three 'audio' files (any bytes - we don't read)."""
    d = tmp_path / "music"
    d.mkdir()
    (d / "alpha.mp3").write_bytes(b"fake mp3 alpha")
    (d / "beta.mp3").write_bytes(b"fake mp3 beta")
    (d / "gamma.mp3").write_bytes(b"fake mp3 gamma")
    return d


def test_export_then_import_round_trip(audio_dir: Path, tmp_path: Path) -> None:
    """Writing a list of tracks and reading it back yields the same list."""
    from oldskul.audio.player import Track

    source_tracks = [
        Track(
            path=f,
            title=f.stem,
            artist="",
            album="",
            duration=180.0,
            bitrate=192,
        )
        for f in sorted(audio_dir.glob("*.mp3"))
    ]

    # export with absolute paths (simplest for the round-trip).
    m3u_path = tmp_path / "list.m3u"
    export_m3u(m3u_path, source_tracks, relative=False)
    assert m3u_path.exists()
    text = m3u_path.read_text(encoding="utf-8")
    assert text.startswith("#EXTM3U")
    assert "alpha.mp3" in text
    assert "beta.mp3" in text
    assert "gamma.mp3" in text

    # import_m3u requires real-looking tags; the test data has fake bytes,
    # so Track.from_file will fall back to filename stems. Verify the
    # *paths* come back, not the titles (which may be the stems either
    # way for this synthetic data).
    imported = import_m3u(m3u_path)
    imported_paths = sorted(t.path.name for t in imported)
    assert imported_paths == ["alpha.mp3", "beta.mp3", "gamma.mp3"]


def test_import_missing_file_skipped(audio_dir: Path) -> None:
    """M3U lines referencing nonexistent files are silently dropped."""
    m3u = audio_dir.parent / "list.m3u"
    # Two valid files and one bogus line.
    valid_1 = (audio_dir / "alpha.mp3").resolve()
    valid_2 = (audio_dir / "beta.mp3").resolve()
    bogus = audio_dir.parent / "does_not_exist.mp3"
    m3u.write_text(
        "#EXTM3U\n"
        f"{valid_1}\n"
        f"{valid_2}\n"
        f"{bogus}\n",
        encoding="utf-8",
    )
    imported = import_m3u(m3u)
    names = sorted(t.path.name for t in imported)
    assert "alpha.mp3" in names
    assert "beta.mp3" in names
    assert "does_not_exist.mp3" not in names


def test_export_adds_m3u_suffix_if_missing(tmp_path: Path) -> None:
    """export_m3u appends .m3u when the caller omits a suffix."""
    from oldskul.audio.player import Track

    out_path = tmp_path / "no-suffix"
    track = Track(
        path=tmp_path / "x.mp3",
        title="x",
        artist="",
        album="",
        duration=1.0,
        bitrate=192,
    )
    export_m3u(out_path, [track], relative=False)
    assert (tmp_path / "no-suffix.m3u").exists()


def test_import_empty_or_comments(tmp_path: Path) -> None:
    """An M3U with only the header or comments imports to an empty list."""
    m3u = tmp_path / "empty.m3u"
    m3u.write_text("#EXTM3U\n# nothing here\n", encoding="utf-8")
    assert import_m3u(m3u) == []
