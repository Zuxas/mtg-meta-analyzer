"""Paper lists since the last ban are the default field of Gauntlet and EV vs Field."""
from datetime import date, datetime

import pytest

import analysis.deck_ev as E
import analysis.gauntlet as G
import analysis.tournament as T
import analysis.win_rates as W


@pytest.fixture
def paper(monkeypatch):
    """Set how many paper lists there are; records what was asked for."""
    asked = {}

    def lists(n, source=None):
        def standings(fmt, **kw):
            asked.update(kw)
            row = {"_source": source} if source else {}
            return [{"archetype": "Boros Energy", "appearances": n - n // 4, **row},
                    {"archetype": "Amulet Titan", "appearances": n // 4, **row}]
        monkeypatch.setattr(W, "get_meta_standings", standings)
    monkeypatch.setattr(T, "recent_floor", lambda fmt, **kw: (datetime(2026, 12, 1), "since the 2026-11-30 ban"))
    monkeypatch.setattr(W, "_SCOPE", {"v": None})
    lists.asked = asked
    return lists


def test_ev_field_is_paper_since_the_ban(paper):
    paper(400)
    shares, words = E._paper_field_shares("modern")
    assert shares == {"Boros Energy": 0.75, "Amulet Titan": 0.25}
    assert words == "paper events since the 2026-11-30 ban, 400 decklists"
    assert paper.asked["event_type"] == "paper" and paper.asked["since"] == datetime(2026, 12, 1)


def test_ev_falls_back_when_paper_cannot_lead(paper):
    paper(196)
    assert E._paper_field_shares("standard") == ({}, None) and T.paper_field_rows("standard")[1] == 196
    paper(900, source="matches")                        # match seats, not lists
    assert E._paper_field_shares("pioneer") == ({}, None)
    paper(400)
    W.set_event_scope("online")                         # the Dashboard's own choice wins
    assert E._paper_field_shares("modern") == ({}, None)


def _shares(calls, paper_lists, source="decks"):
    def field_shares(fmt, since, until, venue=None):
        calls.append((since, venue))
        return [{"archetype": "Boros Energy", "appearances": 0, "share": 1.0, "aliases": []}], \
            source if venue else "decks", paper_lists if venue else 1000
    return field_shares


@pytest.mark.parametrize("lists,source,scope,want,note", [
    (399, "decks", None, (date(2026, 12, 1), "paper"), ""),
    (196, "decks", None, (date(2026, 12, 17), None), "only 196 paper lists since"),
    (None, "matches", None, (date(2026, 12, 17), None), "too few paper lists"),
    (399, "decks", "online", (date(2026, 12, 1), None), ""),
])
def test_gauntlet_window(paper, monkeypatch, lists, source, scope, want, note):
    import sqlite3
    calls = []
    monkeypatch.setattr(G, "field_shares", _shares(calls, lists, source))
    monkeypatch.setattr(G, "stored_names", lambda con, fmt: {})
    W.set_event_scope(scope)
    g = G.build_gauntlet("modern", days=None, venue="paper", today=date(2026, 12, 30), con=sqlite3.connect(":memory:"))
    assert calls[-1] == want and g["window"]["since"] == want[0].isoformat()
    assert g["params"].get("venue") == want[1] and g["params"].get("field_note", "").startswith(note)
    assert bool(g["params"].get("field_note")) == bool(note)


def test_gauntlet_tab_defaults():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from gui.tabs.gauntlet import GauntletTab
    tab = GauntletTab()
    p = tab._params()
    assert p["days"] is None and p["venue"] == "paper" and tab._days.text() == "Since the last ban"
    tab._days.setValue(14); tab._paper.setChecked(False)
    p = tab._params()
    assert p["days"] == 14 and p["venue"] is None and tab._days.text() == "Last 14 days"
    tab.deleteLater()
    del app
