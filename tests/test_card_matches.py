"""Matches whose decks are named by their cards, kept out of the main database."""
import json
import os
import sqlite3

import pytest

import analysis.card_matches as C
import analysis.win_rates as W
from scripts import import_decklistcache as I

MIDRANGE = {"Kaito": 4, "Deep-Cavern Bat": 4, "Push": 4, "Island": 24, "Duress // Other": 4, "Filler": 20}
LANDFALL = {"Llanowar Elves": 4, "Sapling Nursery": 4, "Badgermole Cub": 4, "Forest": 24, "Fill": 24}


def _namer():
    return C.Namer({i: ("Dimir Midrange", MIDRANGE) for i in range(4)} | {9: ("Mono Green Landfall", LANDFALL)})


def test_names_by_cards_not_by_basics():
    n = _namer()
    assert n.name({**MIDRANGE, "Duress // Other": 0, "Duress": 4, "Island": 20, "Swamp": 4}) == "Dimir Midrange"
    assert n.name(LANDFALL) == "Mono Green Landfall"
    assert n.name({"Island": 40, "Something Else": 20}) is None and n.name({}) is None
    assert n.name(LANDFALL, skip=[9]) is None


def test_no_name_when_the_closest_lists_disagree():
    n = C.Namer({1: ("A", MIDRANGE), 2: ("B", MIDRANGE)})
    assert n.name(MIDRANGE) is None


def _doc():
    side = lambda p, main: {"Player": p, "Mainboard": [{"Count": k, "CardName": c} for c, k in main.items()]}
    return {"Tournament": {"Date": "2026-09-05T00:00:00", "Uri": "https://melee.gg/Tournament/View/77", "Formats": "Standard"},
            "Decks": [side("Ann", MIDRANGE), side("Bob", LANDFALL), side("Cy", {"Odd": 60})],
            "Rounds": [{"RoundName": "Round 1", "Matches": [{"Player1": "Ann", "Player2": "Bob", "Result": "2-1-0"},
                                                            {"Player1": "Cy", "Player2": "-", "Result": "2-0-0"}]},
                       {"RoundName": "Round 2", "Matches": [{"Player1": "Cy", "Player2": "Ann", "Result": "0-2-0"}]},
                       {"RoundName": "Finals", "Matches": [{"Player1": "Bob", "Player2": "Ann", "Result": "2-0-0"}]}]}


OURS = [(1, "bob", "ann", "Mono Green", "Dimir Uldaros", "player2"),      # the same match, seats the other way round
        (2, "Cy", "Ann", "Typed Name", "Dimir Uldaros", "player2"),
        (3, "Ann", "Dee", "Dimir Uldaros", "Burn", "draw"),               # only we have it
        (2, "Cy", "Anne-Marie", "Typed Name", "Dimir", "player2"),        # Cy already played round 2: respelled
        (9, "Ann", "Bob", "Dimir Uldaros", "Mono Green", "player2")]      # melee's number for the final


def test_event_keeps_every_match_once():
    rows, n = I.read_event(_doc(), _namer(), OURS)
    assert rows == [("Round 1", "Ann", "Bob", "Dimir Midrange", "Mono Green Landfall", "player1"),
                    ("Round 2", "Cy", "Ann", "Typed Name", "Dimir Midrange", "player2"),
                    ("Finals", "Bob", "Ann", "Mono Green Landfall", "Dimir Midrange", "player1"),
                    ("Round 3", "Ann", "Dee", "Dimir Midrange", "Burn", "draw")]
    assert n["carried over from our own rows"] == 1 and n["ours, same match under another spelling"] == 1
    assert len(I.read_event(_doc(), _namer())[0]) == 2          # without ours: Cy has no name


def test_results():
    assert [I.result_of(x) for x in ("2-1-0", "0-2-0", "1-1-1", "0-0-0", "", None)] == ["player1", "player2", "draw", None, None, None]
    assert I.event_key("MTGmelee", "https://melee.gg/Tournament/View/77") == "mtgmelee_77"
    assert I.event_key("MTGO", "https://www.mtgo.com/decklist/standard-x-2026/") == "mtgo:standard-x-2026"


@pytest.fixture
def typed():
    """Our own rows: event 77 (typed names) and event 88 (nothing held for it)."""
    import db.database as dbm
    from db.matches_queries import save_matches
    dbm.init_db()
    row = lambda ev, i, a, b, res: dict(event_id=ev, round=i, player1=f"p{i}", player2=f"q{i}", player1_arch=a, player2_arch=b,
                                        winner_arch=a if res == "player1" else b, result=res, format="standard", event_date="2026-09-05")
    save_matches([row("mtgmelee_77", i, "Dimir Uldaros", "Mono Green Landfall", "player1") for i in range(12)]
                 + [row("mtgmelee_88", i, "Dimir Midrange", "Mono Green Landfall", "player2") for i in range(12)])
    W._query_cache.clear()
    yield
    W._query_cache.clear()


def _cards(n, fmt="standard"):
    return [("mtgmelee_77", f"Round {i}", f"p{i}", f"q{i}", "Mono Green Landfall", "Dimir Midrange", "player2", fmt, "2026-09-05")
            for i in range(n)]


def test_win_rates_use_the_card_names_and_never_both(typed):
    get = lambda **k: W.get_real_matchup_winrates("standard", min_matches=5, min_arch_appearances=1, **k)
    before = get()
    assert before["Dimir Uldaros"]["Mono Green Landfall"]["total"] == 12
    I.save(_cards(12), "standard", "2026-08-11"); W._query_cache.clear()
    after = get()
    assert "Dimir Uldaros" not in after
    c = after["Dimir Midrange"]["Mono Green Landfall"]
    assert (c["wins"], c["losses"], c["total"]) == (12, 12, 24)             # 12 by cards + 12 from event 88, none twice
    from datetime import datetime
    assert get(since=datetime(2026, 10, 1)) == {}                          # dates apply to both
    assert W.get_real_matchup_winrates("modern", min_matches=1, min_arch_appearances=1) == {}
    I.save(_cards(12), "standard", "2026-08-11")                           # again: replaced, not added
    con = sqlite3.connect(C.path())
    assert con.execute("SELECT COUNT(*) FROM card_matches").fetchone()[0] == 12
    con.close()
    os.remove(C.path()); W._query_cache.clear()
    assert get() == before                                                  # deleting the file undoes it


def test_command_reports_first_and_never_touches_the_database(tmp_path, typed, capsys, monkeypatch):
    import db.database as dbm
    folder = tmp_path / "Tournaments" / "MTGmelee" / "2026" / "09" / "05"
    folder.mkdir(parents=True)
    (folder / "x.json").write_text(json.dumps(_doc()), encoding="utf-8")
    (folder / "bad.json").write_text("{", encoding="utf-8")
    monkeypatch.setattr(I, "known_lists", lambda *a: {i: ("Dimir Midrange", MIDRANGE) for i in range(4)} | {9: ("Mono Green Landfall", LANDFALL)})
    con = sqlite3.connect(dbm.DB_PATH); before = con.execute("SELECT * FROM matches").fetchall()
    assert I.main([str(tmp_path), "standard", "--since", "2026-08-11"]) == 0
    assert "Report only" in capsys.readouterr().out and not os.path.exists(C.path())
    assert I.main([str(tmp_path), "standard", "--since", "2026-08-11", "--commit"]) == 0
    assert os.path.exists(C.path()) and con.execute("SELECT * FROM matches").fetchall() == before
    con.close()
