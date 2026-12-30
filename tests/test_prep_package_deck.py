"""The printable prep package must not print another deck's 75 or plans."""
from gui.tabs.event_optimizer import _build_prep_html, deck_matches

BOROS = {"id": 1, "name": "Boros Energy", "format": "modern", "archetype": "Boros Energy",
         "mainboard": {"Ocelot Pride": 4}, "sideboard": {"Blood Moon": 2}}


def _pkg(deck, other=None):
    m = {"archetype": "Azorius Momo", "count": 6, "exp_rounds": 1.1, "g1_wr": 0.54, "frac": 0.19,
         "wr_n": 300, "n_since_ban": 300}
    return {"result": {"my_archetype": "Mono Green Landfall", "players": 33, "weighted_wr": 0.523,
                       "grade": "B", "grade_label": "ok", "top_prob": 0.3, "recs": [],
                       "struct": {"rounds": 6, "top_cut": 8}, "matchups": [m]},
            "sb_plans": [], "personal": {}, "deck": deck, "other_deck": other,
            "fmt": "standard", "tf_label": "2 weeks"}


def test_deck_matches_needs_format_and_archetype():
    assert deck_matches(BOROS, "Boros Energy", "Modern")
    assert not deck_matches(BOROS, "Mono Green Landfall", "standard")
    assert not deck_matches(BOROS, "Boros Energy", "standard")
    assert not deck_matches(None, "Boros Energy", "modern")


def test_other_decks_list_is_left_out_and_said_so():
    html = _build_prep_html(_pkg(None, other=BOROS))
    assert "Ocelot Pride" not in html and "NO PLAN" not in html and "Missing SB Plans" not in html
    assert "not a Standard Mono Green Landfall list" in html
    assert "no deck selected" in html


def test_matching_deck_prints_its_list_and_flags_missing_plans():
    mine = {**BOROS, "format": "standard", "archetype": "Mono Green Landfall",
            "mainboard": {"Forest": 20}}
    html = _build_prep_html(_pkg(mine))
    assert "20 Forest" in html and "NO PLAN" in html and "Missing SB Plans" in html


def test_page_says_when_numbers_are_not_from_the_chosen_window():
    pkg = _pkg(None)
    pkg["result"]["matchups"][0]["wr_source"] = "real_all"
    html = _build_prep_html(pkg)
    assert "1 of 1 matchup numbers use results from all dates on file" in html
    assert "all dates on file" not in _build_prep_html(_pkg(None))


def test_pooled_vs_paper_note_names_decks_that_differ():
    from gui.tabs.event_optimizer import pooled_vs_paper_note
    st = [{"archetype": "Azorius Momo", "meta_share": 0.113}, {"archetype": "Dimir Midrange", "meta_share": 0.09}]
    venue = {"paper": {"azorius momo": 0.036, "dimir midrange": 0.10}, "paper_lists": 196}
    note = pooled_vs_paper_note(st, venue)
    assert "Azorius Momo 3.6% paper vs 11.3% here" in note and "Dimir Midrange" not in note
    assert "(196)" in note
    assert pooled_vs_paper_note(st[1:], venue) == ""
