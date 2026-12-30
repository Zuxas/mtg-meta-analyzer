"""The window the current field is read over: since a recent ban, else 28 days."""
from datetime import datetime

import analysis.tournament as T

NOW = datetime(2026, 12, 30)


def test_recent_ban_sets_the_floor(monkeypatch):
    monkeypatch.setattr(T, "newest_ban", lambda f: ("2026-11-30", "X banned"))
    assert T.recent_floor("modern", now=NOW) == (datetime(2026, 12, 1), "since the 2026-11-30 ban")


def test_old_or_missing_ban_means_the_last_28_days(monkeypatch):
    monkeypatch.setattr(T, "newest_ban", lambda f: ("2026-08-10", "old"))
    assert T.recent_floor("standard", now=NOW) == (datetime(2026, 12, 2), "in the last 28 days")
    monkeypatch.setattr(T, "newest_ban", lambda f: None)
    assert T.recent_floor("pauper", now=NOW) == (datetime(2026, 12, 2), "in the last 28 days")


def test_spread_text_uses_the_window_words():
    sp = {"events": 4, "by_deck": {"boros energy": 2}, "window": "in the last 28 days"}
    assert T.spread_text("Boros Energy", sp) == "In 2 of 4 paper events in the last 28 days."


def test_stale_matches_text_only_when_old():
    from datetime import date
    today = date(2026, 12, 30)
    assert T.stale_matches_text(date(2026, 10, 28), today) == " Match results on file stop at 2026-10-28 (63 days ago)."
    assert T.stale_matches_text(date(2026, 12, 20), today) == ""
    assert T.stale_matches_text(None, today) == ""
