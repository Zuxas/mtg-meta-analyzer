"""Forge calibration and card audit: pure parts, with literal data."""
from scripts.forge_calibration import pick_pairs, summary
from scripts.forge_card_audit import card_usage


def test_pick_pairs():
    e = lambda w, n: {"win_rate": w, "total": n}
    real = {"A": {"A": e(.5, 999), "B": e(.6, 500), "C": e(.4, 300), "Gone": e(.5, 900)}, "B": {"A": e(.4, 500), "C": e(.55, 200)}}
    now = {"A", "B", "C"}
    assert pick_pairs(real, now, 5) == [("A", "B", 60.0, 500), ("A", "C", 40.0, 300), ("B", "C", 55.0, 200)]
    assert pick_pairs(real, now, 5, per_deck=1) == [("A", "B", 60.0, 500)] and len(pick_pairs(real, now, 2)) == 2


def test_summary():
    rows = [{"a": "A", "b": "B", "forge": 80, "real": 50.0, "role_a": "Aggro", "role_b": "Combo"},
            {"a": "A", "b": "C", "forge": 60, "real": 55, "role_a": "Aggro", "role_b": "Aggro"},
            {"a": "C", "b": "B", "forge": 40, "real": 45, "role_a": "Aggro", "role_b": "Combo"}]
    s = summary(rows)
    assert s["mean_abs_gap"] == 13.3 and s["always_50_gap"] == 3.3 and s["same_side"] == 2
    assert s["by_role"] == {"Aggro / Aggro": (5, 1), "Aggro / Combo": (17.5, 2)}
    assert s["bias"]["A"] == (17.5, 2) and s["bias"]["B"] == (-12.5, 2)


LOG = """Turn: Turn 1 (Ai(1)-DeckA)
Land: Ai(1)-DeckA played Mountain (12)
Add To Stack: Ai(1)-DeckA cast Shock targeting [Ai(2)-DeckB]
Turn: Turn 2 (Ai(2)-DeckB)
Add To Stack: Ai(2)-DeckB cast Shock targeting [Bear (9)]
Add To Stack: Ai(1)-DeckA triggered Mountain
Turn: Turn 3 (Ai(1)-DeckA)
Add To Stack: Ai(1)-DeckA cast Front, the Card
Game Result: Game 1 ended in 5 ms. Ai(1)-DeckA has won!
"""


def test_card_usage():
    rows = card_usage(LOG, {"Mountain": 30, "Shock": 20, "Front, the Card // Back": 5, "Never": 5}, 1)
    assert [r[0] for r in rows][0] == "Never" and rows[0][2] == 0 and rows[0][4] == 0
    by = {r[0]: r for r in rows}
    assert by["Mountain"][2] == 1 and by["Shock"][2] == 1 and by["Front, the Card // Back"][2] == 1
    assert by["Mountain"][3] == 4.5                      # 7 + 2 own turns = 9 cards, half of them Mountain
