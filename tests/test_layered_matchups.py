from datetime import datetime

import analysis.tournament as T
import analysis.win_rates as W
from gui.tabs.heatmap_tab import layered_real_matchups


def _row(n):
    return {"wins": n // 2, "losses": n - n // 2, "draws": 0, "total": n}


def test_a_thin_window_falls_back_to_the_ban_then_all_dates(monkeypatch):
    window, ban = datetime(2026, 12, 17), datetime(2026, 8, 10)
    data = {window: {"A": {"B": _row(30), "C": _row(6)}},
            ban:    {"A": {"B": _row(90), "C": _row(40), "D": _row(3)}},
            None:   {"A": {"B": _row(500), "C": _row(400), "D": _row(12), "E": _row(2)}}}
    monkeypatch.setattr(W, "get_real_matchup_winrates", lambda fmt, since=None, **k: data[since])
    monkeypatch.setattr(T, "newest_ban", lambda fmt: ("2026-08-10", "x"))
    m, src = layered_real_matchups("standard", window, lambda x: x)
    assert (m["A"]["B"]["matches"], src[("A", "B")]) == (30, "real")
    assert (m["A"]["C"]["matches"], src[("C", "A")]) == (40, "real_ban")
    assert (m["A"]["D"]["matches"], src[("A", "D")]) == (12, "real_all")
    assert "E" not in m["A"]


def test_all_time_is_one_layer(monkeypatch):
    monkeypatch.setattr(W, "get_real_matchup_winrates", lambda fmt, since=None, **k: {"A": {"B": _row(8)}})
    assert layered_real_matchups("modern", None, lambda x: x)[1] == {("A", "B"): "real", ("B", "A"): "real"}
