"""One deck against the current field in Forge (analysis/forge_runner.py), one opponent at a time.

Finished matchups are kept in data/forge_cache.json, keyed by both lists, the Forge version and
the AI settings, so a second run plays only what changed. There is deliberately no overall win
rate: Forge's AI missed recorded results by 19 points on average (docs/reports/2026-12-30-forge-calibration.md).
"""
import hashlib
import json
import os

CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "forge_cache.json")
_KEPT = ("games", "a_wins", "b_wins", "draws", "play_pct", "draw_pct", "a_win_pct", "unsupported", "dead_a", "dead_b")


def field_decks(fmt: str, mine: str, top: int) -> tuple:
    """([(archetype, share 0-1)] biggest first without `mine`, words for the field): the same
    field EV vs Field uses."""
    from analysis.deck_ev import _default_field_shares, _paper_field_shares
    from analysis.label_crosswalk import field_label
    shares, words = _paper_field_shares(fmt)
    if not shares:
        shares, source = _default_field_shares(fmt)
        words = {"decks-14d": "decklists of the last 14 days",
                 "matches-14d": "match seats of the last 14 days"}.get(source or "", "")
    me = field_label(mine, fmt).lower()
    ranked = sorted(((a, s) for a, s in shares.items() if a.lower() != me), key=lambda t: (-t[1], t[0]))
    return ranked[:top], words


def cache_key(main_a: dict, main_b: dict, jar: str) -> str:
    from analysis.forge_runner import AI_FLAGS
    body = [sorted(main_a.items()), sorted(main_b.items()), os.path.basename(jar), list(AI_FLAGS)]
    return hashlib.sha256(json.dumps(body).encode()).hexdigest()


def load_cache(path: str | None = None) -> dict:
    try:
        with open(path or CACHE, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_result(key: str, result: dict, path: str | None = None) -> None:
    """Add one matchup; written to a side file first so a crash cannot leave half a cache."""
    path = path or CACHE
    data = load_cache(path)
    data[key] = {k: result.get(k) for k in _KEPT}
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(path + ".tmp", path)


def play_field(main: dict, opponents: list, games: int, stop, forge: dict, on_row=lambda rows: None,
               play=None, path: str | None = None) -> list:
    """Play `main` against each opponent {"name", "share", "main", "list"}; returns the rows so far
    with "result" (None = not played) and "cached". Stops between and inside matchups."""
    if play is None:
        from analysis.forge_runner import run_matchup as play
    rows = [dict(o, result=None, cached=False) for o in opponents]
    cache = load_cache(path)
    for r in rows:                                   # everything already known shows at once
        hit = cache.get(cache_key(main, r["main"], forge["jar"])) if r["main"] else None
        if hit and hit.get("games", 0) >= games:
            r.update(result=hit, cached=True)
    on_row(rows)
    for r in rows:
        if r["result"] or not r["main"]:
            continue
        if stop.is_set():
            break
        try:
            got = play(main, r["main"], games=games, forge=forge, stop=stop)
        except RuntimeError as e:
            r["error"] = str(e)
            on_row(rows)
            continue
        if got["games"]:
            r["result"] = got
            if got["games"] >= games:
                save_result(cache_key(main, r["main"], forge["jar"]), got, path)
        on_row(rows)
    return rows
