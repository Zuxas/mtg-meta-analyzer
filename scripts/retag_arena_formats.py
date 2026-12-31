"""Re-tag stored Arena matches with the format of their event (one-off, 2026-12-30).

The Arena import used to file every match under the format of whichever screen
started the sync. `scrapers.mtga_log_parser.arena_format` now reads the event name;
this script applies the same rule to rows already stored.

    python -m scripts.retag_arena_formats            # dry run: prints what would change
    python -m scripts.retag_arena_formats --commit   # backs the database up, then writes

Touches only `match_log.format` on rows with source='mtga_log', and the format of an
auto-imported saved deck tagged with a format Arena does not have, when every Arena
match linked to it agrees on one format. Nothing is deleted.
"""
import argparse
import sqlite3
import time
from collections import Counter
from pathlib import Path

from scrapers.mtga_log_parser import arena_format

NOT_ON_ARENA = ("modern", "legacy", "pauper")


def plan(con):
    """(match changes, deck changes): [(id, event, old, new)], [(id, name, old, new)]."""
    rows = con.execute("SELECT id, event_name, format, my_deck_id FROM match_log WHERE source='mtga_log'").fetchall()
    new = {r[0]: arena_format(r[1], r[2]) for r in rows}
    matches = [(r[0], r[1], r[2], new[r[0]]) for r in rows if new[r[0]] != r[2]]
    decks = []
    for did, name, fmt in con.execute(
            "SELECT id, name, format FROM saved_decks WHERE name LIKE '%(auto-imported %' AND format IN (?,?,?)",
            NOT_ON_ARENA):
        seen = {new[r[0]] for r in rows if r[3] == did}
        if len(seen) == 1 and fmt not in seen:
            decks.append((did, name, fmt, seen.pop()))
    return matches, decks


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--db", default=None)
    a = ap.parse_args(argv)
    if a.db is None:
        from db.database import DB_PATH
        a.db = DB_PATH
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True) if not a.commit else sqlite3.connect(a.db)
    matches, decks = plan(con)
    for (ev, old, new), n in sorted(Counter((m[1], m[2], m[3]) for m in matches).items()):
        print(f"  {n:3d} matches  {ev}: {old} -> {new}")
    for did, name, old, new in decks:
        print(f"  deck {did}  {name}: {old} -> {new}")
    print(f"{len(matches)} matches and {len(decks)} decks would change" if not a.commit else "writing...")
    if not a.commit or not (matches or decks):
        return 0
    dst = Path(a.db).with_name(f"{Path(a.db).stem}.pre_arena_retag_{time.strftime('%Y%m%d_%H%M%S')}.db")
    bak = sqlite3.connect(dst)
    con.backup(bak)
    bak.close()
    print(f"backup: {dst.name}")
    with con:
        con.executemany("UPDATE match_log SET format=? WHERE id=? AND source='mtga_log'",
                        [(m[3], m[0]) for m in matches])
        con.executemany("UPDATE saved_decks SET format=? WHERE id=?", [(d[3], d[0]) for d in decks])
    print(f"done: {len(matches)} matches, {len(decks)} decks")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
