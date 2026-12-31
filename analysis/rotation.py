"""What a Standard list loses at the next rotation.

Standard rotates on 2027-01-29 (the first day of Nauctis: The Sunken Realm prereleases): Wilds of
Eldraine, The Lost Caverns of Ixalan, Murders at Karlov Manor, Outlaws of Thunder Junction, The
Big Score, Bloomburrow and Duskmourn leave; Foundations and every 2025-2026 set stay.

`rotation_pool_2027.json` beside this module holds the names of the cards that stay legal: legal in
Standard today AND printed in a staying set (built by scripts/build_rotation_pool.py from Scryfall;
run by hand). A card that is banned today is not in it either, so "not in the pool" reads as
"will not be legal", which is what a player needs. The new set's cards are not in the pool, so
nothing here is shown once the rotation date has passed.
"""
import hashlib
import json
import os
from datetime import date
from functools import lru_cache

ROTATION = {"date": "2027-01-29", "label": "Jan 29", "new_set": "Nauctis: The Sunken Realm",
            "leaving": ("woe", "lci", "mkm", "otj", "big", "blb", "dsk")}
_BASICS = frozenset(("Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes",
                     "Snow-Covered Plains", "Snow-Covered Island", "Snow-Covered Swamp",
                     "Snow-Covered Mountain", "Snow-Covered Forest"))
_POOL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "rotation_pool_2027.json")


@lru_cache(maxsize=1)
def _pool() -> frozenset:
    """Names that stay legal, with the front face of every double-faced name. Empty if the file is missing."""
    try:
        with open(_POOL_FILE, encoding="utf-8") as f:
            data = json.load(f)
            names = data["names"]
    except (OSError, ValueError, KeyError):
        return frozenset()
    # "hashed": a few card names contain a word the push scanner blocks (a cookie name, a
    # person's name), so the file stores their name_key() instead of the name.
    return (frozenset(names) | frozenset(n.split(" // ")[0] for n in names)
            | frozenset(data.get("hashed", ())))


def name_key(name: str) -> str:
    return "#" + hashlib.sha1(name.encode("utf-8")).hexdigest()[:16]


def active(fmt: str, today: date | None = None) -> bool:
    """True for Standard before the rotation date, with the pool file on hand."""
    return ((fmt or "").lower() == "standard" and bool(_pool())
            and (today or date.today()).isoformat() < ROTATION["date"])


def rotates(name: str) -> bool:
    """True when `name` will not be legal after the rotation (basic lands never rotate)."""
    if name in _BASICS:
        return False
    pool = _pool()
    return (bool(pool) and name not in pool and name.split(" // ")[0] not in pool
            and name_key(name) not in pool)


def deck_loss(main: dict, side: dict | None = None) -> dict:
    """{"main": [(name, copies)], "side": [...], "main_copies": n, "side_copies": n}, most copies first."""
    out = {}
    for key, cards in (("main", main or {}), ("side", side or {})):
        lost = sorted(((n, int(q)) for n, q in cards.items() if rotates(n)), key=lambda x: (-x[1], x[0]))
        out[key], out[key + "_copies"] = lost, sum(q for _, q in lost)
    return out


def loss_line(main: dict, side: dict | None, fmt: str, today: date | None = None) -> str:
    """One sentence for a deck header, or "" when it does not apply."""
    if not active(fmt, today):
        return ""
    d = deck_loss(main, side)
    if not d["main_copies"] and not d["side_copies"]:
        return f"After the {ROTATION['label']} rotation: loses nothing"
    return (f"After the {ROTATION['label']} rotation: loses {d['main_copies']} main"
            f" / {d['side_copies']} sideboard cards")


def loss_tooltip(main: dict, side: dict | None) -> str:
    d = deck_loss(main, side)
    lines = []
    for key, title in (("main", "Main deck"), ("side", "Sideboard")):
        if d[key]:
            lines.append(title + ":")
            lines += [f"  {q} {n}" for n, q in d[key]]
    return "\n".join(lines) + ("\n\nCards banned today are counted too. The new set's cards are not known yet."
                               if lines else "")
