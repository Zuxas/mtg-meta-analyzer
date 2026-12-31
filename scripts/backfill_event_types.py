"""Give untyped events an event type from their name (one-off, 2026-12-30).

`scrapers/mtgtop8.py` stored every event without a type from early 2026 on. The
scraper now passes one; this script types the rows already stored, with the same
`scrapers.challenges.classify_event_type`.

    python -m scripts.backfill_event_types            # dry run
    python -m scripts.backfill_event_types --commit   # backs the database up, then writes

Touches only `events.event_type` where it is NULL or empty. Typed rows are never changed.
"""
import argparse
import sqlite3
import time
from collections import Counter
from pathlib import Path

from scrapers.challenges import classify_event_type

UNTYPED = "event_type IS NULL OR event_type = ''"


def plan(con):
    """[(id, name, new type)] for every untyped event."""
    return [(i, n, classify_event_type(n or "", source=s))
            for i, n, s in con.execute(f"SELECT id, name, source FROM events WHERE {UNTYPED}")]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--db", default=None)
    a = ap.parse_args(argv)
    if a.db is None:
        from db.database import DB_PATH
        a.db = DB_PATH
    con = sqlite3.connect(a.db) if a.commit else sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    rows = plan(con)
    by = Counter(t for _i, _n, t in rows)
    for t, n in by.most_common():
        names = Counter(nm for _i, nm, tt in rows if tt == t).most_common(6)
        shown = ", ".join(f"{nm} x{k}" for nm, k in names).encode("ascii", "replace").decode()
        print(f"  {n:5d}  {t:18s} e.g. {shown}")
    print(f"{len(rows)} untyped events" + ("" if a.commit else " would be typed"))
    if not a.commit or not rows:
        return 0
    dst = Path(a.db).with_name(f"{Path(a.db).stem}.pre_event_types_{time.strftime('%Y%m%d_%H%M%S')}.db")
    bak = sqlite3.connect(dst)
    con.backup(bak)
    bak.close()
    print(f"backup: {dst.name}")
    with con:
        con.executemany(f"UPDATE events SET event_type=? WHERE id=? AND ({UNTYPED})", [(t, i) for i, _n, t in rows])
    print(f"done: {len(rows)} events typed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
