"""How old the inputs are that only update when someone runs them (#69).

Tournament scrapes have their own freshness (analysis.data_health,
analysis.source_recency). These inputs do not come with the daily tournament scrape:
sideboard guides (Skill Issue Magic sync), the scraped matchup matrix
(MTGDecks, auto-pull off since June), predictions (validated daily,
generated Mondays by scripts/run_fill_from_prefs.py; guides sync weekly
there too) and Untapped premium. The Untapped row is the newest snapshot
across all Untapped events -- a source-wide health signal: stale means the
scrape has produced nothing recent (an expired cookie is one cause), not
that the event shown in Ladder is fresh. Read-only.
"""
from __future__ import annotations

import sqlite3
from datetime import date, datetime

from db.helpers import SQL_NORM_DATE

STALE_AFTER_DAYS = 30

# (label, table, date column, extra WHERE, what uses it, has a format column)
_INPUTS = (
    ("Sideboard guides", "guides", "date", "",
     "post-board win rates and flip detection", True),
    ("Scraped matchup matrix", "matchup_matrix", "fetched_at", "",
     "Matchup Data, where real match data is missing", True),
    ("Predictions (newest made)", "predictions", "created_at", "",
     "Predictions and Calibration tabs", True),
    ("Predictions (last scored)", "predictions", "validated_at",
     "AND validated_at IS NOT NULL", "Calibration accuracy", True),
    # MTGA ladder data, keyed by Untapped event name, not by our format.
    ("Untapped premium (newest across formats)", "untapped_premium_matchup_snapshots", "captured_at_utc", "",
     "Ladder and Matchup Data Bo3 gap-fill (all formats)", False),
)


def input_freshness(fmt: str | None = None, *, con=None, today: date | None = None) -> list[dict]:
    """One row per input: {name, last (ISO date or None), days, rows, stale, used_by}.

    `fmt` narrows to one format; None or 'all' means every format. A table
    that does not exist yet reads as never run (last=None)."""
    own = con is None
    if own:
        from db.database import get_connection
        con = get_connection()
    today = today or date.today()
    one_format = bool(fmt) and fmt.lower() != "all"
    out = []
    try:
        for name, table, col, extra, used_by, per_format in _INPUTS:
            norm = SQL_NORM_DATE.format(col=col)
            sql = f"SELECT MAX({norm}), COUNT(*) FROM {table} WHERE 1=1 {extra}"
            params: tuple = ()
            if one_format and per_format:
                sql += " AND lower(format) = ?"
                params = (fmt.lower(),)
            try:
                last, rows = con.execute(sql, params).fetchone()
            except sqlite3.OperationalError:
                last, rows = None, 0
            days = None
            if last:
                try:
                    days = (today - datetime.strptime(last[:10], "%Y-%m-%d").date()).days
                except ValueError:
                    last = None
            out.append({"name": name, "last": last, "days": days, "rows": rows or 0,
                        "stale": days is None or days > STALE_AFTER_DAYS, "used_by": used_by})
    finally:
        if own:
            con.close()
    return out


def describe_inputs(rows: list[dict]) -> list[str]:
    """Tooltip lines, stale inputs marked."""
    lines = []
    for r in rows:
        if r["last"] is None:
            lines.append(f"! {r['name']}: never run ({r['used_by']})")
        else:
            mark = "! " if r["stale"] else "  "
            lines.append(f"{mark}{r['name']}: {r['last']} ({r['days']}d ago, {r['rows']} rows)")
    return lines
