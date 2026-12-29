"""Record what MTGTop8 itself calls each deck, in ``decks.source_archetype``.

Why: on 2026-12-29 a spot check found stored labels that contradict the source
(a deck MTGTop8 lists as "Jeskai Eidetic Memory" stored as "Izzet Cauldron"),
and 3,300 Standard decks stored with no label although the event page names
them. Only 483 of 38,804 Standard MTGTop8 decks had ``source_archetype``, so
there was nothing to check a stored label against. This script re-reads each
event page (one request per event, 1.5 s apart) and fills the column.

It writes ``source_archetype`` only, and only where it is empty. It never
touches ``archetype`` -- relabeling from the recorded source label is a
separate, reviewed step (``--report`` shows what that step would change).

    python -m scripts.backfill_source_labels --format standard      # fill
    python -m scripts.backfill_source_labels --report                # compare, no network

Resumable: events already read are listed in data/source_label_backfill.done.
"""
import argparse
import sys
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
        ORDER BY e.id DESC
        """,
        (fmt, fmt),
    ).fetchall()


def fill(fmt=None, limit=None):
    from scrapers.mtgtop8 import scrape_event_decks  # sleeps DELAY per event

    with get_connection() as conn:
        events = _pending_events(conn, fmt)
    done = set(_DONE.read_text().split()) if _DONE.exists() else set()
    events = [e for e in events if str(e["id"]) not in done]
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
        want = canonical_label(r["source_archetype"])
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--format")
    ap.add_argument("--limit", type=int)
    ap.add_argument("--report", action="store_true")
    a = ap.parse_args()
    sys.exit(report(a.format) and 0 if a.report else fill(a.format, a.limit))
