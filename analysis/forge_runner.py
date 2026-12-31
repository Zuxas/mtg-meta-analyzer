"""Drive Forge (github.com/Card-Forge/forge) to play AI-vs-AI games of Magic.

Forge is a full rules engine with an AI pilot. Its `sim` mode runs games without
the GUI:  java -jar forge-gui-desktop-<ver>-jar-with-dependencies.jar sim
          -d a.dck b.dck -D <deck dir> -n <games> -q
This module writes decks in Forge's format, builds that command, runs it and
counts the results. Forge is NOT bundled: point FORGE_HOME at an unpacked Forge
(and FORGE_JAVA at a Java 17+ `java`, or put one in FORGE_HOME/jre/bin).

What a Forge number is: rules-correct games played by Forge's AI. The AI is fair
with aggro and midrange decks and poor with control and combo, and the best public
calibration is still 11-18 points from real results. Show it as a second opinion
beside mtg-sim and real matches, never as the matchup's win rate.

UNVERIFIED (2026-12-30): `parse_sim_output` is written from Forge's source format
("Game Result: Game N ended in M ms. <player> has won!"), not from output seen on
this machine. Re-check it against real output the first time Forge runs here.
"""
import glob
import os
import re
import shutil
import subprocess
import tempfile

JAR_GLOB = "forge-gui-desktop-*-jar-with-dependencies.jar"
_WON = re.compile(r"Game Result: Game \d+ ended in \d+ ms\. (.+?) has won!", re.I)
_DRAW = re.compile(r"Game Result: Game \d+ ended in a draw", re.I)


def to_forge_deck(name: str, mainboard: dict, sideboard: dict | None = None) -> str:
    """Forge .dck text. `name` must equal the file's stem: `sim -d` matches on it."""
    lines = ["[metadata]", f"Name={name}", "[Main]"]
    lines += [f"{int(q)} {card}" for card, q in mainboard.items() if int(q) > 0]
    if sideboard:
        lines += ["[Sideboard]"] + [f"{int(q)} {card}" for card, q in sideboard.items() if int(q) > 0]
    return "\n".join(lines) + "\n"


def forge_command(java: str, jar: str, deck_dir: str, deck_a: str, deck_b: str, games: int) -> list:
    """One `-d` with both decks: a second `-d` makes Forge play the first deck against itself."""
    return [java, "-Xmx2g", "-jar", jar, "sim", "-d", f"{deck_a}.dck", f"{deck_b}.dck",
            "-D", deck_dir, "-n", str(int(games)), "-q"]


def parse_sim_output(text: str, deck_a: str, deck_b: str) -> dict:
    """Count wins per deck from `sim -q` output. A winner line that names neither
    deck is counted as `unknown`, so a format change shows up instead of hiding."""
    out = {"a_wins": 0, "b_wins": 0, "draws": len(_DRAW.findall(text or "")), "unknown": 0}
    for who in _WON.findall(text or ""):
        a, b = deck_a.lower() in who.lower(), deck_b.lower() in who.lower()
        out["a_wins" if a and not b else "b_wins" if b and not a else "unknown"] += 1
    out["games"] = out["a_wins"] + out["b_wins"] + out["draws"] + out["unknown"]
    return out


def find_forge(env=None) -> dict | None:
    """{'home', 'jar', 'java'} for the Forge named by FORGE_HOME, or None when it
    (or a Java to run it) is not there: the caller says 'Forge is not installed'."""
    env = os.environ if env is None else env
    home = env.get("FORGE_HOME") or ""
    jars = sorted(glob.glob(os.path.join(home, JAR_GLOB))) if home else []
    if not jars:
        return None
    exe = "java.exe" if os.name == "nt" else "java"
    bundled = os.path.join(home, "jre", "bin", exe)
    java = env.get("FORGE_JAVA") or (bundled if os.path.isfile(bundled) else shutil.which("java"))
    return {"home": home, "jar": jars[-1], "java": java} if java else None


def run_matchup(deck_a: tuple, deck_b: tuple, games: int = 100, forge: dict | None = None,
                timeout_per_game: float = 60.0, runner=subprocess.run) -> dict:
    """Play `games` games between two decks, each a (name, mainboard, sideboard).
    Forge's AI always puts the first-listed deck on the play, so half the games are
    run with each deck listed first. Returns the summed counts, from deck_a's side,
    plus 'a_win_pct' (None when nothing was decided)."""
    forge = forge or find_forge()
    if not forge:
        raise RuntimeError("Forge is not installed: set FORGE_HOME to an unpacked Forge.")
    total = {"a_wins": 0, "b_wins": 0, "draws": 0, "unknown": 0, "games": 0}
    with tempfile.TemporaryDirectory(prefix="forge_decks_") as tmp:
        for name, main, side in (deck_a, deck_b):
            with open(os.path.join(tmp, f"{name}.dck"), "w", encoding="utf-8") as f:
                f.write(to_forge_deck(name, main, side))
        first = games - games // 2
        for n, (x, y) in ((first, (deck_a[0], deck_b[0])), (games // 2, (deck_b[0], deck_a[0]))):
            if n <= 0:
                continue
            done = runner(forge_command(forge["java"], forge["jar"], tmp, x, y, n), cwd=forge["home"],
                          capture_output=True, text=True, timeout=timeout_per_game * n)
            part = parse_sim_output((done.stdout or "") + (done.stderr or ""), deck_a[0], deck_b[0])
            for k in total:
                total[k] += part[k]
    decided = total["a_wins"] + total["b_wins"]
    total["a_win_pct"] = round(100.0 * total["a_wins"] / decided, 1) if decided else None
    return total
