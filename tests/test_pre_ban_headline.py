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


def test_field_lines_are_head_counts_out_of_the_players():
    from gui.tabs.event_optimizer import field_lines
    rows = [{"archetype": "Boros Energy", "appearances": 50}, {"archetype": "Domain Zoo", "appearances": 30},
            {"archetype": "Rare Deck", "appearances": 1}]
    assert field_lines(rows, 32) == "Boros Energy x20\nDomain Zoo x12\nRare Deck x1"
    assert field_lines([], 32) == "" and field_lines(None, 32) == ""


def test_sideboard_bullets_are_reworded_on_pre_ban_evidence():
    from gui.tabs.event_optimizer import history_recs
    recs = ["Don't over-board vs Eldrazi Tron - already favored at 54% over 740 matches",
            "Sideboard heavily for Izzet Affinity (~0.7 expected rounds, 41% WR)",
            "Field looks balanced - focus on clean execution and game-1 win rate."]
    assert history_recs(recs, False) == recs
    out = history_recs(recs, True)
    assert out[0] == "Don't over-board vs Eldrazi Tron - favored in pre-ban results at 54% over 740 matches"
    assert out[1].endswith("41% WR) in pre-ban results") and out[2] == recs[2]
    assert history_recs(None, True) == []
