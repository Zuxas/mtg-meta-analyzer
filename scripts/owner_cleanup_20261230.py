"""One-off data cleanup the owner approved on 2026-12-30.

1. Events typed before 2026 get the type today's classifier gives them (mtgtop8 and
   mtgdecks only; spicerack has its own types).
2. '4-Color Control' becomes 'Four-Color Control' in decks and matches.
3. Scored predictions for weeks before 2026-12-01 are deleted (made and scored while
   deck names were unreliable).

    python -m scripts.owner_cleanup_20261230            # dry run
    python -m scripts.owner_cleanup_20261230 --commit   # backs the database up, then writes
"""
import argparse
import sqlite3
import time
from collections import Counter
from pathlib import Path

from scrapers.challenges import classify_event_type

OLD, NEW = "4-Color Control", "Four-Color Control"
PRED = "target_week < '2026-12-01' AND correct IS NOT NULL"


def retype_plan(con):
    """[(id, old type, new type)]"""
    rows = con.execute("SELECT id, name, source, event_type FROM events WHERE source IN ('mtgtop8', 'mtgdecks') "
                       "AND event_type IS NOT NULL AND event_type <> ''").fetchall()
    out = [(i, t, classify_event_type(n or "", source=s)) for i, n, s, t in rows]
    return [r for r in out if r[1] != r[2]]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--db", default=None)
    a = ap.parse_args(argv)
    if a.db is None:
        from db.database import DB_PATH
        a.db = DB_PATH
    con = sqlite3.connect(a.db) if a.commit else sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    types = retype_plan(con)
    for (o, n), k in Counter((o, n) for _i, o, n in types).most_common():
        print(f"  {k:5d} events  {o} -> {n}")
    decks = con.execute("SELECT COUNT(*) FROM decks WHERE archetype = ?", (OLD,)).fetchone()[0]
    matches = con.execute("SELECT COUNT(*) FROM matches WHERE ? IN (player1_arch, player2_arch)", (OLD,)).fetchone()[0]
    preds = con.execute(f"SELECT COUNT(*) FROM predictions WHERE {PRED}").fetchone()[0]
    print(f"  {decks} decks and {matches} matches  {OLD} -> {NEW}\n  {preds} old predictions deleted")
    if not a.commit:
        print("dry run: nothing written")
        return 0
    dst = Path(a.db).with_name(f"{Path(a.db).stem}.pre_cleanup_{time.strftime('%Y%m%d_%H%M%S')}.db")
    bak = sqlite3.connect(dst)
    con.backup(bak)
    bak.close()
    print(f"backup: {dst.name}")
    with con:
        con.executemany("UPDATE events SET event_type = ? WHERE id = ?", [(n, i) for i, _o, n in types])
        con.execute("UPDATE decks SET archetype = ? WHERE archetype = ?", (NEW, OLD))
        for col in ("player1_arch", "player2_arch", "winner_arch"):
            con.execute(f"UPDATE matches SET {col} = ? WHERE {col} = ?", (NEW, OLD))
        con.execute(f"DELETE FROM predictions WHERE {PRED}")
    print("done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
