"""Relabel decks whose archetype is empty or does not fit their colors.

For each such deck, in order:
  0. rules  -- a signature-card rule in config/archetypes/<format>.txt matches and fits
               (Standard only, see RULE_FORMATS);
  1. cards  -- `analysis.card_knn`: the 5 nearest clean decks by card overlap all
               carry one label, mean similarity >= 0.8, and it fits the deck's colors;
  2. source -- the recorded source label (`decks.source_archetype`), if it fits;
  3. recolor -- keep the name, swap the color word for the colors played
               ("Dimir Murktide" -> "Izzet Murktide"), when 20+ decks make the same move;
  4. leave it.
A deck whose label already fits is never touched.

    python -m scripts.repair_labels --format standard            # dry run
    python -m scripts.repair_labels --format standard --commit   # back up the DB first
    python -m scripts.repair_labels --format modern --crosswalk  # store crosswalk names (dry run)

Every change is written to data/label_repairs/<format>-<timestamp>.csv
(deck_id, old, new, rule, similarity) so a run can be reviewed or undone.
"""
import argparse
import csv
from collections import Counter
from datetime import datetime
from pathlib import Path

from analysis.archetype_classifier import classify_by_cards
from analysis.archetypes import canonical_label, is_junk
from analysis.card_knn import Index, plays, recolored
from db.database import get_connection

_OUT = Path(__file__).parent.parent / "data" / "label_repairs"

# Formats whose config/archetypes rules were reviewed against a dry run. The
# legacy/modern/pauper rule files matched loosely on 2026-12-29 (Modern U/R
# Murktide lists -> "Izzet Prowess", Pauper "Selesnya Company" -> "Gruul Aggro"),
# so those 390 rule-made changes were reverted and the step is off there until
# the rule files are tightened.
RULE_FORMATS = {"standard"}
RECOLOR_MIN = 20
# Recoloring keeps the noun, so the noun has to be trustworthy: a generic role, or a
# family whose color variants an alias used to fold together. "Esper Raffine" on a
# blue-black deck is a wrong guess altogether; "Dimir Raffine" would be a made-up deck.
RECOLOR_NOUNS = {"Aggro", "Midrange", "Control", "Tempo", "Ramp", "Combo",
                 "Murktide", "Reanimator", "Sacrifice", "Creativity", "Cauldron", "Pixie",
                 "Spellementals", "Birthing Ritual", "Convoke", "Greasefang"}


def plan(format_name, conn=None):
    """[(deck_id, old, new, rule, similarity)] -- no writes."""
    own = conn is None
    conn = conn or get_connection()
    try:
        idx = Index(format_name, conn)
        src = dict(conn.execute(
            "SELECT d.id, d.source_archetype FROM decks d JOIN events e ON e.id = d.event_id "
            "WHERE lower(e.format) = lower(?) AND COALESCE(d.source_archetype, '') != ''",
            (format_name,)).fetchall())
    finally:
        if own:
            conn.close()
    out, recolors = [], []
    for deck_id in idx.ids:
        if idx.is_clean(deck_id):
            continue
        old = idx.label[deck_id]
        ruled = None
        if format_name.lower() in RULE_FORMATS:      # hand-written signature rules outrank a vote
            try:
                ruled = classify_by_cards(idx.cards[deck_id], format_name)
            except Exception:
                ruled = None
        ruled = canonical_label(ruled) if ruled else None
        if ruled and plays(idx.colors[deck_id], ruled) is not False:
            if ruled != old:
                out.append((deck_id, old, ruled, "rules", ""))
            continue
        hit = idx.classify(deck_id)
        if hit and hit[0] != old:
            out.append((deck_id, old, hit[0], "cards", hit[1]))
            continue
        want = canonical_label(src.get(deck_id, ""))
        if want and not is_junk(want) and want != old and plays(idx.colors[deck_id], want) is not False:
            out.append((deck_id, old, want, "source", ""))
            continue
        swapped = recolored(old, idx.colors[deck_id])
        if swapped and swapped.split(" ", 2 if swapped.startswith("Mono ") else 1)[-1] in RECOLOR_NOUNS:
            recolors.append((deck_id, old, canonical_label(swapped), "recolor", ""))
    # A recolor keeps the deck's noun and trusts it, so it only applies where many
    # decks make the same move ("Dimir Murktide" -> "Izzet Murktide", 600 Modern lists
    # with no black card); a one-off would just mint a new label.
    moves = Counter((o, n) for _, o, n, _, _ in recolors)
    out += [r for r in recolors if moves[(r[1], r[2])] >= RECOLOR_MIN]
    return out


def crosswalk_plan(format_name, min_sim=0.5, conn=None):
    """Decks stored under a crosswalk key -> the crosswalk name, for decks that
    resemble the target's list (cosine to its mean mainboard vector >= min_sim).

    The guard matters for names that meant something else years ago: 429 of
    2,250 Modern `Urzatron` decks are not Eldrazi Tron (2026-12-29). Those keep
    their stored name; the read-time crosswalk still pools them in standings."""
    import numpy as np
    from sklearn.preprocessing import normalize as l2

    from analysis.label_crosswalk import CROSSWALK

    table = CROSSWALK.get(format_name.lower()) or {}
    if not table:
        return []
    idx = Index(format_name, conn)
    labels = np.array([idx.label[i] for i in idx.ids])
    out = []
    for target in set(table.values()):
        keys = [k for k, v in table.items() if v == target]
        # the target's own decks, or -- when it has none stored yet -- its largest key
        base = labels == target
        if base.sum() < 5:
            base = labels == max(keys, key=lambda k: int((labels == k).sum()))
        if base.sum() < 5:
            continue
        centroid = l2(np.asarray(idx.X[base].mean(axis=0)))
        for key in keys:
            rows = np.where(labels == key)[0]
            if not len(rows):
                continue
            sims = np.asarray(idx.X[rows] @ centroid.T).ravel()
            out += [(idx.ids[r], key, target, "crosswalk", round(float(s), 3))
                    for r, s in zip(rows, sims) if s >= min_sim]
    return out


def run(format_name, commit=False, crosswalk=False):
    changes = crosswalk_plan(format_name) if crosswalk else plan(format_name)
    for (rule, old, new), n in Counter((r, o, w) for _, o, w, r, _ in changes).most_common(25):
        print(f"{n:6d}  {rule:6s} {old or '(empty)':28s} -> {new}")
    print(f"{format_name}: {len(changes)} labels {'changed' if commit else 'would change (add --commit)'}")
    if commit and changes:
        _OUT.mkdir(parents=True, exist_ok=True)
        path = _OUT / f"{format_name}-{datetime.now():%Y%m%d-%H%M%S}.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerows([("deck_id", "old", "new", "rule", "similarity"), *changes])
        with get_connection() as conn:
            # `AND archetype = old`: a row another writer changed since the plan is left alone
            conn.executemany("UPDATE decks SET archetype = ? WHERE id = ? AND COALESCE(archetype, '') = ?",
                             [(new, i, old) for i, old, new, _, _ in changes])
            conn.commit()
        print(f"manifest: {path}")
    return changes


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--format", required=True)
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--crosswalk", action="store_true",
                    help="instead: store the crosswalk name on decks that resemble the target")
    a = ap.parse_args()
    run(a.format, a.commit, a.crosswalk)
