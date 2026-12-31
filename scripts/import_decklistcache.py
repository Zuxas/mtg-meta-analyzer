"""Import match results from a clone of github.com/fbettega/MTG_decklistcache (GPL-3.0) into
card_matches.db, decks named by their cards (analysis/card_matches.py).

    git clone --depth 1 https://github.com/fbettega/MTG_decklistcache.git <folder>
    python -m scripts.import_decklistcache <folder> modern --since 2026-06-01             # report only
    python -m scripts.import_decklistcache <folder> modern --since 2026-06-01 --commit

Reads the main database, never writes to it. MTGO events hold the playoff rounds; melee.gg
events hold every round. A list its cards cannot name keeps the name typed on melee, and a match
only we have is carried over, so an event never ends up with fewer matches than before.
Re-running replaces the format's rows from --since on.
"""
import argparse
import glob
import json
import os
import re
import sqlite3
from collections import Counter

from analysis.card_matches import SCHEMA, Namer, path

SITES = ("MTGO", "MTGmelee")


def known_lists(con, fmt: str, since: str) -> dict:
    from analysis.label_crosswalk import field_label
    from db.helpers import SQL_NORM_DATE
    out = {}
    for i, arch, card, n in con.execute(
            "SELECT d.id, d.archetype, c.name, dc.quantity FROM decks d JOIN events e ON e.id = d.event_id "
            "JOIN deck_cards dc ON dc.deck_id = d.id AND dc.is_sideboard = 0 JOIN cards c ON c.id = dc.card_id "
            f"WHERE lower(e.format) = ? AND {SQL_NORM_DATE.format(col='e.date')} >= ? AND COALESCE(d.archetype, '') != ''",
            (fmt, since)):
        out.setdefault(i, (field_label(arch, fmt), {}))[1][card] = n
    return {i: v for i, v in out.items() if sum(v[1].values()) >= 60}


def event_key(site: str, uri: str) -> str:
    tid = re.search(r"/View/(\d+)", uri or "")
    return f"mtgmelee_{tid.group(1)}" if site == "MTGmelee" and tid else f"{site.lower()}:{(uri or '').rstrip('/').rsplit('/', 1)[-1]}"


def result_of(text: str):
    """"2-1-0" from player 1's side -> 'player1' / 'player2' / 'draw'; None when not a result."""
    m = re.match(r"(\d+)-(\d+)", text or "")
    if not m or (m[1], m[2]) == ("0", "0"):
        return None
    a, b = int(m[1]), int(m[2])
    return "draw" if a == b else "player1" if a > b else "player2"


def norm(player: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (player or "").lower())


def round_no(name) -> str:
    """"Round 7" -> "7"; "Quarterfinals" -> "" (melee numbers playoff rounds, this data names them)."""
    m = re.search(r"(\d+)\s*$", str(name or ""))
    return m.group(1) if m else ""


def read_event(doc: dict, namer, ours=()) -> tuple:
    """(rows, counts). `ours` = our rows of the event: (round, player1, player2, typed 1, typed 2,
    result). Row = (round, player1, player2, arch1, arch2, result)."""
    n = Counter()
    names, typed = {}, {}
    for _r, p1, p2, a1, a2, _res in ours:
        typed[norm(p1)], typed[norm(p2)] = a1, a2
    for d in doc.get("Decks") or []:
        main = {}
        for c in d.get("Mainboard") or []:
            main[c["CardName"]] = main.get(c["CardName"], 0) + c["Count"]
        if sum(main.values()) >= 60:
            arch = namer.name(main)
            n["lists named by cards" if arch else "lists the cards cannot name"] += 1
            if arch:
                names[norm(d["Player"])] = arch
    who = lambda p: names.get(norm(p)) or typed.get(norm(p))
    rows, numbered, busy, playoff = [], set(), set(), Counter()
    for r in doc.get("Rounds") or []:
        for m in r.get("Matches") or []:
            p1, p2, res = m.get("Player1"), m.get("Player2"), result_of(m.get("Result"))
            if not res or not norm(p1) or not norm(p2) or norm(p1) == norm(p2):
                continue
            n["matches in them"] += 1
            pair = frozenset((norm(p1), norm(p2)))
            if not (who(p1) and who(p2)):
                continue
            rnd = str(r.get("RoundName") or "")
            if round_no(rnd):
                if (round_no(rnd), pair) in numbered:
                    continue
                numbered.add((round_no(rnd), pair))
                busy |= {(round_no(rnd), p) for p in pair}
            else:
                playoff[pair] += 1
            rows.append((rnd, p1, p2, who(p1), who(p2), res))
    for rnd, p1, p2, _a, _b, res in ours:
        pair = frozenset((norm(p1), norm(p2)))
        if (str(rnd), pair) in numbered:
            continue
        if any((str(rnd), p) in busy for p in pair):    # one match per player and round: a respelled name
            n["ours, same match under another spelling"] += 1
            continue
        if playoff[pair]:                       # the same playoff match under a round number
            playoff[pair] -= 1
            continue
        if res in ("player1", "player2", "draw"):
            n["carried over from our own rows"] += 1
            rows.append((f"Round {rnd}", p1, p2, who(p1), who(p2), res))
    return rows, n


def collect(folder: str, fmt: str, since: str, con) -> tuple:
    """(rows for card_matches, Counter of what happened)"""
    from analysis.label_crosswalk import field_label
    from db.match_exclusions import load_registry, split_rows
    namer = Namer(known_lists(con, fmt, since))
    ours = {}
    for ev, *r in con.execute("SELECT event_id, round, player1, player2, player1_arch, player2_arch, result FROM matches "
                              "WHERE lower(format) = ? AND source = 'mtgmelee'", (fmt,)):
        ours.setdefault(ev, []).append((r[0], r[1], r[2], field_label(r[3], fmt), field_label(r[4], fmt), r[5]))
    registry = load_registry(con)
    out, seen, n = {}, set(), Counter()
    for site in SITES:
        for f in sorted(glob.glob(os.path.join(folder, "Tournaments", site, "*", "*", "*", "*.json"))):
            try:
                with open(f, encoding="utf-8") as fh:
                    doc = json.load(fh)
            except (OSError, ValueError):
                n["unreadable files"] += 1
                continue
            t = doc["Tournament"]
            formats = t.get("Formats") or ""
            if (formats if isinstance(formats, str) else formats[0]).lower() != fmt or t["Date"][:10] < since:
                continue
            ev = event_key(site, t.get("Uri"))
            if ev in seen:
                n["files of an event already read"] += 1
                continue
            rows, k = read_event(doc, namer, ours.get(ev, ()))
            n += k
            n["events read"] += 1
            keep, dropped = split_rows([{"event_id": ev, "round": int(round_no(r[0]) or 0), "source": "mtgmelee", "row": r}
                                        for r in rows], registry)
            n["refused: excluded event or round"] += len(dropped)
            if not keep:
                continue
            seen.add(ev)
            for x in keep:
                rnd, p1, p2, a1, a2, res = x["row"]
                out[(ev, rnd, p1, p2)] = (ev, rnd, p1, p2, a1, a2, res, fmt, t["Date"][:10])
            n["matches taken"] += len(keep)
            n["our typed rows replaced"] += len(ours.get(ev, ()))
    return list(out.values()), n


def same_winner(rows, con, fmt: str) -> tuple:
    """(matches found in our own rows too, how many name the same winner): guards against
    reading a result from the wrong side."""
    ours = {}
    for ev, rnd, p1, p2, res in con.execute("SELECT event_id, round, player1, player2, result FROM matches WHERE "
                                            "lower(format) = ? AND source = 'mtgmelee'", (fmt,)):
        ours[(ev, str(rnd), frozenset((norm(p1), norm(p2))))] = {"player1": norm(p1), "player2": norm(p2)}.get(res, res)
    both = same = 0
    for ev, rnd, p1, p2, _a, _b, res, *_ in rows:
        o = ours.get((ev, round_no(rnd), frozenset((norm(p1), norm(p2)))))
        if o is not None:
            both += 1
            same += o == {"player1": norm(p1), "player2": norm(p2)}.get(res, res)
    return both, same


def save(rows, fmt: str, since: str) -> int:
    con = sqlite3.connect(path())
    try:
        with con:
            con.execute(SCHEMA)
            con.execute("DELETE FROM card_matches WHERE format = ? AND event_date >= ?", (fmt, since))
            con.executemany("INSERT INTO card_matches VALUES (?,?,?,?,?,?,?,?,?)", rows)
            return con.execute("SELECT COUNT(*) FROM card_matches WHERE format = ?", (fmt,)).fetchone()[0]
    finally:
        con.close()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("folder")
    ap.add_argument("format")
    ap.add_argument("--since", required=True, help="YYYY-MM-DD")
    ap.add_argument("--commit", action="store_true")
    a = ap.parse_args(argv)
    from db.database import get_connection
    fmt = a.format.lower()
    with get_connection() as con:
        rows, n = collect(a.folder, fmt, a.since, con)
        both, same = same_winner(rows, con, fmt)
    for k, v in n.items():
        print(f"{k}: {v:,}")
    print(f"mirrors among them: {sum(r[4] == r[5] for r in rows):,}")
    print(f"also in our own rows: {both:,}, same winner {same:,}")
    if both and same / both < 0.98:
        print("STOP: results disagree with our own rows; nothing written.")
        return 1
    if a.commit:
        print(f"WROTE {path()}: {save(rows, fmt, a.since):,} {fmt} matches")
    else:
        print("Report only: add --commit to write.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
