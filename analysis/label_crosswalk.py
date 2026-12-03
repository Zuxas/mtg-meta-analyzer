"""How far apart the two archetype vocabularies are (#70 part 2).

`decks` carries mtgtop8 / mtgdecks names; `matches` carries melee names. They
are joined by exact label, so a deck called "Boros Ponza" in one and "Boros
Land Destruction" in the other never meets itself: field shares come from one
table and win rates from the other, and the gap is filled with estimates.

CROSSWALK is the per-format map of owner-approved pairs and field_label()
applies it; the rest of the module only MEASURES (read-only).

    python -m analysis.label_crosswalk --format modern --since 2026-06-01
"""
from __future__ import annotations

import argparse
import collections
import sqlite3

from analysis.archetypes import canonical_label
from db.helpers import SQL_NORM_DATE


# Per-format: the same deck under the name each source gives it. Keys are
# labels AFTER canonical_label(). Applied only where the two vocabularies meet
# (field shares from `decks`, results from `matches`); stored labels are never
# rewritten. Per-format on purpose: "Instant Reanimator" is another deck in
# Legacy and "Urzatron" another in Pauper. Owner-approved 2026-11-30, all rows
# of docs/reports/2026-11-30-label-crosswalk.md.
CROSSWALK = {
    "modern": {
        "Instant Reanimator": "Goryo's Vengeance",
        "Esper Goryo": "Goryo's Vengeance",
        "W-U-B-G Goryo's": "Goryo's Vengeance",
        "4 Color Goryo's": "Goryo's Vengeance",
        "4 Colour Goryo's": "Goryo's Vengeance",
        "Broodscale Bloodchief": "Broodscale Combo",
        "Broodscale": "Broodscale Combo",
        "Mono Green Broodscale": "Broodscale Combo",
        "Mono Green Eldrazi Broodscale": "Broodscale Combo",
        "Gruul Broodscale": "Broodscale Combo",
        "Izzet Cutter Prowess": "Izzet Prowess",
        "Devoted Combo": "Devoted Druid Combo",
        "Abzan Devoted Druid Combo": "Devoted Druid Combo",
        "Boros Ponza": "Boros Land Destruction",
        "Boros Land Destruction (Kaheera)": "Boros Land Destruction",
        "Mono Red Ruby Storm": "Ruby Storm",
        "Mono Red Storm": "Ruby Storm",
        "Mono Green Eldrazi Tron": "Eldrazi Tron",
        "Urzatron": "Eldrazi Tron",
        "Pinnacle Affinity": "Izzet Affinity",
        "Cutter Affinity": "Izzet Affinity",
        "Landless Belcher": "Mono Blue Belcher",
        "Tameshi Belcher": "Mono Blue Belcher",
        "Mono Blue Tameshi Belcher": "Mono Blue Belcher",
        "Yawgmoth": "Golgari Yawgmoth",
        "5C Domain Aggro": "Domain Zoo",
        "5 Color Domain Zoo": "Domain Zoo",
        "5 Colour Domain Zoo": "Domain Zoo",
        "Golgari Necrodominance": "Golgari Necro",
        "Scepter Chant": "Azorius Chant",
    },
    # Owner-approved 2026-12-03: the four one-to-one pairs of
    # docs/reports/2026-11-30-standard-crosswalk-candidates.md. NOT mapped,
    # because the two sources use the names for different decks: Dimir Aggro /
    # Dimir Midrange / Dimir Deceit, and Mono Green Aggro vs Landfall.
    "standard": {
        "Superior Doomsday": "Dimir Excruciator",
        "Orzhov Amalia": "Orzhov Life Gain",
        "Izzet Elementals": "Izzet Spellementals",
        "5C Landfall": "Mono Green Landfall",
    },
}


def field_label(label, fmt) -> str:
    """The one name a deck goes by where `decks` and `matches` are joined."""
    label = canonical_label(label or "")
    return CROSSWALK.get((fmt or "").lower(), {}).get(label, label)


def apply_crosswalk(label, fmt) -> str:
    """The stored label, renamed only if the format's map has it. Unlike
    field_label() a label the map does not know comes back exactly as stored,
    so callers that track raw names (the gauntlet's alias list) still see them."""
    table = CROSSWALK.get((fmt or "").lower())
    if not table or not label:
        return label
    return table.get(label) or table.get(canonical_label(label)) or label


def siblings(label, fmt) -> list:
    """Every stored name for the deck `label` names in this format, itself
    first: what a lookup BY name has to match so it finds the rows that
    apply_crosswalk() groups under one name."""
    table = CROSSWALK.get((fmt or "").lower()) or {}
    if not label:
        return [label]
    target = apply_crosswalk(label, fmt)
    names = [label] + [target] + sorted(k for k, v in table.items() if v == target)
    seen, out = set(), []
    for n in names:
        if n.lower() not in seen:
            seen.add(n.lower())
            out.append(n)
    return out


def vocabularies(con, fmt: str, since: str, crosswalk: bool = False):
    """(decks Counter, matches Counter) of canonical label -> appearances.
    crosswalk=True measures what the join sees after field_label()."""
    name = (lambda l: field_label(l, fmt)) if crosswalk else (lambda l: canonical_label(l or ""))
    d, m = collections.Counter(), collections.Counter()
    for label, n in con.execute(
            "SELECT d.archetype, COUNT(*) FROM decks d JOIN events e ON e.id = d.event_id "
            "WHERE lower(e.format) = ? AND " + SQL_NORM_DATE.format(col="e.date") + " >= ? "
            "GROUP BY 1", (fmt, since)):
        d[name(label)] += n
    for col in ("player1_arch", "player2_arch"):
        for label, n in con.execute(
                f"SELECT {col}, COUNT(*) FROM matches WHERE lower(format) = ? AND "
                + SQL_NORM_DATE.format(col="event_date") + " >= ? GROUP BY 1", (fmt, since)):
            m[name(label)] += n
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
    ap.add_argument("--crosswalk", action="store_true", help="measure after the crosswalk is applied")
    args = ap.parse_args(argv)
    con = sqlite3.connect(f"file:{database.DB_PATH}?mode=ro", uri=True)
    try:
        c = coverage(*vocabularies(con, args.format.lower(), args.since, args.crosswalk), top=args.top)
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
