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
