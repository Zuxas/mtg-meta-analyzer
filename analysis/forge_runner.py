"""Play real, rules-correct games of Magic between two decks with Forge.

Forge (github.com/Card-Forge/forge) is a full rules engine with an AI pilot. Its
`sim` mode runs without the GUI. This module writes decks in Forge's format, runs
several Forge processes side by side and counts the results.

    python -m analysis.forge_runner standard "Dimir Midrange" "Azorius Momo" -n 100

Forge is not bundled. config.ini (or the FORGE_HOME / FORGE_JAVA environment
variables) says where it is:

    [forge]
    home = <folder with forge-gui-desktop-*-jar-with-dependencies.jar>
    java = <path to a Java 17+ java.exe>

What a Forge number is: rules-correct games played by Forge's AI, main decks only
(no sideboarding). The AI is fair with aggro and midrange and poor with control and
combo. Show it as a second opinion beside mtg-sim and real matches, never as the
matchup's win rate.

Checked against Forge 2.0.16 on 2026-12-30:
- Inside one run the LOSER of a game starts the next one (11 of 11 observed), so the
  better deck is on the draw more often. That pulls the rate toward 50% by at most a
  few points. `summarize` reports the play / draw split but keeps the plain rate as the
  headline: averaging the two sides rests half the number on the 15-20 games where a
  one-sided matchup's loser was on the draw.
- Some cards are marked in Forge's files as unusable for its AI; the deck plays on
  with dead cards. `ai_unplayable` / `dead_cards` report them.
- A card Forge does not know is dropped from the deck without stopping the run.
  `parse_unsupported` collects those names.
"""
import argparse
import configparser
import glob
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

JAR_GLOB = "forge-gui-desktop-*-jar-with-dependencies.jar"
MIN_PER_SIDE = 10          # games on the play AND on the draw before the split is shown
CHUNK = 25                 # at most this many games per Forge process (start-up costs about 10 s)
# Forge's "Hardest" profile plus its Monte Carlo search, which sim mode leaves off. Mean gap to
# recorded results on four Modern pairs, 120 games each (2026-12-30): 19 points against 29 for
# the default AI, at about three times the time. Two pairs improved a lot, two did not.
AI_FLAGS = ("-a", "Hardest", "Hardest", "-mc", "on")
_RESULT = re.compile(r"Game Result: Game \d+ ended in (?:\d+ ms\. Ai\((\d)\)-.*? has won!|a Draw)", re.I)
_UNSUPPORTED = re.compile(r'An unsupported card was requested: "(.+?)"')
_NAME_BY_SLOT = ("DeckA", "DeckB")


def to_forge_deck(name: str, mainboard: dict, sideboard: dict | None = None) -> str:
    """Forge .dck text. `name` must equal the file's stem: `sim -d` matches on it."""
    lines = ["[metadata]", f"Name={name}", "[Main]"]
    lines += [f"{int(q)} {card}" for card, q in mainboard.items() if int(q) > 0]
    if sideboard:
        lines += ["[Sideboard]"] + [f"{int(q)} {card}" for card, q in sideboard.items() if int(q) > 0]
    return "\n".join(lines) + "\n"


def forge_command(java: str, jar: str, deck_dir: str, deck_a: str, deck_b: str, games: int) -> list:
    """One `-d` with both decks: a second `-d` makes Forge play the first deck against itself."""
    return [java, "-Xmx1500m", "-Dfile.encoding=UTF-8", "-jar", jar, "sim",
            "-d", f"{deck_a}.dck", f"{deck_b}.dck", "-D", deck_dir, "-n", str(int(games)), *AI_FLAGS, "-q"]


@lru_cache(maxsize=2)
def ai_unplayable(home: str) -> frozenset:
    """Lower-case names of the cards Forge's own files mark 'AI:RemoveDeck:All': its AI
    never plays them, or plays them badly (Mishra's Bauble, Scapeshift, Goblin Bombardment)."""
    names = set()
    for path in glob.glob(os.path.join(home, "res", "cardsfolder", "*.zip")):
        try:
            with zipfile.ZipFile(path) as z:
                for entry in z.namelist():
                    text = z.read(entry).decode("utf-8", "replace") if entry.endswith(".txt") else ""
                    if "AI:RemoveDeck:All" in text:
                        found = re.search(r"^Name:(.+?)\s*$", text, re.M)
                        if found:
                            names.add(found.group(1).lower())
        except (OSError, zipfile.BadZipFile):
            continue
    return frozenset(names)


def dead_cards(main: dict, unplayable) -> dict:
    """{card: copies} of a deck that the AI cannot use."""
    return {c: q for c, q in main.items() if c.split(" // ")[0].lower() in unplayable}


def parse_games(text: str) -> list:
    """[(starter, winner)] per game: 1 or 2 for the first / second listed deck, None
    when unknown. The first game's starter is a coin flip Forge does not print in
    quiet mode; after that the previous game's loser starts."""
    games, previous = [], None
    for m in _RESULT.finditer(text or ""):
        winner = int(m.group(1)) if m.group(1) else None
        games.append(({1: 2, 2: 1}.get(previous), winner))
        previous = winner
    return games


def parse_unsupported(text: str) -> list:
    return sorted(set(_UNSUPPORTED.findall(text or "")))


def summarize(games: list) -> dict:
    """Totals from the first deck's side; draws are left out of the rate. The play / draw
    split is given when both sides have MIN_PER_SIDE games."""
    decided = [(s, w) for s, w in games if w]
    wins = sum(1 for _s, w in decided if w == 1)
    out = {"games": len(games), "a_wins": wins, "b_wins": len(decided) - wins,
           "draws": len(games) - len(decided), "play_pct": None, "draw_pct": None,
           "a_win_pct": round(100.0 * wins / len(decided), 1) if decided else None}
    sides = [[w for s, w in decided if s == side] for side in (1, 2)]     # first deck on the play, on the draw
    if min(map(len, sides)) >= MIN_PER_SIDE:
        out["play_pct"], out["draw_pct"] = (round(100.0 * rows.count(1) / len(rows), 1) for rows in sides)
    return out


def find_forge(env=None, config_path: str | None = None) -> dict | None:
    """{'home', 'jar', 'java'}, or None when Forge or a Java to run it is missing."""
    env = os.environ if env is None else env
    cfg = configparser.ConfigParser()
    cfg.read(config_path or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config.ini"))
    home = env.get("FORGE_HOME") or cfg.get("forge", "home", fallback="")
    jars = sorted(glob.glob(os.path.join(home, JAR_GLOB))) if home else []
    if not jars:
        return None
    java = env.get("FORGE_JAVA") or cfg.get("forge", "java", fallback="") or shutil.which("java")
    return {"home": home, "jar": jars[-1], "java": java} if java else None


def default_jobs() -> int:
    return max(1, min(6, (os.cpu_count() or 2) // 2 - 1))


def _run_forge(cmd: list, cwd: str, timeout: float, stop: threading.Event) -> str:
    """Run one Forge process; kill it when `stop` is set or the time is up."""
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    p = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace", creationflags=flags)
    end = time.monotonic() + timeout
    while True:
        try:
            return p.communicate(timeout=1)[0] or ""
        except subprocess.TimeoutExpired:
            if stop.is_set() or time.monotonic() > end:
                p.kill()
                return p.communicate()[0] or ""          # the games it finished still count


def run_matchup(main_a: dict, main_b: dict, games: int = 100, forge: dict | None = None, jobs: int | None = None,
                stop: threading.Event | None = None, runner=_run_forge, timeout_per_game: float = 45.0) -> dict:
    """Play `games` games between two main decks; see `summarize` for the result, plus
    'unsupported' (cards Forge dropped) and 'elapsed_sec'."""
    forge = forge or find_forge()
    if not forge:
        raise RuntimeError("Forge is not installed: set [forge] home and java in config.ini.")
    stop = stop or threading.Event()
    jobs = jobs or default_jobs()
    each = min(CHUNK, max(10, -(-games // jobs)))        # spread a short run over the processes too
    sizes = [each] * (games // each) + ([games % each] if games % each else [])
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="forge_decks_") as tmp:
        for name, main in zip(_NAME_BY_SLOT, (main_a, main_b)):
            with open(os.path.join(tmp, f"{name}.dck"), "w", encoding="utf-8") as f:
                f.write(to_forge_deck(name, main))
        cmds = [(forge_command(forge["java"], forge["jar"], tmp, *_NAME_BY_SLOT, n), n) for n in sizes]
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            texts = list(pool.map(
                lambda c: "" if stop.is_set() else runner(c[0], forge["home"], 60 + timeout_per_game * c[1], stop), cmds))
    out = summarize([g for t in texts for g in parse_games(t)])
    out["unsupported"] = sorted({c for t in texts for c in parse_unsupported(t)})
    out["elapsed_sec"] = round(time.monotonic() - began, 1)
    unplayable = ai_unplayable(forge["home"])
    out["dead_a"], out["dead_b"] = dead_cards(main_a, unplayable), dead_cards(main_b, unplayable)
    if not out["games"] and not stop.is_set():
        tail = next((t for t in texts if t.strip()), "").strip().splitlines()[-1:] or ["no output"]
        raise RuntimeError(f"Forge finished no games. Last line: {tail[0][:200]}")
    return out


def newest_list(conn, archetype: str, fmt: str) -> dict | None:
    """The most recent tournament main deck of an archetype: {'main', 'event', 'date'}.
    Stored names with a broken accent (U+FFFD) are matched to the clean spelling."""
    from analysis.archetypes import normalize
    names = {archetype, normalize(archetype) or archetype}
    row = conn.execute(
        f"SELECT d.id, e.name, e.date FROM decks d JOIN events e ON e.id = d.event_id "
        f"WHERE d.archetype IN ({','.join('?' * len(names))}) AND lower(e.format) = ? AND e.date LIKE '20__-__-__' "
        f"AND (SELECT SUM(quantity) FROM deck_cards WHERE deck_id = d.id AND is_sideboard = 0) >= 60 "
        f"ORDER BY e.date DESC, d.placement LIMIT 1", (*names, fmt.lower())).fetchone()
    if row is None:
        return None
    main = {}
    for name, qty in conn.execute("SELECT c.name, dc.quantity FROM deck_cards dc JOIN cards c ON c.id = dc.card_id "
                                  "WHERE dc.deck_id = ? AND dc.is_sideboard = 0", (row[0],)).fetchall():
        if "\ufffd" in name:
            clean = conn.execute("SELECT name FROM cards WHERE name LIKE ? AND instr(name, ?) = 0 LIMIT 1",
                                 (name.replace("\ufffd", "_"), "\ufffd")).fetchone()
            name = clean[0] if clean else name
        main[name] = main.get(name, 0) + qty
    return {"main": main, "event": row[1], "date": row[2]}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Forge AI-vs-AI games between two archetypes' newest lists")
    ap.add_argument("format"); ap.add_argument("deck_a"); ap.add_argument("deck_b")
    ap.add_argument("-n", "--games", type=int, default=100)
    a = ap.parse_args(argv)
    from db.database import get_connection
    lists = []
    with get_connection() as conn:
        for name in (a.deck_a, a.deck_b):
            found = newest_list(conn, name, a.format)
            if not found:
                print(f"No {a.format} list of {name} on file."); return 1
            print(f"{name}: {found['event']}, {found['date']}".encode("ascii", "replace").decode())
            lists.append(found["main"])
    r = run_matchup(*lists, games=a.games)
    print({k: v for k, v in r.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
