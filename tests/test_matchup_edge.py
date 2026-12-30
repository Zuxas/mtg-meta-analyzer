"""A pairing is only called favoured when its range clears 50%."""
from analysis.tournament import matchup_edge


def test_edge_needs_the_range_to_clear_fifty():
    assert matchup_edge(0.52, 1157) == ""       # 49-55%
    assert matchup_edge(0.56, 858) == "ahead"
    assert matchup_edge(0.44, 858) == "behind"
    assert matchup_edge(0.61, 21) == ""         # big number, few matches
    assert matchup_edge(0.70, 0) == ""
