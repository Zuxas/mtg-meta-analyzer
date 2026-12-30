"""Gauntlet "Paper only": the venue reaches the standings query; the default does not change."""
from datetime import date

import analysis.gauntlet as gt
import analysis.win_rates as W


def _capture(monkeypatch):
    seen = []

    def fake(format_name, **kw):
        seen.append(kw)
        return [{"archetype": "A", "appearances": 10, "meta_share": 1.0, "total_field": 10}]
    monkeypatch.setattr(W, "get_meta_standings", fake)
    return seen


def test_default_passes_no_event_type(monkeypatch):
    seen = _capture(monkeypatch)
    gt.field_shares("modern", date(2026, 12, 17), date(2026, 12, 30))
    assert "event_type" not in seen[0]


def test_paper_venue_reaches_the_query(monkeypatch):
    seen = _capture(monkeypatch)
    ranked, source, total = gt.field_shares("modern", date(2026, 12, 17), date(2026, 12, 30), "paper")
    assert seen[0]["event_type"] == "paper" and ranked[0]["archetype"] == "A" and source == "decks"


def test_after_ban_window(monkeypatch):
    import analysis.tournament as T
    monkeypatch.setattr(T, "newest_ban", lambda f: ("2026-11-30", "X banned"))
    assert gt._after_ban("modern", date(2026, 12, 30)) == date(2026, 12, 1)
    assert gt._after_ban("modern", date(2027, 6, 1)) is None            # ban too old
    monkeypatch.setattr(T, "newest_ban", lambda f: None)
    assert gt._after_ban("modern", date(2026, 12, 30)) is None
