"""#68: per-archetype and date-windowed lookups use an index instead of scanning."""
from db.database import get_connection, init_db
import pytest

from db.formats import format_clause
from db.helpers import SQL_NORM_DATE


def _plan(sql, params):
    init_db()
    c = get_connection()
    try:
        return " ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN " + sql, params))
    finally:
        c.close()


def test_archetype_lookup_uses_the_index():
    plan = _plan("SELECT dc.card_id FROM decks d "
                 "JOIN deck_cards dc ON dc.deck_id = d.id WHERE d.archetype = ?", ("Merfolk",))
    assert "idx_decks_arch" in plan, plan
    assert "SCAN d" not in plan and "SCAN decks" not in plan, plan


@pytest.mark.parametrize("fmt", ["Modern", "all"])
def test_events_date_window_uses_the_expression_index(fmt):
    # Production shape: format_clause (lower(...)) + win_rates._DATE_KEY on an aliased column.
    clause, params = format_clause(fmt, "e.format")
    plan = _plan("SELECT d.archetype FROM decks d JOIN events e ON e.id = d.event_id "
                 f"WHERE {SQL_NORM_DATE.format(col='e.date')} >= ?" + clause,
                 ["2026-06-01", *params])
    assert "idx_events_lfmt_normdate (<expr>=? AND <expr>>?)" in plan, plan


@pytest.mark.parametrize("fmt", ["Modern", "all"])
def test_matches_date_window_uses_the_expression_index(fmt):
    clause, params = format_clause(fmt)
    plan = _plan("SELECT COUNT(*) FROM matches "
                 f"WHERE {SQL_NORM_DATE.format(col='event_date')} >= ?" + clause,
                 ["2026-06-01", *params])
    assert "idx_matches_lfmt_normdate (<expr>=? AND <expr>>?)" in plan, plan


def test_window_results_unchanged_across_both_date_shapes():
    # The index must not change answers: dd/mm/yy and ISO rows both filter correctly.
    init_db()
    c = get_connection()
    try:
        c.executemany("INSERT INTO events (source, source_id, date, format) VALUES (?,?,?,?)",
                      [("t", "1", "15/07/26", "modern"), ("t", "2", "2026-07-20", "modern"),
                       ("t", "3", "01/01/26", "modern"), ("t", "4", "2026-08-01", "pioneer")])
        def count(fmt):
            clause, params = format_clause(fmt)
            return c.execute(f"SELECT COUNT(*) FROM events WHERE {SQL_NORM_DATE.format(col='date')}"
                             " >= ?" + clause, ["2026-07-01", *params]).fetchone()[0]
        n_modern, n_all = count("Modern"), count("all")
    finally:
        c.close()
    assert (n_modern, n_all) == (2, 3)


@pytest.mark.parametrize("order", [0, 1])
def test_unique_player_dedup_tie_break_is_order_independent(order):
    # Equal placement used to keep whichever row came first, so a plan change could change
    # standings. Now: best placement, then newest event (either stored shape), then lowest id.
    from core.query_engine.dedup_filters import filter_unique_player_decks
    old = {"player": "P", "deck_fingerprint": "f", "placement": 1, "deck_id": 3, "date": "2026-07-20"}
    new = {"player": "p", "deck_fingerprint": "f", "placement": 1, "deck_id": 7, "date": "25/07/26"}
    worse = {"player": "P", "deck_fingerprint": "f", "placement": 2, "deck_id": 1, "date": "30/07/26"}
    twin = dict(new, deck_id=5, date="2026-07-25")  # same day as `new`, lower id
    rows = [old, new, worse]
    assert filter_unique_player_decks(rows if order else rows[::-1]) == [new]
    rows = [new, twin]
    assert filter_unique_player_decks(rows if order else rows[::-1]) == [twin]


@pytest.mark.parametrize("sort_by", ["appearances", "avg_points"])
@pytest.mark.parametrize("beta_first", [True, False])
def test_standings_exact_tie_at_cutoff_is_order_independent(tmp_path, monkeypatch,
                                                           sort_by, beta_first):
    # Two archetypes with identical stats used to come back in SQL row order, so top=1
    # flipped when the planner picked a different index. Ties now break on the label.
    import sqlite3
    from datetime import datetime
    import db.database as dbm
    from analysis import win_rates as wr
    monkeypatch.setattr(dbm, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(dbm, "ARCHIVE_PATH", str(tmp_path / "t_arch.db"))
    dbm.init_db()
    wr._query_cache.clear()
    con = sqlite3.connect(dbm.DB_PATH)
    # Same format and date: rows come back in insertion order, so without the label
    # tie-break the first-inserted archetype wins.
    for arch in (["Beta", "Alpha"] if beta_first else ["Alpha", "Beta"]):
        eid = con.execute("INSERT INTO events (source_id, source, name, date, format, event_type,"
                          " url) VALUES (?,?,?,?,?,?,?)",
                          (arch, "mtgtop8", arch, "2026-07-10", "modern", "paper", "u")).lastrowid
        for p in range(1, 4):
            con.execute("INSERT INTO decks (event_id, source_id, player, archetype, placement,"
                        " url) VALUES (?,?,?,?,?,?)", (eid, f"{arch}{p}", f"{arch}{p}", arch, p, "u"))
    con.commit()
    con.close()
    for fmt, want in (("modern", "Alpha"), ("all", "Alpha (Modern)")):
        rows = wr.get_meta_standings(fmt, since=datetime(2026, 7, 1), top=1,
                                     min_appearances=1, sort_by=sort_by)
        assert [r["archetype"] for r in rows] == [want]
