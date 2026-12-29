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
# (field shares from `decks`, results from `matches`). Until 2026-12-29 stored
# labels were never rewritten; since then `decks.archetype` holds the crosswalk
# name too (written by upsert_deck, and once for history by
# `scripts/repair_labels.py --crosswalk`), so every surface shows one name per
# deck. `matches` rows are still renamed only at read time. Per-format on purpose: "Instant Reanimator" is another deck in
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
        # 2026-12-29, by measurement (docs/reports/2026-12-29-crosswalk-by-card-similarity.md):
        # cosine >= 0.96 between the two names' mean mainboard vectors over decks whose
        # label fits their colors; never across two different color names. Target = the
        # name the match data uses. Three pairs sit below 0.96 against the merged
        # target but score higher against its largest member and are listed there.
        # Bare one-word names that mean different decks elsewhere (Zoo, Tron, Prowess)
        # are left out even though they cleared the bar.
        "Boros Aggro": "Boros Energy",
        "Boros": "Boros Energy",
        "Boros Ocelot": "Boros Energy",
        "Mardu Aggro": "Mardu Energy",
        "4/5C Aggro": "Domain Zoo",
        "Domain Aggro": "Domain Zoo",
        "5C Domain Zoo": "Domain Zoo",
        "5C Zoo": "Domain Zoo",
        "Breach": "Grinding Breach",
        "Cascade Crash": "Temur Rhinos",
        "Nadu": "Bant Nadu",
        "Nadu Toolbox": "Bant Nadu",
        "Orzhov Phelia": "Orzhov Blink",
        "Allosaurus Combo": "Simic Neoform",
        "Neobrand": "Simic Neoform",
        "Izzet Aggro": "Izzet Prowess",
        "Rakdos Aggro": "Rakdos Scam",
        "Teg": "Ruby Storm",
        "The Epic Storm": "Ruby Storm",
        "Jeskai Ephemerate": "Jeskai Blink",
        "Jeskai Midrange": "Jeskai Blink",
        "Jeskai Phelia": "Jeskai Blink",
        "Blink": "Jeskai Blink",
        "Esper & Taxes": "Esper Blink",
        "Esper Reanimator": "Goryo's Vengeance",
        "Goryos": "Goryo's Vengeance",
        "Dimir Oculus Frog": "Dimir Oculus",
        "Simic Ritual": "Simic Birthing Ritual",
        "Mono B Necro": "Mono Black Necro",
        "Necrodominance - Ring Control": "Mono Black Necro",
        "Temur Aggro": "Temur Prowess",
        "Blue & Taxes": "Azorius Blink",
        "The One Ring Control": "The One Azorius",
        "The One Ring Azorius": "The One Azorius",
        "Blue Belcher": "Mono Blue Belcher",
        "Belcher": "Mono Blue Belcher",
        "Dimir Frogtide": "Dimir Frog",
        "Mono Black Aggro Necrodominance": "Mono Black Necrodominance",
        "Amulet": "Amulet Titan",
        "Gruul Eldrazi": "Eldrazi Ramp",
        "Coffers": "Mono Black Coffers",
        "Mono B Coffers": "Mono Black Coffers",
        "Jund Saga": "Jund",
        "Mill": "Dimir Mill",
        "Sam Combo": "Samwise Combo",
        "Golgari Necrodominance Control": "Golgari Necro",
        "4C Elementals": "Elementals",
        "Oswald Cam": "Oswald Grinding Cam",
        "Orzhov Necrodominance": "Orzhov Necrodominance Midrange",
        "Izzet Cori": "Izzet Metalcraft",
        "Grixis Reanimate": "Grixis Reanimator",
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
        # 2026-12-29, cosine >= 0.975 (same method as the Modern block above).
        # Left out below that line: Simic Rhythm / Simic Ouroboroid (0.964, both
        # names carry thousands of match seats), Boros Tremors, Roaming Elementals.
        "Mardu Aggro": "Mardu Discard",
        "Grixis Discard": "Grixis Monument",
        "Temur Full Bore Harmonizer": "Temur Harmonizer",
        "Mono White Shepherd": "Momo-White",
        "Rakdos Demons": "Rakdos Discard",
        "Mono Green": "Mono Green Landfall",
        "Izzet Monument": "Izzet Lessons",
        "Doomsday": "Dimir Excruciator",
        "Bant Combo": "Bant Airbending",
        "Simic Cub": "Simic Ouroboroid",
        "Elementals": "4C Elementals",
    },
    # 2026-12-29, cosine >= 0.98. Niv / Quintorius / Waste Not were the audits the
    # 12/28 Pioneer review asked for before merging; the cosine is that audit.
    "pioneer": {
        "Niv-Mizzet Reborn": "Niv To Light",
        "Quintorius": "Quintorius Combo",
        "White Weenie": "Mono White Humans",
        "Waste Not": "Mono Black Waste Not",
        "Abzan Amalia Combo": "Amalia Life",
        "Abzan Amalia": "Amalia Life",
    },
    # 2026-12-29, cosine >= 0.975 between the names' mean mainboard vectors (same method
    # as Modern). Bare names (Elves, Lands) are MTGTop8's own labels in this format.
    "legacy": {
        "Aluren And Tell": "Aluren",
        "Aluren Tell": "Aluren",
        "Alurenshow": "Aluren",
        "Uwx Control": "Azorius Control",
        "Bant Beans": "Bant Beanstalk",
        "Bant Control": "Bant Beanstalk",
        "Nadu Midrange": "Bant Nadu",
        "Saga Storm": "Black Saga Storm",
        "Boros Aggro": "Boros Energy",
        "Boros Cats": "Boros Energy",
        "Boros Ocelot": "Boros Energy",
        "D&T": "Death And Taxes",
        "Dimir": "Dimir Tempo",
        "Led Dredge": "Dredge",
        "Eldrazi": "Eldrazi Stompy",
        "Eldrazi Aggro": "Eldrazi Stompy",
        "Mono Red Eldrazi": "Eldrazi Stompy",
        "Welder Cam": "Engineer Welder Cam",
        "Loam Pox": "Golgari Pox",
        "Post": "Green Post",
        "Affinity Stompy": "Izzet Affinity",
        "Artifacts Blue": "Izzet Affinity",
        "Izzet Cori": "Izzet Aggro",
        "Izzet Cori-Steel": "Izzet Aggro",
        "Izzet Cutter": "Izzet Aggro",
        "Jeskai Wizards": "Jeskai Control",
        "4 Color Cascade": "Living End",
        "Mardu": "Mardu Energy",
        "Mardu Aggro": "Mardu Energy",
        "Mardu Cats": "Mardu Energy",
        "Mardu Ocelot": "Mardu Energy",
        "Mardu Tokens": "Mardu Energy",
        "Coveted Jewel": "Mono Blue Jewel",
        "Lands": "Mono Green Lands",
        "Lands.Dec": "Mono Green Lands",
        "Mono Red Stompy": "Mono Red Prison",
        "Forge": "Mystic Forge Combo",
        "Forge Combo": "Mystic Forge Combo",
        "Karn Forge": "Mystic Forge Combo",
        "Mystic Forge": "Mystic Forge Combo",
        "Cradle Nadu": "Nadu Elves",
        "Nadu Cradle": "Nadu Elves",
        "Omni - Show": "Omni-Tell",
        "All Spells": "Oops! All Spells",
        "Ooops": "Oops! All Spells",
        "Dark Depths": "Selesnya Depths",
        "Goblin Welder": "Sewer-Veillance Cam",
        "Izzet Sneak And Show": "Sneak And Show",
        "Show And Tell": "Sneak And Show",
        "Sneak Show": "Sneak And Show",
        "Canadian Druid": "Temur Delver",
        "Temur Tempo": "Temur Delver",
        "Cascade Crash": "Temur Rhinos",
        "Trini Tron Karn": "Tron",
        "Urzatron": "Tron",
        "Blue Tron": "Ux Tron",
    },
    # 2026-12-29, cosine >= 0.975 between the names' mean mainboard vectors (same method
    # as Modern). Bare names (Elves, Lands) are MTGTop8's own labels in this format.
    "pauper": {
        "Caw Gates": "Azorius Cawgate",
        "Ephemerate": "Azorius Familiars",
        "Familiars": "Azorius Familiars",
        "Tireless Tribe": "Boros Tribe",
        "Cycling Storm": "Cycle Storm",
        "Reaping The Song": "Cycle Storm",
        "Altar Tron": "Golgari Altar Tron",
        "Golgari Fog": "Golgari Fog Gates",
        "Golgari / Jund Garden": "Golgari Gardens",
        "Food Pestilence": "Golgari Pestilence",
        "Balustrade Spy": "Golgari Spy Combo",
        "Spy": "Golgari Spy Combo",
        "Spy Combo": "Golgari Spy Combo",
        "Grixis Affy": "Grixis Affinity",
        "Grull Ramp": "Gruul Ramp",
        "Gruul": "Gruul Ramp",
        "Gruul Monster": "Gruul Ramp",
        "Gruul Storm": "Gruul Ruby Storm",
        "Ruby Storm": "Gruul Ruby Storm",
        "Dredge": "Jund Dredge",
        "Jund Snow": "Jund Gardens",
        "Jund": "Jund Wildfire",
        "Mardu Aggro": "Mardu Synthesizer",
        "Mardu Synth": "Mardu Synthesizer",
        "Black Sac": "Mono Black Aggro",
        "Mono B Sacrifice": "Mono Black Aggro",
        "Mono Black Sacrifice": "Mono Black Aggro",
        "Faeries": "Mono Blue Faeries",
        "Mono Blue Aggro": "Mono Blue Faeries",
        "Blue Terror": "Mono Blue Terror",
        "Elfos": "Mono Green Elves",
        "Elves": "Mono Green Elves",
        "Infect": "Mono Green Infect",
        "Infect Green": "Mono Green Infect",
        "Mono Red Rally": "Mono Red Aggro",
        "Red Rally": "Mono Red Aggro",
        "Madness Burn": "Mono Red Madness Burn",
        "Mono Red Madness": "Mono Red Madness Burn",
        "Red Madness": "Mono Red Madness Burn",
        "Redness": "Mono Red Madness Burn",
        "Mono Red Pingers": "Mono Red Synthesizer",
        "White Weenie": "Mono White Aggro",
        "Orzhov Blade": "Orzhov Glintblade",
        "Pizza": "Pizza Combo",
        "Rakdos Burn": "Rakdos Madness Burn",
        "Rakdos Madness": "Rakdos Madness Burn",
        "Aura Hexproof": "Selesnya Bogles",
        "Bogles": "Selesnya Bogles",
        "Walls Combo": "Wall Combo",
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
