"""No grade and no top-cut chance while the evidence is mostly pre-ban (Event Optimizer)."""
from gui.tabs.event_optimizer import pre_ban_headline

BAN = {"date": "2026-11-30", "name": "Basking Broodscale, Malevolent Rumble banned"}


def test_mostly_pre_ban_evidence_gets_a_headline():
    assert pre_ban_headline(BAN, 7, 7612) == "7 of 7,612 matches are since the 2026-11-30 ban"


def test_no_headline_when_post_ban_results_are_at_least_half_or_there_is_no_ban():
    assert pre_ban_headline(BAN, 500, 1000) == ""
    assert pre_ban_headline(BAN, 900, 1000) == ""
    assert pre_ban_headline(None, 7, 7612) == ""
    assert pre_ban_headline(BAN, 0, 0) == ""
