"""Tests for the folder scanner."""

from __future__ import annotations

from pathlib import Path

import pytest

from oldskul.playlist.scanner import scan_folder


@pytest.fixture
def mixed_dir(tmp_path: Path) -> Path:
    """A directory with audio and non-audio files at varying depths."""
    d = tmp_path / "music"
    d.mkdir()
    (d / "a.mp3").write_bytes(b"x")
    (d / "b.wav").write_bytes(b"x")
    (d / "c.flac").write_bytes(b"x")
    (d / "notes.txt").write_text("ignore me")
    nested = d / "deep"
    nested.mkdir()
    (nested / "d.mp3").write_bytes(b"x")
    (nested / "e.png").write_bytes(b"x")
    return d


def test_scan_non_recursive_only_top_level(mixed_dir: Path) -> None:
    """Without recursion, only audio files in the root are returned."""
    tracks = scan_folder(mixed_dir, recursive=False)
    names = sorted(t.path.name for t in tracks)
    assert names == ["a.mp3", "b.wav", "c.flac"]


def test_scan_recursive_includes_nested(mixed_dir: Path) -> None:
    """Recursive mode picks up nested subdirectories."""
    tracks = scan_folder(mixed_dir, recursive=True)
    names = sorted(t.path.name for t in tracks)
    assert names == ["a.mp3", "b.wav", "c.flac", "d.mp3"]


def test_scan_skips_non_audio(mixed_dir: Path) -> None:
    """Non-audio extensions are filtered (notes.txt, e.png)."""
    tracks = scan_folder(mixed_dir, recursive=True)
    for t in tracks:
        assert t.path.suffix.lower() in {".mp3", ".wav", ".flac"}


def test_scan_returns_sorted(mixed_dir: Path) -> None:
    """Results are deterministic: sorted by lowercase path."""
    tracks = scan_folder(mixed_dir, recursive=False)
    paths = [t.path for t in tracks]
    assert paths == sorted(paths, key=lambda p: str(p).lower())


def test_scan_nonexistent_root_raises(tmp_path: Path) -> None:
    """scan_folder raises FileNotFoundError for a missing root."""
    with pytest.raises(FileNotFoundError):
        scan_folder(tmp_path / "does_not_exist")


def test_scan_file_instead_of_dir_raises(tmp_path: Path) -> None:
    """scan_folder raises NotADirectoryError when given a file path."""
    f = tmp_path / "song.mp3"
    f.write_bytes(b"x")
    with pytest.raises(NotADirectoryError):
        scan_folder(f)


def test_scan_empty_dir_returns_empty(tmp_path: Path) -> None:
    """An empty directory returns an empty list (no error)."""
    d = tmp_path / "empty"
    d.mkdir()
    assert scan_folder(d) == []
