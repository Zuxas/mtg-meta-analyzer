"""How far apart the two archetype vocabularies are (#70 part 2).

`decks` carries mtgtop8 / mtgdecks names; `matches` carries melee names. They
are joined by exact label, so a deck called "Boros Ponza" in one and "Boros
Land Destruction" in the other never meets itself: field shares come from one
table and win rates from the other, and the gap is filled with estimates.

This module only MEASURES (read-only). It proposes nothing on its own; pairs
are decided by a person and then go into analysis.archetypes.ALIASES.

    python -m analysis.label_crosswalk --format modern --since 2026-06-01
"""
from __future__ import annotations

import argparse
import collections
import sqlite3

from analysis.archetypes import canonical_label
from db.helpers import SQL_NORM_DATE


def vocabularies(con, fmt: str, since: str):
    """(decks Counter, matches Counter) of canonical label -> appearances."""
    d, m = collections.Counter(), collections.Counter()
    for label, n in con.execute(
            "SELECT d.archetype, COUNT(*) FROM decks d JOIN events e ON e.id = d.event_id "
            "WHERE lower(e.format) = ? AND " + SQL_NORM_DATE.format(col="e.date") + " >= ? "
            "GROUP BY 1", (fmt, since)):
        d[canonical_label(label or "")] += n
    for col in ("player1_arch", "player2_arch"):
        for label, n in con.execute(
                f"SELECT {col}, COUNT(*) FROM matches WHERE lower(format) = ? AND "
                + SQL_NORM_DATE.format(col="event_date") + " >= ? GROUP BY 1", (fmt, since)):
            m[canonical_label(label or "")] += n
    return d, m


def coverage(d, m, top: int = 25) -> dict:
    """Share of each table whose label also exists in the other, and the
    biggest labels that exist on one side only."""
    shared = set(d) & set(m)

    def share(c):
        return round(sum(n for k, n in c.items() if k in shared) / max(1, sum(c.values())), 3)

    return {
        "decks_labels": len(d), "match_labels": len(m), "shared_labels": len(shared),
        "decks_covered": share(d), "matches_covered": share(m),
        "decks_only": [(k, n) for k, n in d.most_common() if k not in shared][:top],
        "matches_only": [(k, n) for k, n in m.most_common() if k not in shared][:top],
    }


def main(argv=None) -> int:
    from db import database
    ap = argparse.ArgumentParser(description="Measure the decks/matches label gap (read-only).")
    ap.add_argument("--format", default="modern")
    ap.add_argument("--since", default="2026-01-01")
    ap.add_argument("--top", type=int, default=25)
    args = ap.parse_args(argv)
    con = sqlite3.connect(f"file:{database.DB_PATH}?mode=ro", uri=True)
    try:
        c = coverage(*vocabularies(con, args.format.lower(), args.since), top=args.top)
    finally:
        con.close()
    print(f"{args.format} since {args.since}: {c['shared_labels']} shared labels "
          f"({c['decks_labels']} in decks, {c['match_labels']} in matches)")
    print(f"  deck appearances whose label also exists in matches: {c['decks_covered']:.1%}")
    print(f"  match seats whose label also exists in decks:        {c['matches_covered']:.1%}")
    for title, rows in (("decks only", c["decks_only"]), ("matches only", c["matches_only"])):
        print(f"  -- {title}")
        for label, n in rows:
            print(f"     {n:6d}  {label.encode('ascii', 'replace').decode()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
