"""Window arithmetic for usage limits.

A subscription limit is enforced over a rolling window, not over a calendar
day. Two shapes matter:

* **Rolling** (the five-hour limit): a window opens at the first call after
  the previous window closed, and closes a fixed length later. Calls do not
  have to be contiguous; idle time inside a window still burns it.

* **Anchored** (the weekly limit): the window is fixed to a schedule, so its
  boundaries are predictable from the anchor alone.

Getting this wrong is the most common source of "my quota vanished": a user
sums their own per-call tokens over a calendar day and compares it with a
rolling window that started at 14:20 the previous afternoon.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Iterable, List, Sequence

FIVE_HOURS = timedelta(hours=5)
ONE_WEEK = timedelta(days=7)


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime

    def contains(self, ts: datetime) -> bool:
        return self.start <= ts < self.end

    def label(self) -> str:
        return f"{self.start:%Y-%m-%d %H:%M} -> {self.end:%Y-%m-%d %H:%M}"


def rolling_windows(timestamps: Iterable[datetime], length: timedelta) -> List[Window]:
    """Split a call history into consecutive rolling windows.

    The first window opens at the first call. The next window opens at the
    first call at or after the previous window's end. Timestamps need not be
    sorted; they are sorted here.
    """
    stamps = sorted(timestamps)
    windows: List[Window] = []
    if not stamps:
        return windows
    start = stamps[0]
    for ts in stamps:
        if ts >= start + length:
            windows.append(Window(start, start + length))
            start = ts
    windows.append(Window(start, start + length))
    return windows


def window_containing(
    timestamps: Sequence[datetime], ts: datetime, length: timedelta
) -> Window:
    """The rolling window a given call falls into."""
    for window in rolling_windows(timestamps, length):
        if window.contains(ts):
            return window
    raise ValueError("timestamp is not part of any window")


def anchored_windows(
    timestamps: Iterable[datetime], period: timedelta, anchor: datetime
) -> List[Window]:
    """Split calls into windows that start on a fixed schedule.

    ``anchor`` is any instant that is a window boundary (for a weekly reset
    at Thursday 11:00, pass the datetime of one such Thursday).
    """
    stamps = sorted(timestamps)
    windows: List[Window] = []
    if not stamps:
        return windows
    for ts in stamps:
        offset = (ts - anchor) % period
        start = ts - offset
        if not windows or windows[-1].start != start:
            windows.append(Window(start, start + period))
    return windows


def time_to_reset(ts: datetime, window: Window) -> timedelta:
    return window.end - ts
