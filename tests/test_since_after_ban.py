"""A "current field" window must not reach back before the newest ban."""
from datetime import datetime

import analysis.tournament as T


def test_window_moves_up_to_the_day_after_a_recent_ban(monkeypatch):
    monkeypatch.setattr(T, "newest_ban", lambda f: ("2026-11-30", "X banned"))
    now = datetime(2026, 12, 30)
    assert T.since_after_ban("modern", datetime(2026, 11, 4), now=now) == (datetime(2026, 12, 1), "2026-11-30")
    assert T.since_after_ban("modern", None, now=now) == (datetime(2026, 12, 1), "2026-11-30")


def test_window_left_alone(monkeypatch):
    now = datetime(2026, 12, 30)
    monkeypatch.setattr(T, "newest_ban", lambda f: ("2026-11-30", "X banned"))
    inside = datetime(2026, 12, 16)                       # already after the ban
    assert T.since_after_ban("modern", inside, now=now) == (inside, "")
    monkeypatch.setattr(T, "newest_ban", lambda f: ("2026-08-10", "old"))
    old = datetime(2026, 6, 1)                            # ban over 90 days old
    assert T.since_after_ban("standard", old, now=now) == (old, "")
    monkeypatch.setattr(T, "newest_ban", lambda f: None)  # no ban on file
    assert T.since_after_ban("pauper", old, now=now) == (old, "")
