"""A sideboard plan can say which build of the opposing deck it is for."""
import sqlite3

from db import saved_decks as S

OLD = "id, deck_id, opponent_archetype, play_in, play_out, draw_in, draw_out, notes, difficulty, updated_at"


def _deck():
    return S.save_deck(name="T", format_name="modern", archetype="Esper Blink", mainboard={"Plains": 60}, sideboard={"X": 15})


def test_old_database_gains_the_column_and_nothing_else_changes():
    import db.database as dbm
    S._ensure_tables()
    con = sqlite3.connect(dbm.DB_PATH)
    con.executescript("""DROP TABLE saved_sb_plans;
        CREATE TABLE saved_sb_plans (id INTEGER PRIMARY KEY AUTOINCREMENT, deck_id INTEGER NOT NULL,
            opponent_archetype TEXT NOT NULL DEFAULT '', play_in TEXT NOT NULL DEFAULT '[]', play_out TEXT NOT NULL DEFAULT '[]',
            draw_in TEXT NOT NULL DEFAULT '[]', draw_out TEXT NOT NULL DEFAULT '[]', notes TEXT NOT NULL DEFAULT '',
            difficulty TEXT NOT NULL DEFAULT 'Medium', updated_at TEXT NOT NULL, UNIQUE(deck_id, opponent_archetype));
        INSERT INTO saved_sb_plans VALUES (7, 1, 'Izzet Affinity', '["A"]', '["B"]', '[]', '[]', 'my "own" words', 'Hard', '2026-05-01T00:00:00Z');""")
    before = con.execute(f"SELECT {OLD} FROM saved_sb_plans").fetchall()
    con.close()
    for _ in range(2):                          # running it again is harmless
        S._ensure_tables()
    con = sqlite3.connect(dbm.DB_PATH)
    assert con.execute(f"SELECT {OLD} FROM saved_sb_plans").fetchall() == before
    assert con.execute("SELECT opp_build FROM saved_sb_plans").fetchall() == [(None,)]
    con.close()


def test_a_save_that_does_not_mention_the_build_keeps_it():
    d = _deck()
    S.save_sb_plan(d, "Eldrazi Tron", play_in=["A"], play_out=["B"], opp_build="Mind Stone + Chalice")
    S.save_sb_plan(d, "Eldrazi Tron", play_in=["C"], play_out=["B"])
    p = S.get_sb_plan(d, "Eldrazi Tron")
    assert p["opp_build"] == "Mind Stone + Chalice" and p["play_in"] == ["C"]
    S.save_sb_plans_atomic(d, [{"opponent_archetype": "Eldrazi Tron", "play_in": ["D"], "play_out": ["B"]},
                               {"opponent_archetype": "Domain Zoo", "opp_build": "no Leyline"}])
    got = {p["opponent_archetype"]: p["opp_build"] for p in S.get_sb_plans(d)}
    assert got == {"Eldrazi Tron": "Mind Stone + Chalice", "Domain Zoo": "no Leyline"}
    S.save_sb_plan(d, "Eldrazi Tron", opp_build="")
    assert S.get_sb_plan(d, "Eldrazi Tron")["opp_build"] == ""


def _list(i, **cards):
    return {"id": i, "main": {"Plains": 40, **cards}}


def test_build_names_come_from_the_lists():
    from analysis.variants import build_names
    a = [_list(i, **{"Mind Stone": 4, "Chalice": 3, "Relic": 3}) for i in range(8)]
    b = [_list(100 + i, **{"Talisman": 4, "Mycospawn": 4, "Boulder": 2}) for i in range(6)]
    assert build_names(a + b) == ["Mind Stone + Chalice", "Mycospawn + Talisman"]
    assert build_names(a) == [] and build_names([]) == []           # one build: nothing to tell apart


def test_shown_with_the_plan_and_escaped():
    from gui.tabs.prep_checklist import _format_plan_html
    plan = {"play_in": ["A"], "play_out": ["B"], "opp_build": "4 <Relic>"}
    assert "Their build:</b> 4 &lt;Relic&gt;" in _format_plan_html(plan, "Eldrazi Tron")
    assert "Their build" not in _format_plan_html({"play_in": ["A"], "play_out": ["B"], "opp_build": None}, "X")


def test_dialog_keeps_what_was_typed(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import analysis.win_rates as W
    import gui.tabs.my_decks as MD
    import gui.tabs.prep_checklist as P
    monkeypatch.setattr(W, "recent_meta_standings", lambda *a, **k: [])
    monkeypatch.setattr(P, "current_build_names", lambda fmt, opp: ["Mind Stone + Chalice"] if opp == "Eldrazi Tron" else [])
    dlg = MD._SBPlanDialog(plan={"opponent_archetype": "Eldrazi Tron", "opp_build": "my words"}, format_name="modern")
    assert dlg.get_data()["opp_build"] == "my words" and dlg._build.itemText(0) == "Mind Stone + Chalice"
    new = MD._SBPlanDialog(format_name="modern")
    new._opp.setCurrentText("Eldrazi Tron"); new._offer_builds()
    assert new.get_data()["opp_build"] == "" and new._build.count() == 1        # offered, never filled in for him
    assert app is not None
