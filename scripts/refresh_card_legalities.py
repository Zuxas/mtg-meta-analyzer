"""Refresh stored card legalities from the Scryfall bulk file (2026-12-30, owner's yes).

`card_data.legalities` is written once, when a card is first enriched, so a ban or
a set release after that date is missing: legal new-set cards read "not_legal" and
banned cards read "legal". This script rewrites the legalities of every stored card
from the bulk file the weekly Scryfall job already downloads.

    python -m scripts.refresh_card_legalities            # dry run
    python -m scripts.refresh_card_legalities --commit   # backs the database up, then writes

Touches only `card_data.legalities` and `card_data.enriched_at`, and only on rows
whose legalities differ. Nothing is added or deleted.
"""
import argparse
import json
import sqlite3
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

FORMATS = ("standard", "pioneer", "modern", "legacy", "pauper", "vintage")
_NOT_A_CARD = {"token", "double_faced_token", "emblem", "art_series", "vanguard", "scheme", "planar"}


def _rank(card: dict) -> tuple:
    """Higher is the better entry for a name: a real card over a token or souvenir,
    then the one that is playable somewhere."""
    leg = card.get("legalities") or {}
    return (card.get("layout") not in _NOT_A_CARD and card.get("set_type") != "memorabilia",
            sum(1 for v in leg.values() if v != "not_legal"))


def bulk_legalities(cards) -> dict:
    """{name: legalities} from the bulk list, by full name and by each face name.
    The file can hold several entries for one name: the best-ranked one wins, and a
    face name never overrides a card that has that name as its own."""
    best, faces = {}, {}
    for card in cards:
        name = card.get("name")
        if not name:
            continue
        if name not in best or _rank(card) > _rank(best[name]):
            best[name] = card
        for face in card.get("card_faces") or []:
            fn = face.get("name")
            if fn and (fn not in faces or _rank(card) > _rank(faces[fn])):
                faces[fn] = card
    out = {n: c.get("legalities") or {} for n, c in faces.items()}
    out.update({n: c.get("legalities") or {} for n, c in best.items()})
    return out


def plan(con, legal: dict):
    """[(name, old dict, new dict)] for stored cards whose legalities differ."""
    changes = []
    for name, raw in con.execute("SELECT name, legalities FROM card_data"):
        new = legal.get(name)
        if not new:
            continue
        try:
            old = json.loads(raw) if raw else {}
        except (TypeError, ValueError):
            old = {}
        if old != new:
            changes.append((name, old, new))
    return changes


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--no-backup", action="store_true",
                    help="for the weekly job: legalities can always be rebuilt from the bulk file")
    ap.add_argument("--db", default=None)
    ap.add_argument("--bulk", default=None)
    a = ap.parse_args(argv)
    if a.db is None:
        from db.database import DB_PATH
        a.db = DB_PATH
    if a.bulk is None:
        from scrapers.scryfall import BULK_PATH
        a.bulk = BULK_PATH
    with open(a.bulk, encoding="utf-8") as f:
        legal = bulk_legalities(json.load(f))
    age = time.strftime("%Y-%m-%d", time.localtime(Path(a.bulk).stat().st_mtime))
    con = sqlite3.connect(a.db) if a.commit else sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    changes = plan(con, legal)
    moves = Counter((fmt, old.get(fmt), new.get(fmt)) for _n, old, new in changes for fmt in FORMATS
                    if old.get(fmt) != new.get(fmt))
    for (fmt, o, n), k in sorted(moves.items(), key=lambda kv: (kv[0][0], -kv[1])):
        names = [nm for nm, old, new in changes if old.get(fmt) == o and new.get(fmt) == n][:5]
        print(f"  {fmt:9s} {str(o):10s} -> {str(n):10s} {k:5d}  e.g. {', '.join(names)}".encode("ascii", "replace").decode())
    print(f"bulk file dated {age}: {len(changes)} of the stored cards" + ("" if a.commit else " would change"))
    if not a.commit or not changes:
        return 0
    if not a.no_backup:
        dst = Path(a.db).with_name(f"{Path(a.db).stem}.pre_legalities_{time.strftime('%Y%m%d_%H%M%S')}.db")
        bak = sqlite3.connect(dst)
        con.backup(bak)
        bak.close()
        print(f"backup: {dst.name}")
    now = datetime.now().isoformat()
    with con:
        con.executemany("UPDATE card_data SET legalities=?, enriched_at=? WHERE name=?",
                        [(json.dumps(new), now, name) for name, _old, new in changes])
    print(f"done: {len(changes)} cards refreshed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
