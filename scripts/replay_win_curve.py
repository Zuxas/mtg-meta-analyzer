"""Where was a recorded game won or lost?

    python -m scripts.replay_win_curve REPLAY.json --me SIM_DECK_KEY --opp SIM_DECK_KEY
           [--game 1] [--playouts 40] [--sim PATH_TO_MTG_SIM] [--names ARENA_IDS.json]

Turns the replay into one position per turn start (analysis/replay_position.py), hands
them to the simulator (its scripts/win_curve.py), and prints your chance to win at the
start of each turn. The biggest drop is the turn to look at.

--me / --opp are the simulator's deck keys (its apl/__init__.py); each deck's list in the
simulator stands in for the real 60, so pick the closest. --names is an optional
{Arena card id: name} file for cards the replay recorded without a name.

Read it with care: the number is how the simulator's scripted pilots fare from that
position, with the cards you could not see re-dealt every time. Where those pilots are
weak the curve is wrong. Tapped permanents, counters and token sizes are not in a replay.
"""
import json
import os
import subprocess
import sys
import tempfile

from analysis.replay_position import game_numbers, positions_from_replay

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def sim_dir(given=None):
    for p in (given, os.environ.get("MTG_SIM_DIR"), os.path.join(os.path.dirname(_ROOT), "mtg-sim")):
        if p and os.path.exists(os.path.join(p, "scripts", "win_curve.py")):
            return p
    return None


def sim_deck(sim, key):
    """The simulator's list for `key`: card names, one per copy (mainboard)."""
    code = ("import sys,io,contextlib\n"
            "sys.path.insert(0, %r)\n"
            "with contextlib.redirect_stdout(io.StringIO()):\n"
            "    from apl import APL_REGISTRY\n"
            "print(APL_REGISTRY[%r][2])\n" % (sim, key))
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=sim)
    if r.returncode or not r.stdout.strip():
        raise SystemExit("the simulator has no deck called %r" % key)
    out = []
    with open(os.path.join(sim, r.stdout.strip().splitlines()[-1]), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.lower().lstrip("/ ").startswith("sideboard"):
                break
            n, _, name = line.partition(" ")
            if n.isdigit():
                out += [name] * int(n)
    return out


def curve(replay, me, opp, game=None, playouts=40, sim=None, names=None):
    """(positions, simulator result dict). Raises SystemExit with a plain reason."""
    sim = sim_dir(sim)
    if not sim:
        raise SystemExit("simulator not found: pass --sim or set MTG_SIM_DIR")
    positions = positions_from_replay(replay, sim_deck(sim, me), sim_deck(sim, opp), game, names)
    if not positions:
        raise SystemExit("no turns found in that game of the replay")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(positions, f)
    try:
        r = subprocess.run([sys.executable, os.path.join(sim, "scripts", "win_curve.py"), f.name,
                            "--a", me, "--b", opp, "--playouts", str(playouts)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=sim)
    finally:
        os.remove(f.name)
    if r.returncode or not r.stdout.strip():
        raise SystemExit("the simulator failed: " + (r.stderr.strip().splitlines() or ["no output"])[-1])
    return positions, json.loads(r.stdout.strip().splitlines()[-1])


def main(argv):
    args, path, it = {}, None, iter(argv)
    for a in it:
        if a.startswith("--"):
            args[a] = next(it, "")
        else:
            path = a
    if not path or "--me" not in args or "--opp" not in args:
        print(__doc__)
        return 2
    with open(path, encoding="utf-8") as f:
        replay = json.load(f)
    names = None
    if args.get("--names"):
        with open(args["--names"], encoding="utf-8") as f:
            names = json.load(f)
    game = int(args["--game"]) if args.get("--game") else None
    positions, res = curve(replay, args["--me"], args["--opp"], game, int(args.get("--playouts", 40)),
                           args.get("--sim"), names)
    print("game %s of %s" % (game or game_numbers(replay)[0], os.path.basename(path)))
    prev = None
    for row, p in zip(res["curve"], positions):
        change = "" if prev is None else "  %+.0f" % (100 * (row["win_rate"] - prev))
        print("  turn %2d (%s): life %2d-%2d, permanents %2d-%2d  you win %3.0f%%%s" % (
            p["arena_turn"], "yours" if p["to_play"] == "a" else "theirs", p["a"]["life"], p["b"]["life"],
            len(p["a"]["battlefield"]), len(p["b"]["battlefield"]), 100 * row["win_rate"], change))
        prev = row["win_rate"]
    rates = [r["win_rate"] for r in res["curve"]]
    drops = [(b - a, k + 1) for k, (a, b) in enumerate(zip(rates, rates[1:]))]
    if drops and min(drops)[0] < 0:
        change, k = min(drops)
        print("biggest drop: %.0f points, going into turn %d" % (-100 * change, positions[k]["arena_turn"]))
    missing = max(p["unnamed"]["a"] + p["unnamed"]["b"] for p in positions)
    if missing:
        print("warning: up to %d cards on the table could not be named and are missing; "
              "pass --names" % missing)
    if res.get("skipped"):
        print("cards the simulator did not know: %s" % ", ".join(res["skipped"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
