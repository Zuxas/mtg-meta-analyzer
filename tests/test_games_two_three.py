"""Games 2-3: his recorded split, and the estimate from a saved plan's label."""
import pytest

from analysis.match_math import even_game_rate, match_winrate, plan_games_23
from db.match_log import game_split, game_split_text


def test_even_game_rate_inverts_the_match_formula():
    assert even_game_rate(0.5) == pytest.approx(0.5) and even_game_rate(0.0) == pytest.approx(0, abs=1e-6)
    for p in (0.35, 0.52, 0.7):
        assert even_game_rate(match_winrate(p, p)) == pytest.approx(p)


def test_plan_estimate_moves_only_by_the_label():
    base = even_game_rate(0.55)
    assert plan_games_23(0.55, "Medium") == plan_games_23(0.55, "") == plan_games_23(0.55, None) == pytest.approx(base)
    assert plan_games_23(0.55, "Easy") == pytest.approx(base + 0.05)
    assert plan_games_23(0.55, "Hard") == pytest.approx(base - 0.05)


def _m(*g):
    g = [*g, "", ""][:3]
    return dict(zip(("g1_result", "g2_result", "g3_result"), g))


def test_split_counts_only_recorded_best_of_threes():
    s = game_split([_m("win", "win"), _m("win", "loss", "loss"), _m("loss", "loss"), _m("win"), _m("", "win", "win"),
                    _m("loss", "win")])         # last: game 3 is missing
    assert s == {"g1": (2, 1), "late": (1, 3)}


def test_split_wording():
    assert game_split_text({"g1": (10, 9), "late": (9, 10)}) == ""
    t = game_split_text({"g1": (223, 177), "late": (285, 305)})
    assert t == "Game 1: 56% (223-177).  Games 2-3: 48% (285-305): worse after sideboarding, more than chance usually makes."
    assert "better after sideboarding, but within normal swings" in game_split_text({"g1": (16, 16), "late": (29, 20)})
    assert "about the same" in game_split_text({"g1": (15, 15), "late": (20, 20)})


def test_labels_come_from_complete_plans_only():
    from gui.tabs.event_optimizer import plan_labels
    deck = {"id": 3, "name": "Esper Blink", "format": "modern", "archetype": "Esper Blink"}
    plans = [{"opponent_archetype": "Affinity", "play_in": ["A"], "play_out": ["B"], "difficulty": "Hard"},
             {"opponent_archetype": "Boros Energy", "play_in": ["A", "A"], "play_out": [], "difficulty": "Easy"}]
    assert plan_labels(deck, "Esper Blink", "modern", plans) == {"izzet affinity": "Hard"}
    assert plan_labels(deck, "Boros Energy", "modern", plans) == {} and plan_labels(None, "x", "modern", plans) == {}
