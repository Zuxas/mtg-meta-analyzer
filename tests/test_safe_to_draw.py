"""Safe to draw means drawing out still makes the cut, not merely 'not dead yet'."""
from analysis.tournament import standing_analysis, id_recommendation


def test_round_one_is_not_safe_to_draw():
    s = standing_analysis(0, 0, 0, 32)          # 5 rounds, 12 points to cut
    assert s["status"] == "DRAW KEEPS YOU ALIVE" and not s["safe_to_draw"]
    assert "ID is correct" not in str(id_recommendation(0, 0, 0, 0, 0, 0, 32))


def test_four_and_zero_can_draw_in():
    s = standing_analysis(4, 0, 0, 32)          # 12 already: a draw locks 13
    assert s["status"] == "SAFE TO DRAW" and s["safe_to_draw"]


def test_three_and_one_must_win_the_last_round():
    assert standing_analysis(3, 1, 0, 32)["status"] == "MUST WIN"
