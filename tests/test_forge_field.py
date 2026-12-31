"""One deck against the field in Forge: order, cache, stopping, wording."""
import threading

import analysis.forge_field as F

FORGE = {"home": ".", "jar": "x/forge-2.0.16.jar", "java": "java"}
ME = {"Plains": 60}


def _opp(name, share=0.1, main=True):
    return {"name": name, "share": share, "main": {name: 60} if main else None, "list": "League, 2026-12-30",
            "real_a_wr": None, "real_n": 0}


def _res(games=100, wins=60, **k):
    return dict({"games": games, "a_wins": wins, "b_wins": games - wins, "draws": 0, "play_pct": None, "draw_pct": None,
                 "a_win_pct": 100.0 * wins / games, "unsupported": [], "dead_a": {}, "dead_b": {}, "elapsed_sec": 5}, **k)


def test_finished_matchups_are_kept_and_not_played_again(tmp_path):
    path, played = str(tmp_path / "data" / "c.json"), []

    def play(a, b, games, forge, stop):
        played.append(next(iter(b)))
        return _res()
    opps = [_opp("A"), _opp("B"), _opp("No List", main=False)]
    rows = F.play_field(ME, opps, 100, threading.Event(), FORGE, play=play, path=path)
    assert played == ["A", "B"] and [bool(r["result"]) for r in rows] == [True, True, False]
    seen = []
    rows = F.play_field(ME, opps + [_opp("C")], 100, threading.Event(), FORGE, play=play, path=path,
                        on_row=lambda rs: seen.append([bool(r["result"]) for r in rs]))
    assert played == ["A", "B", "C"] and seen[0] == [True, True, False, False]      # known ones show before anything is played
    assert [r["cached"] for r in rows] == [True, True, False, False]
    F.play_field({"Plains": 59, "Island": 1}, [_opp("A")], 100, threading.Event(), FORGE, play=play, path=path)
    F.play_field(ME, [_opp("A")], 200, threading.Event(), FORGE, play=play, path=path)      # more games than kept
    assert played == ["A", "B", "C", "A", "A"]
    assert F.cache_key(ME, {"A": 1}, "forge-1.jar") != F.cache_key(ME, {"A": 1}, "forge-2.jar")


def test_stop_keeps_what_was_played_but_not_a_part_run(tmp_path):
    path, stop = str(tmp_path / "c.json"), threading.Event()

    def play(a, b, games, forge, stop):
        if "B" in b:
            stop.set()
            return _res(games=30, wins=10)
        return _res()
    rows = F.play_field(ME, [_opp("A"), _opp("B"), _opp("C")], 100, stop, FORGE, play=play, path=path)
    assert [r["result"] and r["result"]["games"] for r in rows] == [100, 30, None]
    assert len(F.load_cache(path)) == 1


def test_one_failure_does_not_end_the_run_and_a_bad_cache_is_ignored(tmp_path):
    path = tmp_path / "c.json"
    path.write_text("{broken", encoding="utf-8")

    def play(a, b, games, forge, stop):
        if "A" in b:
            raise RuntimeError("Forge finished no games.")
        return _res()
    rows = F.play_field(ME, [_opp("A"), _opp("B")], 100, threading.Event(), FORGE, play=play, path=str(path))
    assert "no games" in rows[0]["error"] and rows[1]["result"]["games"] == 100 and len(F.load_cache(str(path))) == 1


def test_field_is_ranked_without_your_own_deck(monkeypatch):
    import analysis.deck_ev as E
    monkeypatch.setattr(E, "_paper_field_shares", lambda fmt: ({"Boros Energy": .1, "Amulet Titan": .2, "Domain Zoo": .15}, "paper events, 399 decklists"))
    assert F.field_decks("modern", "Boros Energy", 5) == ([("Amulet Titan", .2), ("Domain Zoo", .15)], "paper events, 399 decklists")
    monkeypatch.setattr(E, "_paper_field_shares", lambda fmt: ({}, None))
    monkeypatch.setattr(E, "_default_field_shares", lambda fmt: ({"Amulet Titan": .2}, "decks-14d"))
    assert F.field_decks("modern", "x", 5) == ([("Amulet Titan", .2)], "decklists of the last 14 days")


def test_text_has_both_rates_and_no_total():
    from gui.tabs.simulate import format_forge_field
    rows = [dict(_opp("Izzet Affinity", .098), result=_res(dead_a={"Goblin Bombardment": 3}, dead_b={"Mishra's Bauble": 4}), cached=True,
                 real_a_wr=.51, real_n=1286),
            dict(_opp("Eldrazi Tron"), result=None, cached=False), dict(_opp("Rare", main=False), result=None, cached=False),
            dict(_opp("Bad"), result=None, cached=False, error="boom")]
    t = format_forge_field({"a_label": "Boros Energy (Modern)", "a_source": "your pasted list", "field": "paper events", "n_games": 100,
                            "rows": rows, "running": True})
    assert "1 of 4 opponents played" in t and "still playing" in t
    line = next(x for x in t.splitlines() if "Izzet Affinity" in x)
    assert "9.8%" in line and "60% +-10" in line and "60-40" in line and "51% (n=1286)" in line and "earlier run" in line
    assert "not played" in t and "no list on file" in t and "failed" in t and "Bad: boom" in t
    assert "Boros Energy (Modern): 3 Goblin Bombardment" in t and "Izzet Affinity: 4 Mishra's Bauble" in t and "No total on purpose" in t


def test_button_starts_and_stops(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import analysis.forge_runner as R
    import gui.tabs.simulate as S
    tab = S.SimulateTab()
    if not tab._active:                     # no simulator on this machine: nothing to pick
        return
    monkeypatch.setattr(R, "find_forge", lambda *a: FORGE)
    started = {}

    class Worker:
        def __init__(self, fn, kwargs):
            started.update(kwargs, fn=fn)

        def __getattr__(self, _name):
            return type("Sig", (), {"connect": lambda *a: None, "__call__": lambda *a: None})()
    monkeypatch.setattr(S, "DataLoadWorker", Worker)
    tab._on_run_forge_field()
    assert started["fn"] is S._run_forge_field and started["games"] == 100 and started["top"] == 8
    assert tab._forge_field_btn.text() == "Stop Forge" and not tab._forge_btn.isEnabled()
    tab._on_run_forge_field()
    assert started["stop"].is_set()
    tab._workers.clear(); tab._on_finished()
    assert tab._forge_field_btn.text() == "Field in Forge" and tab._forge_btn.isEnabled() and tab._run_btn.isEnabled()
    assert app is not None
