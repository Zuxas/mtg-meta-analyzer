"""Rebuild analysis/rotation_pool_2027.json: the cards that stay Standard-legal after 2027-01-29.

About 25 requests to Scryfall's public API, 150 ms apart. Run by hand when a ban list changes;
never on a schedule.

    python -m scripts.build_rotation_pool
"""
import json
import os
import time
import urllib.parse
import urllib.request

from analysis.rotation import ROTATION

HEADERS = {"User-Agent": "mtg-meta-analyzer/1.0 (personal analysis tool)", "Accept": "application/json"}


def _get(url: str) -> dict:
    time.sleep(0.15)
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=60) as r:
        return json.load(r)


def staying_sets(sets: list) -> list:
    """Codes of the paper core / expansion sets that stay: Foundations and everything from 2025-2026."""
    leaving = set(ROTATION["leaving"])
    return sorted(s["code"] for s in sets
                  if s.get("set_type") in ("core", "expansion") and not s.get("digital")
                  and s["code"] not in leaving
                  and (s["code"] == "fdn" or "2025-01-01" <= (s.get("released_at") or "") < ROTATION["date"]))


def main():
    import argparse
    from analysis.rotation import name_key
    ap = argparse.ArgumentParser()
    ap.add_argument("--hash", nargs="*", default=[], help="card names to store as a hash (names the push scanner blocks)")
    hashed = set(ap.parse_args().hash)
    stay = staying_sets(_get("https://api.scryfall.com/sets")["data"])
    query = "f:standard (" + " or ".join("e:" + c for c in stay) + ")"
    names, url = set(), "https://api.scryfall.com/cards/search?" + urllib.parse.urlencode({"q": query, "unique": "cards"})
    while url:
        page = _get(url)
        names.update(c["name"] for c in page["data"])
        url = page.get("next_page") if page.get("has_more") else None
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "analysis", "rotation_pool_2027.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump({"stay_sets": stay, "leaving": sorted(ROTATION["leaving"]), "names": sorted(names - hashed),
                   "hashed": sorted(name_key(n) for n in names & hashed),
                   "made": time.strftime("%Y-%m-%d")}, f)
    print(len(names), "cards stay legal;", len(stay), "sets:", ", ".join(stay))


if __name__ == "__main__":
    main()
