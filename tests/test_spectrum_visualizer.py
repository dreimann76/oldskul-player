"""Tests for SpectrumVisualizer."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QSize

from oldskul.ui.widgets import SpectrumVisualizer


def test_construction_with_default_state(qapp, classic_theme) -> None:
    """Fresh visualizer has empty bins and a sane minimum size."""
    v = SpectrumVisualizer(classic_theme)
    assert v.bins() == []
    assert v.minimumSizeHint().height() >= 40
    assert v.minimumSizeHint().width() >= 100


def test_set_bins_stores_values(qapp, classic_theme) -> None:
    """set_bins keeps a copy of the input and clamps to [0, 1]."""
    v = SpectrumVisualizer(classic_theme)
    v.set_bins([0.1, 0.5, 1.0, -0.5, 1.5, 0.0])
    stored = v.bins()
    assert stored == [0.1, 0.5, 1.0, 0.0, 1.0, 0.0]
    assert all(0.0 <= x <= 1.0 for x in stored)


def test_set_bins_empty_clears(qapp, classic_theme) -> None:
    """An empty list clears the visualizer."""
    v = SpectrumVisualizer(classic_theme)
    v.set_bins([0.5, 0.5])
    assert v.bins() == [0.5, 0.5]
    v.set_bins([])
    assert v.bins() == []


def test_paint_event_does_not_crash_with_bins(qapp, classic_theme) -> None:
    """Showing the widget and forcing a paint with bins doesn't crash."""
    v = SpectrumVisualizer(classic_theme)
    v.resize(QSize(400, 80))
    v.show()
    v.set_bins([0.0, 0.2, 0.5, 0.8, 1.0] * 7)  # 35 bins
    qapp.processEvents()
    qapp.processEvents()
    pix = v.grab()
    assert not pix.isNull()


def test_paint_event_handles_all_zero(qapp, classic_theme) -> None:
    """An all-zero spectrum paints (no crash, no division-by-zero)."""
    v = SpectrumVisualizer(classic_theme)
    v.resize(QSize(400, 80))
    v.show()
    v.set_bins([0.0] * 32)
    qapp.processEvents()
    pix = v.grab()
    assert not pix.isNull()


def test_paint_event_handles_empty(qapp, classic_theme) -> None:
    """An empty spectrum doesn't crash paint (no bars to draw)."""
    v = SpectrumVisualizer(classic_theme)
    v.resize(QSize(400, 80))
    v.show()
    v.set_bins([])
    qapp.processEvents()
    pix = v.grab()
    assert not pix.isNull()


def test_paint_event_handles_all_one(qapp, classic_theme) -> None:
    """A maxed-out spectrum paints without overflowing the rect."""
    v = SpectrumVisualizer(classic_theme)
    v.resize(QSize(400, 80))
    v.show()
    v.set_bins([1.0] * 32)
    qapp.processEvents()
    pix = v.grab()
    assert not pix.isNull()
