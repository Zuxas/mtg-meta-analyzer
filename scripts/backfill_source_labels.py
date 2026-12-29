"""Record what MTGTop8 itself calls each deck, in ``decks.source_archetype``.

Why: on 2026-12-29 a spot check found stored labels that contradict the source
(a deck MTGTop8 lists as "Jeskai Eidetic Memory" stored as "Izzet Cauldron"),
and 3,300 Standard decks stored with no label although the event page names
them. Only 483 of 38,804 Standard MTGTop8 decks had ``source_archetype``, so
there was nothing to check a stored label against. This script re-reads each
event page (one request per event, 1.5 s apart) and fills the column.

The fill writes ``source_archetype`` only, and only where it is empty. Changing
``archetype`` is two separate, narrow steps: ``--fill-empty`` and ``--fix-colors``.
``--report`` lists every stored-vs-source disagreement.

    python -m scripts.backfill_source_labels --format standard      # fill
    python -m scripts.backfill_source_labels --report                # compare, no network
    python -m scripts.backfill_source_labels --fill-empty [--commit] # unlabeled decks take the source label
    python -m scripts.backfill_source_labels --fix-colors [--commit] # wrong-color labels take a fitting source label

Resumable: events already read are listed in data/source_label_backfill.done.
"""
import argparse
from collections import Counter

from pathlib import Path

from db.database import get_connection

_DONE = Path(__file__).parent.parent / "data" / "source_label_backfill.done"   # event ids already read


def _pending_events(conn, fmt):
    return conn.execute(
        """
        SELECT e.id, e.source_id, e.url
        FROM events e
        WHERE e.source = 'mtgtop8' AND (? IS NULL OR lower(e.format) = lower(?))
          AND EXISTS (SELECT 1 FROM decks d WHERE d.event_id = e.id
                      AND COALESCE(d.source_archetype, '') = '')
        -- events holding an unlabeled deck first (a sure gain), then newest first:
        -- recent events drive the meta numbers players act on.
        -- mtgtop8 dates are DD/MM/YY; a few rows are ISO.
        ORDER BY EXISTS (SELECT 1 FROM decks j WHERE j.event_id = e.id
                         AND COALESCE(j.archetype, '') = '') DESC,
                 CASE WHEN e.date LIKE '____-__-__' THEN substr(e.date, 3, 2) || substr(e.date, 6, 2) || substr(e.date, 9, 2)
                      ELSE substr(e.date, 7, 2) || substr(e.date, 4, 2) || substr(e.date, 1, 2) END DESC, e.id DESC
        """,
        (fmt, fmt),
    ).fetchall()


def fill(fmt=None, limit=None, first=()):
    from scrapers.mtgtop8 import scrape_event_decks  # sleeps DELAY per event

    with get_connection() as conn:
        events = _pending_events(conn, fmt)
    done = set(_DONE.read_text().split()) if _DONE.exists() else set()
    events = [e for e in events if str(e["id"]) not in done]
    if first:                           # stable sort: listed events move to the front, order otherwise kept
        events.sort(key=lambda e: e["id"] not in first)
    if limit:
        events = events[:limit]
    print(f"{len(events)} events to read", flush=True)
    filled = 0
    for n, ev in enumerate(events, 1):
        try:
            decks = scrape_event_decks(ev["source_id"], ev["url"])
        except Exception as e:  # one bad page must not end a multi-hour run
            print(f"  event {ev['source_id']}: {type(e).__name__}: {e}", flush=True)
            continue
        with get_connection() as conn:
            for dk in decks:
                if not dk["archetype"]:
                    continue
                filled += conn.execute(
                    "UPDATE decks SET source_archetype = ? WHERE event_id = ? AND source_id = ? "
                    "AND COALESCE(source_archetype, '') = ''",
                    (dk["archetype"], ev["id"], dk["source_id"]),
                ).rowcount
            conn.commit()
        with open(_DONE, "a") as f:      # a page that no longer lists a deck must not be re-read forever
            f.write(f"{ev['id']}\n")
        if n % 25 == 0:
            print(f"{n}/{len(events)} events, {filled} labels recorded", flush=True)
    print(f"done: {filled} labels recorded from {len(events)} events", flush=True)


def report(fmt=None, top=40):
    """Stored label vs canonical(source label). No network, no writes."""
    from analysis.archetypes import canonical_label, is_junk
    from analysis.label_crosswalk import apply_crosswalk

    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT lower(e.format) AS fmt, d.archetype, d.source_archetype
            FROM decks d JOIN events e ON e.id = d.event_id
            WHERE e.source = 'mtgtop8' AND COALESCE(d.source_archetype, '') != ''
              AND (? IS NULL OR lower(e.format) = lower(?))
            """,
            (fmt, fmt),
        ).fetchall()
    same = empty = 0
    diff = Counter()
    for r in rows:
        want = apply_crosswalk(canonical_label(r["source_archetype"]), r["fmt"])   # as upsert stores it
        if is_junk(r["archetype"]):
            empty += 1
        elif r["archetype"] == want:
            same += 1
        else:
            diff[(r["fmt"], r["archetype"], want)] += 1
    print(f"{len(rows)} decks with a source label: {same} agree, "
          f"{empty} stored empty, {sum(diff.values())} disagree")
    for (f, have, want), n in diff.most_common(top):
        print(f"{n:6d}  {f:9s} stored {have!r:32s} source {want!r}")
    return same, empty, diff


def fill_empty(fmt=None, commit=False):
    """Give unlabeled decks the canonical form of their recorded source label.

    Only rows whose stored label is empty/placeholder are written, so a curated
    label is never replaced. Returns [(deck_id, new_label)]."""
    from analysis.archetypes import canonical_label, is_junk
    from db.database import register_label_functions

    with get_connection() as conn:
        register_label_functions(conn)
        rows = conn.execute(
            """
            SELECT d.id, d.source_archetype
            FROM decks d JOIN events e ON e.id = d.event_id
            WHERE is_junk(d.archetype) AND COALESCE(d.source_archetype, '') != ''
              AND (? IS NULL OR lower(e.format) = lower(?))
            """,
            (fmt, fmt),
        ).fetchall()
        out = [(r["id"], canonical_label(r["source_archetype"])) for r in rows]
        out = [(i, lab) for i, lab in out if not is_junk(lab)]
        if commit:
            conn.executemany(
                "UPDATE decks SET archetype = ? WHERE id = ? AND is_junk(archetype)",
                [(lab, i) for i, lab in out],
            )
            conn.commit()
    for lab, n in Counter(lab for _, lab in out).most_common(15):
        print(f"{n:6d}  {lab}")
    print(f"{len(out)} unlabeled decks {'labeled' if commit else 'would be labeled (add --commit)'}")
    return out


def fix_color_conflicts(commit=False):
    """Replace a stored label that names a color the deck does not play with the
    source label, when the source label's colors do fit the deck.

    Measured 2026-12-29 on 321 stored-vs-source disagreements: where both fit the
    deck's colors (228) the stored label is usually the more specific one
    ("Izzet Looting" vs MTGTop8's "Izzet Aggro"), so those are left alone. Only
    the objectively wrong ones move. Returns [(deck_id, old, new)]."""
    from analysis.archetypes import canonical_label
    from scripts.audit_label_colors import plays, suspects

    bad, _, played = suspects()
    out = []
    with get_connection() as conn:
        for deck_id, _eid, _fmt, _source, label in bad:
            src = conn.execute("SELECT source_archetype FROM decks WHERE id = ?", (deck_id,)).fetchone()[0]
            want = canonical_label(src) if src else ""
            if want and want != label and plays(played[deck_id], want):
                out.append((deck_id, label, want))
        if commit:
            conn.executemany("UPDATE decks SET archetype = ? WHERE id = ? AND archetype = ?",
                             [(new, i, old) for i, old, new in out])
            conn.commit()
    for (old, new), n in Counter((o, w) for _, o, w in out).most_common(20):
        print(f"{n:6d}  {old!r} -> {new!r}")
    print(f"{len(out)} color-conflicting labels {'replaced' if commit else 'would be replaced (add --commit)'}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--format")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--first", help="JSON list of event ids to read before the rest")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--fill-empty", action="store_true", help="label unlabeled decks from source_archetype")
    ap.add_argument("--fix-colors", action="store_true",
                    help="replace labels naming an unplayed color with a source label that fits")
    ap.add_argument("--commit", action="store_true")
    a = ap.parse_args()
    if a.report:
        report(a.format)
    elif a.fill_empty:
        fill_empty(a.format, a.commit)
    elif a.fix_colors:
        fix_color_conflicts(a.commit)
    else:
        import json
        fill(a.format, a.limit, set(json.load(open(a.first))) if a.first else ())
