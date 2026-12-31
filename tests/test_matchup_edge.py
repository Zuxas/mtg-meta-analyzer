"""A pairing is only called favoured when its range clears 50%."""
from analysis.tournament import matchup_edge


def test_edge_needs_the_range_to_clear_fifty():
    assert matchup_edge(0.52, 1157) == ""       # 49-55%
    assert matchup_edge(0.56, 858) == "ahead"
    assert matchup_edge(0.44, 858) == "behind"
    assert matchup_edge(0.61, 21) == ""         # big number, few matches
    assert matchup_edge(0.70, 0) == ""


def test_verdict_separates_close_from_unclear():
    from analysis.tournament import matchup_verdict
    assert matchup_verdict(0.52, 1157) == "Close"      # 49-55%: really near even
    assert matchup_verdict(0.61, 21) == "No clear edge"     # could be lopsided, could be even
    assert matchup_verdict(0.47, 458) == "No clear disadvantage"   # 42-52%: not shown to be better
    assert matchup_verdict(0.50, 60) == "Unclear"           # wide, and centred on 50%
    assert matchup_verdict(0.29, 7) == "Too few matches"
    assert matchup_verdict(0.56, 858) == "Favored"
    assert matchup_verdict(0.44, 858) == "Unfavored"
    assert matchup_verdict(0.5, 0) == "No data"
