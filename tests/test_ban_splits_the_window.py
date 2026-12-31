from datetime import datetime, timedelta

import analysis.tournament as T
import analysis.win_rates as W


def _setup(monkeypatch, days_ago=30):
    ban = (datetime.now() - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(T, "newest_ban", lambda f: (ban.strftime("%Y-%m-%d"), "x"))
    asked = []

    def standings(format_name=None, *a, since=None, until=None, **k):
        asked.append((since, until))
        names = ["Now %d" % i for i in range(6)] if since and since > ban else ["Banned Deck"]
        return [{"archetype": n, "appearances": 50, "meta_share": 1 / len(names)} for n in names]
    monkeypatch.setattr(W, "get_meta_standings", standings)
    return ban, asked


def test_meta_shift_compares_since_the_ban_with_before_it(monkeypatch):
    from analysis.meta_change import compare_periods
    ban, asked = _setup(monkeypatch)
    out = compare_periods("modern", 8, 8)
    assert "ban" in out["current_label"] and asked[0][0] == ban + timedelta(days=1) == asked[1][1]
    assert abs((asked[1][1] - asked[1][0]).days - 29) <= 1
    assert {a["archetype"]: a["status"] for a in out["archetypes"]}["Banned Deck"] == "gone"


def test_meta_shift_without_a_ban_in_the_window(monkeypatch):
    from analysis.meta_change import compare_periods
    _setup(monkeypatch)
    assert compare_periods("modern", 2, 2)["current_label"] == "Last 2 weeks"


def test_charts_draw_the_decks_played_since_the_ban(monkeypatch):
    from gui.widgets.chart_canvas import _field_standings
    _setup(monkeypatch)
    eight = datetime.now() - timedelta(weeks=8)
    assert _field_standings("modern", eight, None, top=10)[0]["archetype"] == "Now 0"


def test_the_equilibrium_is_not_decided_by_eleven_matches():
    from gui.tabs.heatmap_tab import shrunk_pairs
    p = shrunk_pairs({"A": {"B": {"winrate": 1.0, "matches": 10}, "C": {"winrate": .6, "matches": 2000}}, "B": {"A": {"winrate": 0.0, "matches": 10}}})
    assert round(p["A"]["B"]["win_rate"], 3) == .667 and round(p["A"]["C"]["win_rate"], 2) == .6 and "A" not in p["B"]
