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
    assert "20 Forest" in html and "NO PLAN" in html and "Missing or unfinished SB plans" in html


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


def test_plan_is_found_by_normalised_name_and_printed_whole():
    """A plan saved against "Affinity" is the plan for "Izzet Affinity" (as the Prep Checklist
    reads it); the cell prints every card with copies summed, and the draw plan when it differs."""
    mine = {**BOROS, "format": "standard", "archetype": "Mono Green Landfall", "mainboard": {"Forest": 20}}
    pkg = _pkg(mine)
    pkg["result"]["matchups"] = [
        {"archetype": "Izzet Affinity", "count": 3, "exp_rounds": 0.9, "g1_wr": 0.43, "frac": 0.2, "wr_n": 380},
        {"archetype": "Rakdos Delirium", "count": 1, "exp_rounds": 0.3, "g1_wr": 0.29, "frac": 0.1, "wr_n": 7},
        {"archetype": "New Deck", "count": 1, "exp_rounds": 0.3, "g1_wr": 0.5, "frac": 0.1, "wr_n": 0,
         "wr_source": "estimate"}]
    pkg["sb_plans"] = [{"opponent_archetype": "Affinity",
                        "play_in": ["Wrath", "Wrath", "Phantom", "Pest Control"],
                        "play_out": ["Thoughtseize"] * 4,
                        "draw_in": ["Wrath", "Wrath", "Phantom", "Pest Control"],
                        "draw_out": ["Thoughtseize"] * 3 + ["Teferi"]}]
    html = _build_prep_html(pkg)
    assert "+2 Wrath, +1 Phantom, +1 Pest Control" in html and "-4 Thoughtseize" in html
    assert "on the draw:" in html and "-3 Thoughtseize, -1 Teferi" in html
    row = html.split("Izzet Affinity</td>")[1].split("</tr>")[0]
    assert "NO PLAN" not in row and "(380)" in row
    assert "(7: too few, pulled toward 50%)" in html and ">estimate<" in html
    assert "1 is an estimate from overall deck strength" in html
    assert html.count("NO PLAN") == 2          # the two decks without one


def test_games_2_3_column_only_when_a_guide_lists_cards():
    pkg = _pkg(None)
    assert "G2/G3" not in _build_prep_html(pkg)
    pkg["result"]["matchups"][0].update({"flip": {"has_data": True}, "g23_wr": 0.49})
    html = _build_prep_html(pkg)
    assert "G2/G3 (guide estimate)" in html and "<td>49%</td>" in html


def test_no_deck_page_carries_a_current_list_of_the_archetype():
    from gui.tabs.event_optimizer import current_list_section, no_deck_note
    pkg = _pkg(None)
    pkg["current_list_html"] = "<h4>Builds of Mono Green Landfall</h4><p>4 Forest</p>"
    html = _build_prep_html(pkg)
    assert "A current Mono Green Landfall list (not yours)" in html and "4 Forest" in html
    assert html.index("No saved Standard Mono Green Landfall deck") < html.index("A current Mono Green Landfall list")
    assert "(not yours)" not in _build_prep_html(_pkg(None))                 # nothing found: no empty section
    mine = {**BOROS, "format": "standard", "archetype": "Mono Green Landfall", "mainboard": {"Forest": 20}}
    with_deck = _pkg(mine); with_deck["current_list_html"] = "<p>X</p>"
    assert "(not yours)" not in _build_prep_html(with_deck)                 # own deck loaded: its list only
    assert current_list_section("A", "modern", "  ") == ""
    assert no_deck_note(None, "Mono Green Landfall", "standard").startswith(
        "Plan column: no saved Standard Mono Green Landfall deck is loaded")
    assert no_deck_note({}, "A", "modern") == ""
