"""How the field moved across a ban."""
from analysis.tournament import share_shift


def test_delta_in_points_and_new_decks():
    now = [{"archetype": "Boros Energy", "meta_share": 0.112},
           {"archetype": "Brand New Deck", "meta_share": 0.03},
           {"archetype": "Eldrazi Tron", "meta_share": 0.091}]
    before = [{"archetype": "boros energy", "meta_share": 0.091},
              {"archetype": "Eldrazi Tron", "meta_share": 0.091},
              {"archetype": "Broodscale Combo", "meta_share": 0.051}]
    out = share_shift(now, before)
    assert out == {"boros energy": 2.1, "brand new deck": "new", "eldrazi tron": 0.0}
    assert "broodscale combo" not in out          # gone: nothing to prepare for


def test_empty_inputs():
    assert share_shift([], []) == {}
    assert share_shift(None, None) == {}


def test_gone_decks():
    from analysis.tournament import gone_decks
    now = [{"archetype": "Boros Energy"}, {"archetype": "Eldrazi Tron"}]
    before = [{"archetype": "boros energy"}, {"archetype": "Broodscale Combo"},
              {"archetype": ""}]
    assert gone_decks(now, before) == ["broodscale combo"]
    assert gone_decks(None, None) == []


def test_venue_shares_and_gap_text():
    from analysis.tournament import venue_shares, venue_gap_text
    paper = [{"archetype": "Boros Energy", "appearances": 37}, {"archetype": "Rakdos Delirium", "appearances": 19},
             {"archetype": "Other", "appearances": 324}]
    online = [{"archetype": "boros energy", "appearances": 101}, {"archetype": "Rakdos Delirium", "appearances": 9},
              {"archetype": "Other", "appearances": 784}]
    v = venue_shares(paper, online)
    assert (v["paper_lists"], v["online_lists"]) == (380, 894)
    assert round(v["paper"]["boros energy"] * 100, 1) == 9.7
    assert round(v["online"]["boros energy"] * 100, 1) == 11.3
    assert venue_gap_text("Boros Energy", v) == ""              # 1.6 points apart
    assert venue_gap_text("Rakdos Delirium", v) == "paper 5.0"  # 5.0 vs 1.0
    assert venue_gap_text("Nobody Plays This", v) == ""
    assert venue_gap_text("Boros Energy", {}) == ""
    assert venue_shares([], None) == {"paper": {}, "online": {}, "paper_lists": 0, "online_lists": 0}
