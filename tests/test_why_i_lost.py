"""One-line "why I lost", kept as the last line of match_log.notes."""
import pytest

from db import match_log as M

IMPORTED = "MTGO import; opp deck inferred from 5 cards seen (confidence 0.8)"


def test_the_rest_of_the_notes_is_never_changed():
    a = M.with_loss_reason(IMPORTED, "Misplay:  missed\n lethal ")
    assert a == IMPORTED + "\nLost because: Misplay: missed lethal" and M.loss_reason(a) == "Misplay: missed lethal"
    b = M.with_loss_reason(a, "Mulligans")
    assert b == IMPORTED + "\nLost because: Mulligans" and M.with_loss_reason(b, "") == IMPORTED
    assert M.with_loss_reason("", "Mulligans") == "Lost because: Mulligans" and M.with_loss_reason("Lost because: Mulligans", "") == ""
    mine = "Lost because: my own words, line one\nsecond line\n"          # not the last line: his text, not a reason
    assert M.loss_reason(mine) == "" and M.with_loss_reason(mine, "") == mine
    assert M.with_loss_reason(None, "") == "" and M.loss_reason(None) == ""


def test_save_touches_only_the_notes_of_that_match():
    ids = [M.save_match("RCQ", "2026-12-30", "modern", i, "Boros Energy", opp, result=res, notes="Bo3", swap_notes="in: 1 X")
           for i, (opp, res) in enumerate((("Amulet Titan", "loss"), ("Izzet Prowess", "loss"), ("Eldrazi Tron", "win")), 1)]
    before = {m["id"]: m for m in M.get_matches()}
    M.set_loss_reason(ids[0], "Misplay: missed lethal")
    after = {m["id"]: m for m in M.get_matches()}
    assert after[ids[0]] == {**before[ids[0]], "notes": "Bo3\nLost because: Misplay: missed lethal"}
    assert after[ids[1]] == before[ids[1]] and after[ids[2]] == before[ids[2]]
    with pytest.raises(ValueError):
        M.set_loss_reason(999999, "Misplay")


def _m(opp, result, why=""):
    return {"id": 1, "opp_deck": opp, "result": result, "notes": M.with_loss_reason("Bo3", why)}


def test_tally():
    t = M.loss_reason_tally([_m("Amulet Titan", "loss", "Misplay: missed lethal"), _m("Amulet Titan", "loss", "Misplay"),
                             _m("Boros Energy", "loss", "Mulligans"), _m("Boros Energy", "loss"), _m("Boros Energy", "win", "x")])
    assert (t["losses"], t["tagged"], t["reasons"]) == (4, 3, [("Misplay", 2), ("Mulligans", 1)])
    assert t["by_opp"] == {"Amulet Titan": [("Misplay", 2)], "Boros Energy": [("Mulligans", 1)]}


def test_reloading_a_long_log_does_not_freeze(monkeypatch):
    import time
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from db.database import init_db
    init_db()
    import gui.tabs.match_log as L
    monkeypatch.setattr(L.MatchLogTab, "_load_matches", lambda self: None)
    tab = L.MatchLogTab()
    tab.resize(1200, 700); tab.show()
    rows = [dict(_m("Amulet Titan", "loss"), id=i, event_name="League", event_date="2026-12-30") for i in range(500)]
    tab._populate_table(rows); app.processEvents()
    began = time.monotonic()
    tab._populate_table(rows)
    assert time.monotonic() - began < 5                 # took over 50 s when the rows were refilled in place
    tab.cleanup(); tab.hide()


def test_match_log_screen(monkeypatch):
    from PyQt6.QtWidgets import QApplication, QMenu
    app = QApplication.instance() or QApplication([])
    from db.database import init_db
    init_db()
    import gui.tabs.match_log as L
    monkeypatch.setattr(L.MatchLogTab, "_load_matches", lambda self: None)
    tab = L.MatchLogTab()
    mid = M.save_match("RCQ", "2026-12-30", "modern", 1, "Boros Energy", "Amulet Titan", result="loss", notes="Bo3")
    M.save_match("RCQ", "2026-12-30", "modern", 2, "Boros Energy", "Izzet Prowess", result="win")
    tab._matches = sorted((m for m in M.get_matches() if m["event_name"] == "RCQ" and m["id"] >= mid), key=lambda m: m["id"])
    tab._populate_table(tab._matches); tab._refresh_why()
    cell = lambda r: tab._table.item(r, L._WHY_COL).text()
    assert cell(0) == "add" and cell(1) == "" and "nothing noted yet" in tab._why_lbl.text()
    acts = tab._reason_actions(QMenu(), tab._matches[0])
    assert list(acts.values()) == [*M.LOSS_REASONS, None]                    # nothing to clear yet
    tab._save_reason(0, "Mulligans")
    assert cell(0) == "Mulligans" and "(1 of 1 losses noted): Mulligans 1" in tab._why_lbl.text()
    assert "Amulet Titan: Mulligans 1" in tab._why_lbl.toolTip()
    assert next(m for m in M.get_matches() if m["id"] == mid)["notes"] == "Bo3\nLost because: Mulligans"
    tab._save_reason(0, "")
    assert cell(0) == "add"
    tab.cleanup()
