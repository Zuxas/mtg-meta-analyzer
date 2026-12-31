"""Pop-up windows checked on live data for the first time (2026-12-31)."""
import pytest


@pytest.fixture
def app():
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _edit(monkeypatch, **match):
    import analysis.win_rates as W
    from gui.tabs.match_log import _MatchDialog
    monkeypatch.setattr(W, "recent_meta_standings", lambda *a, **k: [{"archetype": "Boros Energy"}, {"archetype": "Tron"}])
    base = {"id": 1, "event_name": "RCQ", "event_date": "2026-12-01", "format": "modern", "round": 2, "result": "loss"}
    return _MatchDialog(None, match={**base, **match})


def test_editing_a_match_keeps_its_opponent(app, monkeypatch):
    assert _edit(monkeypatch, opp_deck="Merfolk").get_data()["opp_deck"] == "Merfolk"
    assert _edit(monkeypatch, opp_deck="").get_data()["opp_deck"] == ""


def test_editing_a_ladder_match_without_round_or_known_format(app, monkeypatch):
    d = _edit(monkeypatch, opp_deck="Dimir", round=None, format="limited").get_data()
    assert (d["round"], d["format"], d["result"]) == (0, "limited", "loss")


def test_a_new_match_starts_without_an_opponent(app, monkeypatch):
    import analysis.win_rates as W
    from gui.tabs.match_log import _MatchDialog
    monkeypatch.setattr(W, "recent_meta_standings", lambda *a, **k: [{"archetype": "Boros Energy"}])
    d = _MatchDialog(None)
    assert d.get_data()["opp_deck"] == "" and d._opp_deck.count() == 1


def _event(app, monkeypatch, rows):
    import analysis.win_rates as W
    from gui.widgets.post_event_dialog import PostEventDialog
    monkeypatch.setattr(W, "get_meta_standings", lambda *a, **k: [{"archetype": "Tron", "appearances": 10}])
    monkeypatch.setattr(W, "get_real_matchup_winrates",
                        lambda *a, **k: {"Boros Energy": {"Tron": {"win_rate": .55, "wins": 11, "losses": 9, "total": 20}}})
    return PostEventDialog(None, matches=rows)


def _m(day, opp="Tron", name="Ladder", result="win", deck="Boros Energy"):
    return {"event_name": name, "event_date": day, "format": "modern", "opp_deck": opp, "result": result, "my_deck": deck}


def test_post_event_finds_the_recorded_win_rate(app, monkeypatch):
    dlg = _event(app, monkeypatch, [_m("2026-12-05", name="RCQ")] * 5)
    row = [dlg._table.item(0, c).text() for c in range(6)]
    assert row[4] == "55%" and row[5] == "Better than most"


def test_post_event_says_nothing_when_there_is_nothing_to_compare():
    from gui.widgets.post_event_dialog import _verdict
    assert _verdict({"opp": "X", "count": 1, "expected": 0, "actual": .5, "your_wr": 1.0, "scraped_wr": None})[0] == ""


def test_ladder_days_are_separate_events(app, monkeypatch):
    dlg = _event(app, monkeypatch, [_m(f"2026-12-0{d}") for d in range(1, 6)] + [_m("2026-12-06", name="RC"), _m("2026-12-07", name="RC")])
    assert dlg._event_combo.count() == 6        # five ladder days, one two-day RC


def test_the_mulligan_study_does_not_name_opponents_from_another_format(tmp_path, monkeypatch):
    import json, sqlite3
    import analysis.mulligan_study as S
    db = tmp_path / "d.db"
    with sqlite3.connect(db) as c:
        c.execute("CREATE TABLE saved_decks (id, name, archetype, mainboard)")
        c.execute("INSERT INTO saved_decks VALUES (1, 'x', 'Boros Energy', ?)", (json.dumps({"Plains": 60}),))
    monkeypatch.setattr(S, "_classify_deck", lambda m: {"land": ["Plains"]})
    monkeypatch.setattr(S, "evaluate_hand", lambda *a: {"verdict": "KEEP"})
    assert list(S.run_study(1, n_hands=5, db_path=db)["by_matchup"]) == ["Any opponent"]
