"""Is this list legal to register? Constructed rules: at least 60 main, at most 15 side,
at most 4 of a card across both (basic lands and "any number" cards aside), every card
legal in the format. Reads card_data only."""
import json
import os
import re
from datetime import date

_WORDS = {"seven": 7, "nine": 9}


def stored_name(name: str) -> str:
    """'Wear / Tear' and 'Wear/Tear' -> 'Wear // Tear', the name Scryfall keeps current."""
    return re.sub(r"\s*/{1,2}\s*", " // ", name.strip())


def copy_limit(type_line: str, oracle: str) -> float:
    if "Basic" in (type_line or "") or "any number of cards named" in (oracle or ""):
        return float("inf")
    m = re.search(r"up to (\w+) cards named", oracle or "")
    return _WORDS.get(m.group(1), 4) if m else 4


def legalities_checked_on() -> str | None:
    """Day of the Scryfall file the weekly job refreshes every stored legality from.
    A row's own enriched_at moves only when its legality CHANGED, so an unchanged card
    looked nine months old the day after a full refresh (2026-12-31).
    ponytail: file date, so a download without the refresh step reads as current."""
    from scrapers.scryfall import BULK_PATH
    return date.fromtimestamp(os.path.getmtime(BULK_PATH)).isoformat() if os.path.exists(BULK_PATH) else None


def check_list(main: dict, side: dict, fmt: str, conn, fetch=None) -> dict:
    """{"issues": [{card, zone, qty, issue}], "oldest"}. `fetch(name)` -> card dict or
    None, for cards not stored."""
    want = {n: stored_name(n) for n in {**main, **side}}
    names = sorted(set(want) | set(want.values()))
    rows = {r[0]: r for r in conn.execute(
        "SELECT name, legalities, enriched_at, type_line, oracle_text FROM card_data "
        f"WHERE name IN ({','.join('?' * len(names))})", names)}
    cards, seen = {}, []
    for n, full in want.items():
        r = rows.get(full) or rows.get(n)
        if r:
            try:
                leg = json.loads(r[1] or "{}")
            except (TypeError, ValueError):
                leg = {}
            cards[n] = (leg, r[3], r[4])
            seen.append(r[2])
        else:
            c = (fetch(n) if fetch else None) or {}
            cards[n] = (c.get("legalities") or {}, c.get("type_line"), c.get("oracle_text"))
    issues = []
    n_main, n_side = sum(main.values()), sum(side.values())
    if n_main < 60:
        issues.append({"card": "Main deck total", "zone": "Main", "qty": n_main,
                       "issue": f"Needs at least 60 cards (has {n_main})"})
    if n_side > 15:
        issues.append({"card": "Sideboard total", "zone": "Side", "qty": n_side,
                       "issue": f"At most 15 cards (has {n_side})"})
    copies = {}
    for zone in (main, side):
        for n, q in zone.items():
            copies.setdefault(want[n].lower(), [n, 0])[1] += q
    for n, q in copies.values():
        limit = copy_limit(cards[n][1], cards[n][2])
        if q > limit:
            issues.append({"card": n, "zone": "Main + side", "qty": q, "issue": f"At most {limit} copies"})
    for zone, label in ((main, "Main"), (side, "Side")):
        for n, q in zone.items():
            status = str(cards[n][0].get(fmt, "")).lower()
            if status in ("banned", "not_legal", "restricted"):
                issues.append({"card": n, "zone": label, "qty": q,
                               "issue": f"{status.replace('_', ' ').title()} in {fmt}"})
            elif not cards[n][0]:
                issues.append({"card": n, "zone": label, "qty": q,
                               "issue": "Card not recognised: check the spelling"})
    oldest = min((d for d in seen if d), default=None)
    return {"issues": issues, "oldest": max(filter(None, (oldest, legalities_checked_on())), default=None)}
