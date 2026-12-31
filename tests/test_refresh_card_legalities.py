"""Card legality refresh: the right bulk entry per name, and only differing rows change."""
import json
import sqlite3

from scripts.refresh_card_legalities import bulk_legalities, plan

LEGAL = {"standard": "legal", "modern": "legal"}
NOPE = {"standard": "not_legal", "modern": "not_legal"}


def test_a_real_card_beats_a_token_or_souvenir_of_the_same_name():
    cards = [{"name": "Abrade", "layout": "art_series", "set_type": "memorabilia", "legalities": NOPE},
             {"name": "Abrade", "layout": "normal", "set_type": "expansion", "legalities": LEGAL},
             {"name": "Abrade", "layout": "token", "set_type": "token", "legalities": NOPE}]
    assert bulk_legalities(cards)["Abrade"] == LEGAL
    assert bulk_legalities(list(reversed(cards)))["Abrade"] == LEGAL          # order does not matter


def test_face_names_are_indexed_but_never_override_a_card():
    cards = [{"name": "Front // Back", "layout": "transform", "legalities": LEGAL,
              "card_faces": [{"name": "Front"}, {"name": "Back"}]},
             {"name": "Back", "layout": "normal", "legalities": {"standard": "banned", "modern": "legal"}}]
    out = bulk_legalities(cards)
    assert out["Front"] == LEGAL and out["Front // Back"] == LEGAL
    assert out["Back"]["standard"] == "banned"


def test_plan_lists_only_rows_that_differ():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE card_data (name TEXT PRIMARY KEY, legalities TEXT, enriched_at TEXT)")
    con.executemany("INSERT INTO card_data VALUES (?,?,?)", [
        ("Stale", json.dumps(NOPE), "2026-03-20"), ("Fresh", json.dumps(LEGAL), "2026-03-20"),
        ("Unknown", json.dumps(NOPE), "2026-03-20"), ("Broken", "not json", "2026-03-20")])
    legal = {"Stale": LEGAL, "Fresh": LEGAL, "Broken": LEGAL}
    assert sorted(n for n, _o, _n in plan(con, legal)) == ["Broken", "Stale"]
