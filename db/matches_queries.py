"""
DB helpers for the real match results table.

Schema (created on first use in active DB):
    matches (id, event_id, round, player1, player2,
             player1_arch, player2_arch, winner_arch,
             result, format, event_date, source)

result values: 'player1' | 'player2' | 'draw'
source values: 'mtgmelee' | 'bracket_finals' | 'bracket_sf' | 'bracket_qf'
"""

import logging

from db.database import get_connection
from db.helpers import ensure_table as _do_ensure, SQL_NORM_DATE
from db.match_exclusions import CREATE_SQL as EXCLUSIONS_CREATE_SQL, load_registry, split_rows

log = logging.getLogger(__name__)

# Rows the last save_matches() call refused because their event or round is in the exclusion
# registry (db/match_exclusions.py) -- reported by callers, never silently dropped.
LAST_SAVE_SKIPPED: list[dict] = []


_CREATE_SQL = """
    CREATE TABLE IF NOT EXISTS matches (
        id            INTEGER PRIMARY KEY AUTOINCREMENT,
        event_id      TEXT    NOT NULL,
        round         INTEGER,
        player1       TEXT,
        player2       TEXT,
        player1_arch  TEXT    NOT NULL,
        player2_arch  TEXT    NOT NULL,
        winner_arch   TEXT,
        result        TEXT,
        format        TEXT    NOT NULL,
        event_date    TEXT,
        source        TEXT    NOT NULL DEFAULT 'mtgmelee',
        UNIQUE(event_id, round, player1, player2)
    );
    CREATE INDEX IF NOT EXISTS idx_matches_format
        ON matches(format);
    CREATE INDEX IF NOT EXISTS idx_matches_event
        ON matches(event_id);
    CREATE INDEX IF NOT EXISTS idx_matches_archs
        ON matches(player1_arch, player2_arch);
    -- Serves format_clause's `lower(format) = lower(?)` / `IN (...)` + SQL_NORM_DATE window (#68).
    CREATE INDEX IF NOT EXISTS idx_matches_lfmt_normdate
        ON matches(lower(format), """ + SQL_NORM_DATE.format(col="event_date") + """);
"""


def _ensure_table():
    """`matches` plus the exclusion registry / quarantine tables (db/match_exclusions.py), so a
    fresh DB and a pre-2026-10-02 DB both get them on first use. Idempotent (IF NOT EXISTS)."""
    _do_ensure(_CREATE_SQL + EXCLUSIONS_CREATE_SQL)


# ---------------------------------------------------------------------------
# Write
# ---------------------------------------------------------------------------

def save_matches(match_rows: list[dict]) -> int:
    """
    Upsert a list of match dicts.  Each dict must have:
        event_id, round, player1, player2,
        player1_arch, player2_arch, winner_arch,
        result, format, event_date, source
    Returns the number of rows offered for insert (INSERT OR IGNORE).
    Rows of an excluded event or round (db/match_exclusions.py registry) are refused: they are
    counted in LAST_SAVE_SKIPPED and logged as a warning, never written.
    """
    LAST_SAVE_SKIPPED.clear()
    if not match_rows:
        return 0
    _ensure_table()
    with get_connection() as conn:
        registry = load_registry(conn)
    match_rows, skipped = split_rows(match_rows, registry)
    if skipped:
        LAST_SAVE_SKIPPED.extend(skipped)
        events = sorted({(m["event_id"], m.get("round")) for m in skipped}, key=str)
        log.warning("save_matches: refused %d row(s) of excluded events/rounds %s", len(skipped), events)
    if not match_rows:
        return 0
    rows = [
        (
            m["event_id"],
            m.get("round"),
            m.get("player1", ""),
            m.get("player2", ""),
            m["player1_arch"],
            m["player2_arch"],
            m.get("winner_arch"),
            m.get("result"),
            m["format"].lower(),
            m.get("event_date"),
            m.get("source", "mtgmelee"),
        )
        for m in match_rows
    ]
    with get_connection() as conn:
        conn.executemany(
            """
            INSERT OR IGNORE INTO matches
                (event_id, round, player1, player2,
                 player1_arch, player2_arch, winner_arch,
                 result, format, event_date, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
    return len(rows)


# ---------------------------------------------------------------------------
# Read
# ---------------------------------------------------------------------------

def get_matches(format_name: str, since=None, source: str = None) -> list[dict]:
    """Return all stored matches for a format, optionally filtered by date/source."""
    _ensure_table()
    q = "SELECT * FROM matches WHERE lower(format) = lower(?)"
    params = [format_name]
    if since:
        # Normalize the column so a stored dd/mm/yy row can't string-compare as
        # newer than an ISO bound ('21/03/24' >= '2026-06-01' is True) -- #19.
        q += f" AND {SQL_NORM_DATE.format(col='event_date')} >= ?"
        params.append(since.strftime("%Y-%m-%d") if hasattr(since, "strftime") else str(since))
    if source:
        q += " AND source = ?"
        params.append(source)
    q += " ORDER BY event_date DESC, id DESC"
    with get_connection() as conn:
        return [dict(r) for r in conn.execute(q, params).fetchall()]


def get_stored_event_ids(format_name: str, source: str = "mtgmelee") -> set:
    """Return the set of event_ids already stored for a format+source (for dedup)."""
    _ensure_table()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT DISTINCT event_id FROM matches WHERE lower(format)=lower(?) AND source=?",
            (format_name, source),
        ).fetchall()
        whole_events, _ = load_registry(conn)
    # A wholly excluded event counts as handled, so the scraper does not re-fetch it every run
    # (save_matches would refuse its rows anyway).
    return {r["event_id"] for r in rows} | {e for s, e in whole_events if s == source}


def count_event_matches(event_id: str) -> int:
    """Stored match rows of one event (exact insert accounting for backfills)."""
    _ensure_table()
    with get_connection() as conn:
        return conn.execute("SELECT COUNT(*) FROM matches WHERE event_id = ?", (event_id,)).fetchone()[0]


def get_match_counts(format_name: str) -> dict:
    """Return {source: count} for a format."""
    _ensure_table()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT source, COUNT(*) as n FROM matches WHERE lower(format)=lower(?) GROUP BY source",
            (format_name,),
        ).fetchall()
    return {r["source"]: r["n"] for r in rows}
