"""Which cards does Forge's AI hold and never play?

Plays games with Forge's full log and compares how often each main-deck card was cast
(or played as a land) with how often it should have been drawn. A card near 0% is dead
in the AI's hands, so the deck is really playing with fewer cards.

    python -m scripts.forge_card_audit modern "Izzet Prowess" "Boros Energy" -n 40

"Should have been drawn" counts the opening seven plus one card per own turn; extra
card draw is not counted, so a deck full of cantrips can read above 100%.
"""
import argparse
import re
import subprocess
import tempfile
from collections import Counter

_WHO = r"Ai\((\d)\)-\S+"


def card_usage(text: str, main: dict, slot: int) -> list:
    """[(card, copies, times played, expected draws, % played)], worst first."""
    played, seen, games = Counter(), 0.0, 0
    for game in re.split(r"Game Result: ", text)[:-1]:
        games += 1
        turns = len(re.findall(rf"^Turn: Turn \d+ \(Ai\({slot}\)", game, re.M))
        seen += 7 + turns
    for who, card in re.findall(rf"^Add To Stack: {_WHO} cast (.+?)(?: \(\d+\))?(?: targeting .*| with .*|\.)?$", text, re.M):
        if int(who) == slot:
            played[card.strip()] += 1
    for who, card in re.findall(rf"^Land: {_WHO} played (.+?) \(\d+\)", text, re.M):
        if int(who) == slot:
            played[card.strip()] += 1
    size = sum(main.values()) or 60
    rows = []
    for card, copies in main.items():
        faces = {card, *card.split(" // ")}
        n = sum(played[f] for f in faces)
        expect = seen * copies / size
        rows.append((card, copies, n, round(expect, 1), round(100 * n / expect) if expect else None))
    return sorted(rows, key=lambda r: (r[4] is None, r[4]))


def full_log(main_a: dict, main_b: dict, games: int) -> str:
    from analysis.forge_runner import _NAME_BY_SLOT, find_forge, forge_command, to_forge_deck
    forge = find_forge()
    if not forge:
        raise SystemExit("Forge is not installed: set [forge] home and java in config.ini.")
    with tempfile.TemporaryDirectory(prefix="forge_audit_") as tmp:
        for name, main in zip(_NAME_BY_SLOT, (main_a, main_b)):
            with open(f"{tmp}/{name}.dck", "w", encoding="utf-8") as f:
                f.write(to_forge_deck(name, main))
        cmd = forge_command(forge["java"], forge["jar"], tmp, *_NAME_BY_SLOT, games)[:-1]      # without -q
        return subprocess.run(cmd, cwd=forge["home"], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=60 + 60 * games).stdout


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("format"); ap.add_argument("deck"); ap.add_argument("opponent")
    ap.add_argument("-n", "--games", type=int, default=40)
    ap.add_argument("--save", help="also write the raw log here")
    a = ap.parse_args(argv)
    from analysis.forge_runner import newest_list
    from db.database import get_connection
    with get_connection() as conn:
        lists = [newest_list(conn, d, a.format) for d in (a.deck, a.opponent)]
    if not all(lists):
        raise SystemExit("No list on file for one of the decks.")
    text = full_log(lists[0]["main"], lists[1]["main"], a.games)
    if a.save:
        with open(a.save, "w", encoding="utf-8") as f:
            f.write(text)
    for slot, name, li in ((1, a.deck, lists[0]), (2, a.opponent, lists[1])):
        print(f"== {name}")
        for card, copies, n, expect, pct in card_usage(text, li["main"], slot):
            print(f"  {pct if pct is not None else '-':>4}%  {copies}x {card}  ({n} played, about {expect:.0f} drawn)"
                  .encode("ascii", "replace").decode())


if __name__ == "__main__":
    main()
