"""#69: the inputs that only update when run show their age."""
import sqlite3
from datetime import date

from analysis.input_freshness import describe_inputs, input_freshness

TODAY = date(2026, 12, 3)


def _db():
    con = sqlite3.connect(":memory:")
    con.executescript("""
        CREATE TABLE guides (id INTEGER PRIMARY KEY, date TEXT, format TEXT);
        CREATE TABLE matchup_matrix (format TEXT, archetype_a TEXT, archetype_b TEXT,
                                     winrate REAL, matches INTEGER, fetched_at TEXT);
        CREATE TABLE predictions (id INTEGER PRIMARY KEY, created_at TEXT, format TEXT,
                                  validated_at TEXT);
        CREATE TABLE untapped_premium_matchup_snapshots (id INTEGER PRIMARY KEY,
                                  captured_at_utc TEXT, event_name TEXT);
    """)
    return con


def _by_name(rows):
    return {r["name"]: r for r in rows}


def test_reads_the_newest_date_of_each_input():
    con = _db()
    con.executemany("INSERT INTO guides (date, format) VALUES (?, ?)",
                    [("31/10/2025", "modern"), ("01/02/2025", "modern")])   # dd/mm/yyyy, as stored
    con.execute("INSERT INTO matchup_matrix VALUES ('modern','A','B',0.5,10,'2026-04-24T10:00:00Z')")
    con.execute("INSERT INTO predictions (created_at, format, validated_at) "
                "VALUES ('2026-11-30T06:00:00Z','modern','2026-12-01T06:00:00Z')")
    rows = _by_name(input_freshness("modern", con=con, today=TODAY))
    assert rows["Sideboard guides"]["last"] == "2025-10-31"
    assert rows["Sideboard guides"]["days"] == 398 and rows["Sideboard guides"]["stale"]
    assert rows["Scraped matchup matrix"]["last"] == "2026-04-24" and rows["Scraped matchup matrix"]["stale"]
    assert rows["Predictions (newest made)"]["days"] == 3 and not rows["Predictions (newest made)"]["stale"]
    assert rows["Predictions (last scored)"]["days"] == 2


def test_never_scored_predictions_read_as_never_run():
    con = _db()
    con.execute("INSERT INTO predictions (created_at, format) VALUES ('2026-08-23','modern')")
    row = _by_name(input_freshness("modern", con=con, today=TODAY))["Predictions (last scored)"]
    assert row["last"] is None and row["stale"] and row["rows"] == 0


def test_format_filter_and_all():
    con = _db()
    con.execute("INSERT INTO guides (date, format) VALUES ('2026-12-01','Standard')")
    assert _by_name(input_freshness("modern", con=con, today=TODAY))["Sideboard guides"]["last"] is None
    assert _by_name(input_freshness("standard", con=con, today=TODAY))["Sideboard guides"]["days"] == 2
    assert _by_name(input_freshness("all", con=con, today=TODAY))["Sideboard guides"]["days"] == 2


def test_missing_tables_do_not_raise():
    rows = input_freshness("modern", con=sqlite3.connect(":memory:"), today=TODAY)
    assert len(rows) == 5 and all(r["last"] is None for r in rows)


def test_tooltip_lines_mark_stale_inputs():
    con = _db()
    con.execute("INSERT INTO guides (date, format) VALUES ('31/10/2025','modern')")
    con.execute("INSERT INTO predictions (created_at, format) VALUES ('2026-12-02','modern')")
    lines = describe_inputs(input_freshness("modern", con=con, today=TODAY))
    assert lines[0].startswith("! Sideboard guides: 2025-10-31 (398d ago")
    assert lines[1].startswith("! Scraped matchup matrix: never run")
    assert lines[2].startswith("  Predictions (newest made): 2026-12-02 (1d ago")


def test_dashboard_tooltip_block():
    from gui.tabs.dashboard import DashboardTab
    assert DashboardTab._inputs_tooltip(None) == ""
    con = _db()
    con.execute("INSERT INTO guides (date, format) VALUES ('31/10/2025','modern')")
    tip = DashboardTab._inputs_tooltip(input_freshness("modern", con=con, today=TODAY))
    assert "Other inputs" in tip and "Sideboard guides: 2025-10-31" in tip


def test_untapped_premium_age_ignores_the_format_filter():
    """No format column (MTGA event names), so every format sees the same age.
    An expired cookie shows up as this date no longer moving."""
    con = _db()
    con.execute("INSERT INTO untapped_premium_matchup_snapshots (captured_at_utc, event_name) "
                "VALUES ('2026-05-10T12:00:00+00:00', 'Traditional_Ladder')")
    for fmt in ("modern", "all", None):
        row = _by_name(input_freshness(fmt, con=con, today=TODAY))["Untapped premium (newest across formats)"]
        assert row["last"] == "2026-05-10" and row["days"] == 207 and row["stale"]


def test_untapped_premium_tooltip_says_newest_across_formats():
    """A fresh Pioneer snapshot must not read as fresh *Standard* data."""
    from gui.tabs.dashboard import DashboardTab
    con = _db()
    con.executemany("INSERT INTO untapped_premium_matchup_snapshots (captured_at_utc, event_name) "
                    "VALUES (?, ?)", [("2026-05-10T12:00:00+00:00", "Traditional_Ladder"),
                                      ("2026-12-05T12:00:00+00:00", "Traditional_Explorer_Ladder")])
    tip = DashboardTab._inputs_tooltip(input_freshness("standard", con=con, today=TODAY))
    assert "Untapped premium (newest across formats): 2026-12-05" in tip
