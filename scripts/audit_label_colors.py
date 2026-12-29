"""Count stored archetype labels that name a color the deck does not play.

A deck labeled "Gruul Aggro" with no green card in the mainboard is mislabeled
whatever the source said. This needs no network and no source label, so it is
the quick health check for label quality:

    python -m scripts.audit_label_colors [--events-out suspects.json]

First run, 2026-12-29: Standard/MTGTop8 16.6% of color-named labels failed
(5,273 of 31,762); Pauper/MTGTop8 10.6%; Pioneer/mtgdecks 11.7%.

ponytail: "plays a color" = 2+ non-land mainboard cards of it. Artifact decks
with a color name (Izzet Affinity) can fail honestly; read the per-label list
before treating a row as wrong.
"""
import argparse
import json
from collections import Counter, defaultdict

from db.database import get_connection

_GUILDS = {
    "azorius": "WU", "dimir": "UB", "rakdos": "BR", "gruul": "RG", "selesnya": "GW",
    "orzhov": "WB", "izzet": "UR", "golgari": "BG", "boros": "RW", "simic": "GU",
    "esper": "WUB", "grixis": "UBR", "jund": "BRG", "naya": "RGW", "bant": "GWU",
    "abzan": "WBG", "jeskai": "URW", "sultai": "BGU", "mardu": "RWB", "temur": "GUR",
    "mono white": "W", "mono blue": "U", "mono black": "B", "mono red": "R", "mono green": "G",
}


def label_colors(label):
    low = (label or "").lower().replace("-", " ")
    return next((v for k, v in _GUILDS.items() if low.startswith(k)), None)


def plays(counter, label):
    """True/False: the deck plays every color the label names. None: label names none."""
    need = label_colors(label)
    return None if not need else all(counter[ch] >= 2 for ch in need)


def suspects():
    """([(deck_id, event_id, format, source, label)], checked, played) for labels
    naming an unplayed color. ``played`` maps deck_id -> Counter of color -> cards."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT d.id, d.archetype, lower(e.format) AS fmt, e.source, e.id AS eid,
                   dc.quantity AS q, COALESCE(cd.colors, '') AS colors,
                   COALESCE(cd.type_line, '') AS tl
            FROM decks d JOIN events e ON e.id = d.event_id
            JOIN deck_cards dc ON dc.deck_id = d.id AND dc.is_sideboard = 0
            JOIN cards c ON c.id = dc.card_id
            LEFT JOIN card_data cd ON cd.name = c.name
            WHERE d.archetype != ''
            """
        ).fetchall()
    played = defaultdict(Counter)
    meta = {}
    for r in rows:
        meta[r["id"]] = (r["eid"], r["fmt"], r["source"], r["archetype"])
        if "Land" not in r["tl"]:
            for ch in r["colors"]:
                if ch in "WUBRG":
                    played[r["id"]][ch] += r["q"]
    out, checked = [], Counter()
    for deck_id, (eid, fmt, source, label) in meta.items():
        need = label_colors(label)
        if not need or deck_id not in played:
            continue
        checked[(fmt, source)] += 1
        if any(played[deck_id][ch] < 2 for ch in need):
            out.append((deck_id, eid, fmt, source, label))
    return out, checked, played


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--events-out", help="write the event ids holding a suspect deck (JSON)")
    a = ap.parse_args()
    bad, checked, _ = suspects()
    by = Counter((f, s) for _, _, f, s, _ in bad)
    for k in sorted(checked):
        print(f"{k[0]:9s} {k[1]:9s} {by[k]:6d} / {checked[k]:6d}  ({100 * by[k] / checked[k]:.1f}%)")
    for (f, lab), n in Counter((f, lab) for _, _, f, _, lab in bad).most_common(25):
        print(f"{n:6d}  {f:9s} {lab}")
    if a.events_out:
        json.dump(sorted({e for _, e, *_ in bad}), open(a.events_out, "w"))
