"""#69: three hand-checked predictions -- a deck that stays on top, one that
grows, one that vanishes -- and the rule that a week is only scored once it
has ended."""
import sqlite3
from datetime import datetime, timedelta

import pytest

from analysis import predictions as P


def _monday(weeks_ago):
    d = datetime.now().date()
    return d - timedelta(days=d.weekday()) - timedelta(weeks=weeks_ago)


def _seed(week_start, field):
    """One 20-deck event inside the week starting `week_start`."""
    import db.database as dbm
    dbm.init_db()
    con = sqlite3.connect(dbm.DB_PATH)
    con.execute("INSERT INTO events (source_id, source, name, date, format, event_type, url) "
                "VALUES (?,?,?,?,?,?,?)",
                (f"e{week_start}", "mtgtop8", "Event", (week_start + timedelta(days=2)).isoformat(),
                 "modern", "paper", "u"))
    eid = con.execute("SELECT last_insert_rowid()").fetchone()[0]
    place = 0
    for arch, n in field:
        for _ in range(n):
            place += 1
            con.execute("INSERT INTO decks (event_id, source_id, player, archetype, placement, url) "
                        "VALUES (?,?,?,?,?,?)", (eid, f"d{week_start}{place}", f"P{place}", arch, place, "u"))
    con.commit()
    con.close()


def _predict(target, rows):
    P._ensure_predictions_table()
    import db.database as dbm
    con = sqlite3.connect(dbm.DB_PATH)
    for arch, ptype, rank, signals in rows:
        con.execute("INSERT INTO predictions (created_at, format, archetype, prediction_type, "
                    "predicted_rank, signals, target_week) VALUES (?,?,?,?,?,?,?)",
                    ("2026-01-01", "modern", arch, ptype, rank, signals, target.isoformat()))
    con.commit()
    con.close()


def _results():
    import db.database as dbm
    con = sqlite3.connect(dbm.DB_PATH)
    try:
        return {(r[0], r[1]): r[2] for r in con.execute(
            "SELECT archetype, prediction_type, correct FROM predictions")}
    finally:
        con.close()


@pytest.fixture(autouse=True)
def _point_predictions_at_the_test_db(monkeypatch):
    import db.database as dbm
    import analysis.win_rates as wr
    monkeypatch.setattr(P, "DB_PATH", dbm.DB_PATH)
    wr._query_cache.clear()


def test_three_hand_checked_cases():
    week = _monday(2)                                   # a week that has ended
    # 20 decks: Stays 8 (40%), Grower 6 (30%), Other 6. "Gone" is absent.
    _seed(week, [("Stays", 8), ("Grower", 6), ("Other", 6)])
    _predict(week, [
        ("Stays", "top_meta", 1, "{}"),                              # is rank 1 -> correct
        ("Grower", "trending_up", None, '{"recent_share": 0.10}'),   # 10% -> 30% -> correct
        ("Gone", "top_meta", 2, "{}"),                               # not in the field -> wrong
        ("Gone", "trending_down", None, '{"recent_share": 0.10}'),   # 10% -> 0% -> correct
        ("Grower", "trending_down", None, '{"recent_share": 0.10}'), # grew -> wrong
    ])
    out = P.validate_predictions("modern")
    assert out == {"validated": 5, "correct": 3, "wrong": 2}
    r = _results()
    assert r[("Stays", "top_meta")] == 1
    assert r[("Grower", "trending_up")] == 1
    assert r[("Gone", "top_meta")] == 0
    assert r[("Gone", "trending_down")] == 1
    assert r[("Grower", "trending_down")] == 0


def test_a_week_is_not_scored_before_it_ends():
    week = _monday(0)                                   # this week: still running
    _seed(week, [("Stays", 8), ("Other", 12)])
    _predict(week, [("Stays", "top_meta", 1, "{}")])
    assert P.validate_predictions("modern") == {"validated": 0, "correct": 0, "wrong": 0}
    assert _results()[("Stays", "top_meta")] is None


def test_renamed_archetype_still_matches():
    week = _monday(2)
    _seed(week, [("Merfolk", 10), ("Other", 10)])
    _predict(week, [("Merfolks", "top_meta", 1, "{}")])    # old spelling in the prediction
    assert P.validate_predictions("modern")["correct"] == 1
