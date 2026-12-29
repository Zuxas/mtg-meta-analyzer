"""Count stored archetype labels whose colors do not fit the deck.

A deck labeled "Gruul Aggro" with no green card in the mainboard is mislabeled
whatever the source said; so is "Mono White Aggro" on a red-white deck. This needs no network and no source label, so it is
the quick health check for label quality:

    python -m scripts.audit_label_colors [--events-out suspects.json]

First run, 2026-12-29: Standard/MTGTop8 16.6% of color-named labels failed
(5,273 of 31,762); Pauper/MTGTop8 10.6%; Pioneer/mtgdecks 11.7%.

The rule lives in `analysis.card_knn.plays`: 2+ non-land mainboard cards of each
named color (by color identity, so devoid cards count), and for a "Mono X" label
fewer than 8 cards of other colors. Artifact decks named for two colors (Izzet Affinity) can fail
honestly; read the per-label list before treating a row as wrong. The
percentages above predate the identity/off-color changes.
"""
import argparse
import json
from collections import Counter, defaultdict

from db.database import get_connection

from analysis.card_knn import label_colors, plays  # noqa: F401  (one definition of "fits")


def suspects():
    """([(deck_id, event_id, format, source, label)], checked, played) for labels
    naming an unplayed color. ``played`` maps deck_id -> Counter of color identity -> copies."""
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT d.id, d.archetype, lower(e.format) AS fmt, e.source, e.id AS eid,
                   dc.quantity AS q, COALESCE(cd.color_identity, '') AS colors,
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
        ident = "".join(ch for ch in r["colors"] if ch in "WUBRG")
        if ident and "Land" not in r["tl"]:
            played[r["id"]][ident] += r["q"]
    out, checked = [], Counter()
    for deck_id, (eid, fmt, source, label) in meta.items():
        fits = plays(played[deck_id], label) if deck_id in played else None
        if fits is None:
            continue
        checked[(fmt, source)] += 1
        if not fits:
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
