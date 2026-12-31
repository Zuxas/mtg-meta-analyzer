import json
import sqlite3

import analysis.legality as L
from analysis.card_text import is_damage_removal


def _con():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE card_data (name, legalities, enriched_at, type_line, oracle_text)")
    ok, bad = json.dumps({"modern": "legal"}), json.dumps({"modern": "banned"})
    con.executemany("INSERT INTO card_data VALUES (?,?,?,?,?)", [
        ("Plains", ok, "2026-03-01", "Basic Land - Plains", ""),
        ("Bolt", ok, "2026-03-01", "Instant", ""),
        ("Rat", ok, "2026-03-01", "Creature", "A deck can have any number of cards named Rat."),
        ("Nazgul", ok, "2026-03-01", "Creature", "A deck can have up to nine cards named Nazgul."),
        ("Wear / Tear", bad, "2026-03-01", "Instant", ""),
        ("Wear // Tear", ok, "2026-12-30", "Instant", ""),
        ("Phlage", bad, "2026-12-30", "Creature", "")])
    return con


def _issues(main, side=None):
    return [(i["card"], i["issue"]) for i in L.check_list(main, side or {}, "modern", _con())["issues"]]


def test_61_cards_and_a_short_sideboard_are_legal():
    assert _issues({"Plains": 57, "Bolt": 4}, {"Rat": 14}) == []


def test_sizes_copies_bans_and_unknown_names():
    assert "at least 60" in _issues({"Plains": 59})[0][1]
    assert "At most 15" in _issues({"Plains": 60}, {"Rat": 16})[0][1]
    assert _issues({"Plains": 57, "Bolt": 3}, {"Bolt": 2}) == [("Bolt", "At most 4 copies")]
    assert _issues({"Plains": 51, "Nazgul": 9}) == []
    assert _issues({"Plains": 56, "Phlage": 4}) == [("Phlage", "Banned in modern")]
    assert "not recognised" in _issues({"Plains": 59, "Slight of Hand": 1})[0][1]


def test_a_split_card_uses_the_row_scryfall_keeps_current():
    assert _issues({"Plains": 58, "Wear / Tear": 1, "Wear/Tear": 1}) == []


def test_data_age_is_the_last_refresh_not_the_last_change(monkeypatch):
    monkeypatch.setattr(L, "legalities_checked_on", lambda: "2026-12-28")
    assert L.check_list({"Plains": 60}, {}, "modern", _con())["oldest"] == "2026-12-28"


def test_that_much_damage_is_removal():
    assert is_damage_removal("When you do, it deals that much damage to that permanent.")


def test_recent_lists_show_the_counts():
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from gui.widgets.archetype_detail import _make_recent_grid
    t = _make_recent_grid([{"placement": 1, "date": "2026-12-29", "mainboard": {"Bolt": 4, "Ajani": 3}, "event_name": "x"},
                           {"placement": 2, "date": "2026-12-28", "mainboard": {"Bolt": 4, "Zoo": 2}, "event_name": "x"}])
    rows = {t.item(r, 0).text(): (t.item(r, 1).text(), t.item(r, 2).text()) for r in range(t.rowCount())}
    assert rows == {"Bolt": ("4", "4"), "Ajani": ("3", ""), "Zoo": ("", "2")} and app
