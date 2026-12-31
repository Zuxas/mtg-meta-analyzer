"""How far are Forge's AI-vs-AI games from recorded match results?

Plays Forge games for the matchups with the most recorded matches and writes one
JSON line per matchup, so an interrupted run continues where it stopped. Reads the
database only.

    python -m scripts.forge_calibration run out.jsonl --pairs 12 --games 100
    python -m scripts.forge_calibration report out.jsonl
"""
import argparse
import json
import os
from collections import defaultdict
from statistics import mean

FORMATS = ("modern", "standard")


def pick_pairs(real: dict, shares: dict, count: int, per_deck: int = 4) -> list:
    """[(deck a, deck b, recorded % for a, matches)]: most recorded matches first, both
    decks currently played, no mirror, and no deck in more than `per_deck` pairs."""
    seen, rows = set(), []
    for a, opponents in real.items():
        for b, e in opponents.items():
            key = tuple(sorted((a, b)))
            if a != b and key not in seen and a in shares and b in shares:
                seen.add(key)
                rows.append((a, b, round(100 * e["win_rate"], 1), e["total"]))
    rows.sort(key=lambda r: -r[3])
    used, out = defaultdict(int), []
    for r in rows:
        if len(out) < count and used[r[0]] < per_deck and used[r[1]] < per_deck:
            used[r[0]] += 1
            used[r[1]] += 1
            out.append(r)
    return out


def summary(rows: list) -> dict:
    """Mean absolute gap, correlation, direction agreement, and the gap per role and deck.
    A deck's `bias` is Forge minus recorded from that deck's side, averaged over its pairs."""
    gaps = [r["forge"] - r["real"] for r in rows]
    fx, rx = [r["forge"] for r in rows], [r["real"] for r in rows]
    mf, mr = mean(fx), mean(rx)
    var = (sum((x - mf) ** 2 for x in fx) * sum((x - mr) ** 2 for x in rx)) ** 0.5
    by_role, by_deck = defaultdict(list), defaultdict(list)
    for r, g in zip(rows, gaps):
        by_role[" / ".join(sorted((r["role_a"], r["role_b"])))].append(abs(g))
        by_deck[r["a"]].append(g)
        by_deck[r["b"]].append(-g)
    return {"pairs": len(rows), "mean_abs_gap": round(mean(map(abs, gaps)), 1),
            "always_50_gap": round(mean(abs(50 - x) for x in rx), 1),
            "correlation": round(sum((x - mf) * (y - mr) for x, y in zip(fx, rx)) / var, 2) if var else None,
            "same_side": sum(1 for x, y in zip(fx, rx) if (x - 50) * (y - 50) > 0),
            "by_role": {k: (round(mean(v), 1), len(v)) for k, v in sorted(by_role.items())},
            "bias": {k: (round(mean(v), 1), len(v)) for k, v in sorted(by_deck.items(), key=lambda kv: mean(kv[1]))}}


def run(path: str, pairs: int, games: int):
    from datetime import datetime, timedelta

    from analysis.deck_roles import classify_roles_batch
    from analysis.forge_runner import newest_list, run_matchup
    from analysis.win_rates import get_meta_standings, get_real_matchup_winrates
    from db.database import get_connection
    done = {(r["a"], r["b"]) for r in load(path)}
    for fmt in FORMATS:
        shares = {s["archetype"]: s for s in get_meta_standings(fmt, top=40, min_appearances=5,
                                                                since=datetime.now() - timedelta(weeks=8))}
        chosen = pick_pairs(get_real_matchup_winrates(fmt, min_matches=80), shares, pairs)
        roles = classify_roles_batch(sorted({d for r in chosen for d in r[:2]}), fmt)
        for a, b, real, n in chosen:
            if (a, b) in done:
                continue
            with get_connection() as conn:
                la, lb = newest_list(conn, a, fmt), newest_list(conn, b, fmt)
            if not la or not lb:
                continue
            got = run_matchup(la["main"], lb["main"], games=games)
            row = {"fmt": fmt, "a": a, "b": b, "real": real, "n": n, "forge": got["a_win_pct"], "games": got["games"],
                   "role_a": roles.get(a, "?"), "role_b": roles.get(b, "?"), "unsupported": got["unsupported"],
                   "sec": got["elapsed_sec"]}
            with open(path, "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(row, flush=True)


def load(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["run", "report"])
    ap.add_argument("path")
    ap.add_argument("--pairs", type=int, default=12, help="matchups per format")
    ap.add_argument("--games", type=int, default=100)
    a = ap.parse_args(argv)
    if a.what == "run":
        run(a.path, a.pairs, a.games)
    rows = [r for r in load(a.path) if r["forge"] is not None]
    if rows:
        print(json.dumps(summary(rows), indent=1))


if __name__ == "__main__":
    main()
