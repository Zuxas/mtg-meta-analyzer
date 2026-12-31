"""Forge driver: deck text, command line, result counting, and the half-and-half run."""
from types import SimpleNamespace

from analysis import forge_runner as F

OUT_A_FIRST = """
Game Result: Game 1 ended in 5123 ms. Ai(1)-Alpha has won!
Game Result: Game 2 ended in 4877 ms. Ai(2)-Beta has won!
Game Result: Game 3 ended in a Draw! Took 60000 ms.
"""


def test_deck_text():
    text = F.to_forge_deck("Alpha", {"Mountain": 20, "Shock": 4, "Nothing": 0}, {"Abrade": 2})
    assert text == "[metadata]\nName=Alpha\n[Main]\n20 Mountain\n4 Shock\n[Sideboard]\n2 Abrade\n"
    assert "[Sideboard]" not in F.to_forge_deck("Alpha", {"Mountain": 60})


def test_command_uses_one_deck_flag():
    cmd = F.forge_command("java", "forge.jar", "D:/decks", "Alpha", "Beta", 10)
    assert cmd.count("-d") == 1 and cmd[cmd.index("-d") + 1:cmd.index("-d") + 3] == ["Alpha.dck", "Beta.dck"]
    assert cmd[cmd.index("-n") + 1] == "10" and "-q" in cmd and "sim" in cmd


def test_parse_counts_each_side_and_flags_what_it_cannot_place():
    got = F.parse_sim_output(OUT_A_FIRST, "Alpha", "Beta")
    assert got == {"a_wins": 1, "b_wins": 1, "draws": 1, "unknown": 0, "games": 3}
    odd = F.parse_sim_output("Game Result: Game 1 ended in 9 ms. Ai(1)-Gamma has won!", "Alpha", "Beta")
    assert odd["unknown"] == 1 and odd["a_wins"] == 0
    assert F.parse_sim_output("", "Alpha", "Beta")["games"] == 0 and F.parse_sim_output(None, "A", "B")["games"] == 0


def test_find_forge(tmp_path):
    assert F.find_forge({}) is None and F.find_forge({"FORGE_HOME": str(tmp_path)}) is None
    jar = tmp_path / "forge-gui-desktop-2.0.16-jar-with-dependencies.jar"
    jar.write_text("x")
    got = F.find_forge({"FORGE_HOME": str(tmp_path), "FORGE_JAVA": "C:/j/java.exe"})
    assert got == {"home": str(tmp_path), "jar": str(jar), "java": "C:/j/java.exe"}


def test_run_matchup_plays_half_with_each_deck_first():
    calls = []

    def runner(cmd, **kw):
        calls.append(cmd)
        first = cmd[cmd.index("-d") + 1][:-4]
        return SimpleNamespace(stdout=f"Game Result: Game 1 ended in 1 ms. Ai(1)-{first} has won!\n" * int(cmd[cmd.index("-n") + 1]),
                               stderr="")
    forge = {"home": ".", "jar": "f.jar", "java": "java"}
    got = F.run_matchup(("Alpha", {"Mountain": 60}, {}), ("Beta", {"Island": 60}, {}), games=5, forge=forge, runner=runner)
    assert [c[c.index("-d") + 1] for c in calls] == ["Alpha.dck", "Beta.dck"]
    assert [c[c.index("-n") + 1] for c in calls] == ["3", "2"]
    assert got["a_wins"] == 3 and got["b_wins"] == 2 and got["games"] == 5 and got["a_win_pct"] == 60.0


def test_run_matchup_without_forge_says_so(monkeypatch):
    import pytest
    monkeypatch.delenv("FORGE_HOME", raising=False)
    with pytest.raises(RuntimeError, match="not installed"):
        F.run_matchup(("A", {}, {}), ("B", {}, {}), games=2)
