"""Forge driver. The OUT text is real output of Forge 2.0.16 (`sim -q`), shortened."""
import sqlite3
import threading

import pytest

from analysis import forge_runner as F

OUT = """Read cards: 34495 archived files in 0 ms (25 parts) using thread pool
An unsupported card was requested: "Totally Fake Card" from "null". 
Game Outcome: Turn 25
Game Outcome: Ai(1)-DeckA has won because all opponents have lost
Match Result: Ai(1)-DeckA: 1 Ai(2)-DeckB: 1 

Game Result: Game 1 ended in 5838 ms. Ai(1)-DeckA has won!

Game Result: Game 2 ended in 3165 ms. Ai(1)-DeckA has won!

Game Result: Game 3 ended in 570 ms. Ai(2)-DeckB has won!
"""


def test_deck_text():
    text = F.to_forge_deck("Alpha", {"Mountain": 20, "Shock": 4, "Nothing": 0}, {"Abrade": 2})
    assert text == "[metadata]\nName=Alpha\n[Main]\n20 Mountain\n4 Shock\n[Sideboard]\n2 Abrade\n"
    assert "[Sideboard]" not in F.to_forge_deck("Alpha", {"Mountain": 60})


def test_command_uses_one_deck_flag():
    cmd = F.forge_command("java", "forge.jar", "D:/decks", "Alpha", "Beta", 10)
    assert cmd.count("-d") == 1 and cmd[cmd.index("-d") + 1:cmd.index("-d") + 3] == ["Alpha.dck", "Beta.dck"]
    assert cmd[cmd.index("-n") + 1] == "10" and "-q" in cmd and "sim" in cmd


def test_the_stronger_ai_is_switched_on():
    cmd = F.forge_command("java", "forge.jar", "D:/decks", "Alpha", "Beta", 10)
    assert cmd[cmd.index("-mc") + 1] == "on" and cmd[-1] == "-q"
    assert cmd[cmd.index("-a") + 1:cmd.index("-a") + 3] == ["Hardest", "Hardest"]          # one per deck


def test_dead_cards_come_from_forges_own_files(tmp_path):
    import zipfile
    folder = tmp_path / "res" / "cardsfolder"
    folder.mkdir(parents=True)
    with zipfile.ZipFile(folder / "x.zip", "w") as z:
        z.writestr("s/scapeshift.txt", "Name:Scapeshift\nManaCost:2 G G\nAI:RemoveDeck:All\n")
        z.writestr("s/shock.txt", "Name:Shock\nManaCost:R\n")
        z.writestr("r/random.txt", "Name:Other\nAI:RemoveDeck:Random\n")
    names = F.ai_unplayable(str(tmp_path))
    assert names == {"scapeshift"}
    assert F.dead_cards({"Scapeshift": 4, "Shock": 4, "Scapeshift // Back": 1}, names) == {"Scapeshift": 4, "Scapeshift // Back": 1}
    assert F.ai_unplayable(str(tmp_path / "nowhere")) == frozenset()


def test_games_and_who_started():
    # first starter unknown, then the previous loser starts
    assert F.parse_games(OUT) == [(None, 1), (2, 1), (2, 2)]
    after_draw = "Game Result: Game 1 ended in a Draw! Took 9 ms.\nGame Result: Game 2 ended in 9 ms. Ai(2)-DeckB has won!"
    assert F.parse_games(after_draw) == [(None, None), (None, 2)]
    assert F.parse_games("") == F.parse_games(None) == []
    assert F.parse_unsupported(OUT) == ["Totally Fake Card"] and F.parse_unsupported("") == []


def test_summary_headline_is_the_plain_rate():
    # 80% on the play (10 games), 50% on the draw (30 games), 23 of 40 won
    games = [(1, 1)] * 8 + [(1, 2)] * 2 + [(2, 1)] * 15 + [(2, 2)] * 15
    s = F.summarize(games)
    assert (s["a_wins"], s["b_wins"], s["a_win_pct"], s["play_pct"], s["draw_pct"]) == (23, 17, 57.5, 80.0, 50.0)
    few = F.summarize([(1, 1)] * 3 + [(2, 2)] * 3 + [(None, None)])
    assert few["a_win_pct"] == 50.0 and few["play_pct"] is None and few["draws"] == 1 and few["games"] == 7
    assert F.summarize([])["a_win_pct"] is None


def test_find_forge(tmp_path):
    none = str(tmp_path / "absent.ini")
    assert F.find_forge({}, none) is None and F.find_forge({"FORGE_HOME": str(tmp_path)}, none) is None
    jar = tmp_path / "forge-gui-desktop-2.0.16-jar-with-dependencies.jar"
    jar.write_text("x")
    want = {"home": str(tmp_path), "jar": str(jar), "java": "C:/j/java.exe"}
    assert F.find_forge({"FORGE_HOME": str(tmp_path), "FORGE_JAVA": "C:/j/java.exe"}, none) == want
    ini = tmp_path / "config.ini"
    ini.write_text(f"[forge]\nhome = {tmp_path}\njava = C:/j/java.exe\n")
    assert F.find_forge({}, str(ini)) == want


FORGE = {"home": ".", "jar": "f.jar", "java": "java"}


def test_run_matchup_splits_the_games_and_adds_them_up():
    sizes = []

    def runner(cmd, cwd, timeout, stop):
        n = int(cmd[cmd.index("-n") + 1])
        sizes.append(n)
        return "An unsupported card was requested: \"X\" from \"null\".\n" + \
            "Game Result: Game 1 ended in 1 ms. Ai(1)-DeckA has won!\n" * n
    got = F.run_matchup({"Mountain": 60}, {"Island": 60}, games=60, forge=FORGE, jobs=2, runner=runner)
    first = sorted(sizes); sizes.clear()
    F.run_matchup({"Mountain": 60}, {"Island": 60}, games=60, forge=FORGE, jobs=6, runner=runner)
    assert sizes == [10] * 6 and first == [10, 25, 25] and got["games"] == 60 and got["a_wins"] == 60 and got["unsupported"] == ["X"]


def test_stop_and_failures():
    stop = threading.Event(); stop.set()
    assert F.run_matchup({}, {}, games=50, forge=FORGE, stop=stop, runner=lambda *a: 1 / 0)["games"] == 0
    with pytest.raises(RuntimeError, match="no games.*boom"):
        F.run_matchup({}, {}, games=5, forge=FORGE, runner=lambda *a: "boom")


def test_without_forge_says_so(monkeypatch):
    monkeypatch.setattr(F, "find_forge", lambda: None)
    with pytest.raises(RuntimeError, match="not installed"):
        F.run_matchup({}, {}, games=2)


def test_newest_list_takes_the_latest_and_repairs_accents():
    c = sqlite3.connect(":memory:")
    c.executescript("""CREATE TABLE events (id INTEGER, name TEXT, date TEXT, format TEXT);
        CREATE TABLE decks (id INTEGER, event_id INTEGER, archetype TEXT, placement INTEGER);
        CREATE TABLE cards (id INTEGER, name TEXT);
        CREATE TABLE deck_cards (deck_id INTEGER, card_id INTEGER, quantity INTEGER, is_sideboard INTEGER);
        INSERT INTO events VALUES (1,'Old','2026-11-01','modern'),(2,'New','2026-12-20','modern'),(3,'Broken','2026-12-28','modern');
        INSERT INTO decks VALUES (10,1,'Test Deck',1),(20,2,'Test Deck',2),(30,3,'Test Deck',1);""")
    c.executemany("INSERT INTO cards VALUES (?,?)", [(1, "Swamp"), (2, "Troll of Khazad-d\ufffdm"), (3, "Troll of Khazad-d\u00fbm")])
    c.executemany("INSERT INTO deck_cards VALUES (?,?,?,?)", [(10, 1, 60, 0), (20, 1, 56, 0), (20, 2, 4, 0), (20, 1, 15, 1), (30, 1, 12, 0)])
    got = F.newest_list(c, "Test Deck", "Modern")
    assert got["event"] == "New" and got["main"] == {"Swamp": 56, "Troll of Khazad-d\u00fbm": 4}   # 12-card list skipped
    assert F.newest_list(c, "Nothing", "modern") is None
