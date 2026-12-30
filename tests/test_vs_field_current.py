"""My Deck vs Field: decks that left the field can be filtered out."""
from gui.tabs.search import field_share_map, current_field_rows


def test_only_decks_in_the_current_field_are_kept():
    share = field_share_map([{"archetype": "Boros Energy", "meta_share": 0.11},
                             {"archetype": "Eldrazi Tron", "meta_share": 0.09}])
    rows = [{"opponent": "Boros Energy"}, {"opponent": "Broodscale Combo"}, {"opponent": "eldrazi tron"}]
    for m in rows:
        m["field_share"] = share.get(m["opponent"].lower())
    assert [m["opponent"] for m in current_field_rows(rows, True)] == ["Boros Energy", "eldrazi tron"]
    assert len(current_field_rows(rows, False)) == 3
