"""Prep Checklist practice order, and the Dashboard win-rate range."""
from gui.tabs.prep_checklist import _priority, _why, _shrunk, ev_range, _plan_complete
from gui.tabs.dashboard import _half_width


def _row(share, wr=None, plan=False, mine=0, n=200):
    return {"meta_share": share, "real_wr": wr, "real_sample": n, "has_plan": plan, "p_n": mine}


def test_common_bad_unplanned_matchup_comes_first():
    rows = [_row(0.04, 0.30), _row(0.15, 0.44), _row(0.15, 0.44, plan=True, mine=12), _row(0.15, 0.60)]
    order = sorted(rows, key=_priority, reverse=True)
    assert order[0] is rows[1]            # 15% of field, 44%, no plan, never played
    assert order.index(rows[2]) > order.index(rows[3]) or _priority(rows[2]) < _priority(rows[1])
    # 44% over 200 matches: the range still reaches 50%, so "likely" (2026-12-29)
    assert _why(rows[1]) == "15% of field \u00b7 likely bad matchup \u00b7 no plan \u00b7 never played"
    assert _why(rows[2]) == "15% of field \u00b7 likely bad matchup"
    assert _why(_row(0.15, 0.40, plan=True, mine=12, n=400)) == "15% of field \u00b7 bad matchup"


def test_range_narrows_with_matches_and_is_wide_open_without():
    assert _half_width(0, 0) == 50.0
    assert 9 < _half_width(50, 100) < 10.5
    assert _half_width(500, 1000) < 3.2


def test_seven_matches_do_not_set_the_order():
    thin, solid = _row(0.044, 0.14, n=7), _row(0.09, 0.52)
    assert _priority(solid) > _priority(thin)


def test_shrink_and_range():
    assert abs(_shrunk(_row(0.1, 0.14, n=7)) - (0.14 * 7 + 10) / 27) < 1e-9
    assert abs(_shrunk(_row(0.1, 0.44, n=350)) - 0.44) < 0.01
    known = {"rows": [{"share": 0.5, "pre_board_wr": 0.5, "sample_n": 400, "source": "paper"},
                      {"share": 0.5, "pre_board_wr": 0.5, "sample_n": 400, "source": "paper"}]}
    blind = {"rows": [{"share": 0.5, "pre_board_wr": 0.5, "sample_n": 400, "source": "paper"},
                      {"share": 0.5, "pre_board_wr": 0.5, "sample_n": 0, "source": "guess"}]}
    assert 0.02 < ev_range(known) < 0.05 < ev_range(blind) < 0.12


def test_plan_needs_as_many_out_as_in():
    assert not _plan_complete({"play_in": ["Wrath"], "play_out": []})
    assert _plan_complete({"play_in": [{"name": "Wrath", "qty": 2}], "play_out": ["A", "B"]})
    assert not _plan_complete({})


def test_pre_ban_matchups_do_not_set_the_order():
    def row(share, wr, since=(0, 0), plan=False):
        return {"meta_share": share, "real_wr": wr, "real_sample": 400, "has_plan": plan,
                "p_n": 20, "p_since": since, "pre_ban": True}
    bad_small, even_big = row(0.06, 0.30), row(0.09, 0.60)
    assert _priority(even_big) > _priority(bad_small)          # share, not the old matchup
    assert _priority(row(0.09, 0.30)) == _priority(row(0.09, 0.70))
    assert _priority(row(0.09, 0.5)) > _priority(row(0.09, 0.5, since=(3, 2)))
    assert _why(bad_small) == "6% of field \u00b7 no plan \u00b7 no matches of yours since the ban"
    assert _why(row(0.09, 0.3, since=(1, 1), plan=True)) == "9% of field \u00b7 2 of your matches since the ban"
    assert _why(row(0.09, 0.3, since=(4, 2), plan=True)) == "9% of field"


def test_reasons_shared_by_every_row_are_said_once():
    from gui.tabs.prep_checklist import common_reasons, common_reasons_text

    def row(share, since=(0, 0), plan=False, pre=True):
        return {"meta_share": share, "real_wr": 0.5, "real_sample": 400, "has_plan": plan,
                "p_n": 20, "p_since": since, "pre_ban": pre}
    rows = [row(0.11), row(0.09), row(0.06, since=(1, 1))]
    assert common_reasons(rows) == ["no plan"]
    assert _why(rows[0], common_reasons(rows)) == "no matches of yours since the ban"
    assert _why(rows[2], common_reasons(rows)) == "2 of your matches since the ban"
    assert _why(rows[0]) == "11% of field \u00b7 no plan \u00b7 no matches of yours since the ban"
    same = [row(0.11), row(0.09), row(0.06)]
    assert common_reasons_text(same) == ("Every opposing deck below: no plan \u00b7 no matches of yours "
                                         "since the ban. Ordered by field share.")
    assert _why(same[1], common_reasons(same)) == ""          # nothing row-specific left
    assert common_reasons(same[:2]) == [] and common_reasons_text(same[:2]) == ""   # too few rows
    assert common_reasons([row(0.1, plan=True, since=(5, 5))] * 3) == []


def test_side_card_lines():
    from gui.tabs.prep_checklist import side_card_lines
    cards = [{"name": "High Noon", "inclusion_rate": 0.867, "avg_qty_in": 2.18},
             {"name": "Wrath of the Skies", "inclusion_rate": 0.965, "avg_qty_in": 1.82},
             {"name": "Blood Moon", "inclusion_rate": 0.3, "avg_qty_in": 1.0}]
    assert side_card_lines(cards, top=2) == ["Wrath of the Skies: 96% of lists, about 2 each",
                                             "High Noon: 87% of lists, about 2 each"]
    assert side_card_lines(None) == [] and side_card_lines([{"inclusion_rate": 0.5}]) == []


def test_plan_coverage_is_share_weighted_and_skips_the_mirror():
    from gui.tabs.prep_checklist import plan_coverage, coverage_text
    field = [("Boros Energy", 0.10), ("Eldrazi Tron", 0.09), ("Izzet Affinity", 0.06), ("Dimir Midrange", 0.05)]
    full = {"play_in": ["A"], "play_out": ["B"]}
    plans = [dict(full, opponent_archetype="boros energy"),
             dict(full, opponent_archetype="Izzet Affinity"),
             {"opponent_archetype": "Eldrazi Tron", "play_in": ["A"], "play_out": []},   # a draft
             dict(full, opponent_archetype="A Deck Nobody Plays")]
    cov = plan_coverage(field, plans, "Dimir Midrange")
    assert cov[:2] == (2, 3) and abs(cov[2] - 0.16) < 1e-9          # of the whole field
    assert coverage_text(cov) == "2 of 3 decks \u00b7 16% of the field"
    assert coverage_text(plan_coverage(field, [], "Dimir Midrange")) == "none of 3 decks"
    assert plan_coverage([], plans) == (0, 0, 0.0) and coverage_text((0, 0, 0.0)) == "\u2014"


def test_sideboard_use_counts_field_share_per_card():
    from gui.tabs.prep_checklist import sideboard_use
    side = {"Consign to Memory": 3, "High Noon": 2, "Pest Control": 1}
    field = [("Boros Energy", 0.10), ("Eldrazi Tron", 0.06), ("Amulet Titan", 0.04), ("Esper Blink", 0.05)]
    plans = [{"opponent_archetype": "Eldrazi Tron", "play_in": ["Consign to Memory"] * 3,
              "play_out": ["A", "B", "C"]},
             {"opponent_archetype": "amulet titan", "play_in": ["Consign to Memory", "High Noon"],
              "play_out": ["A", "B"], "draw_in": ["High Noon", "Consign to Memory"], "draw_out": ["A", "B"]},
             {"opponent_archetype": "Boros Energy", "play_in": ["Pest Control"], "play_out": []}]   # a draft
    use = sideboard_use(side, plans, field, "Esper Blink")
    assert [(c, q, n, round(sh, 2)) for c, q, n, sh in use["cards"]] == [
        ("Consign to Memory", 3, 2, 0.1), ("High Noon", 2, 1, 0.04)]
    assert use["unused"] == ["Pest Control"]
    assert [(a, round(sh, 2)) for a, sh in use["no_plan"]] == [("Boros Energy", 0.1)]
    empty = sideboard_use({}, [], [])
    assert empty == {"cards": [], "unused": [], "no_plan": []}


def test_overview_for_a_deck_with_no_plans_is_one_sentence():
    from gui.tabs.prep_checklist import sideboard_use, sideboard_use_html
    use = sideboard_use({"Duress": 1, "Annul": 1}, [], [("Boros Energy", 0.1)], "Dimir Midrange")
    html = sideboard_use_html(use, "Dimir Midrange")
    assert "Dimir Midrange has no complete sideboard plan yet" in html
    assert "Duress" not in html and "Annul" not in html


def test_where_own_matches_were_played():
    from gui.tabs.prep_checklist import match_env, env_split, env_note
    assert match_env("manual", "RCQ @ Store") == "Paper / manual"
    assert match_env("mtgo_log", "MTGO Modern League") == "MTGO"
    assert match_env("mtga_log", "Traditional_Ladder") == "Arena ranked Bo3"
    assert match_env("mtga_log", "Ladder") == "Arena ranked Bo1"
    rows = [{"source": "mtga_log", "event_name": "Traditional_Ladder", "result": "loss"},
            {"source": "mtga_log", "event_name": "Traditional_Ladder", "result": "loss"}]
    split = env_split(rows)
    assert split == {"Arena ranked Bo3": (0, 2)}
    note, tip = env_note(split, "modern")
    assert note == "Arena only" and "Arena ranked Bo3 0-2" in tip and "no Modern queue" in tip
    assert "no Standard queue" not in env_note(split, "standard")[1]
    mixed = env_split(rows + [{"source": "manual", "event_name": "RCQ", "result": "win"}])
    assert env_note(mixed, "modern")[0] == ""            # some paper: no warning note
    assert env_note(env_split([{"source": "mtgo_log", "event_name": "x", "result": "win"}]))[0] == "MTGO only"
    assert env_note(env_split([{"source": "mtga_log", "event_name": "Ladder", "result": "win"}]))[0] == "Arena Bo1 only"
    assert env_note({}) == ("", "")


def test_tested_coverage_counts_paper_and_mtgo_only():
    from gui.tabs.prep_checklist import tested_coverage, tested_text
    field = [("Boros Energy", 0.10), ("Eldrazi Tron", 0.09), ("Esper Blink", 0.04), ("Living End", 0.04),
             ("Izzet Affinity", 0.06)]
    m = lambda opp, src, ev="": {"opp_deck": opp, "source": src, "event_name": ev, "result": "win"}
    tc = tested_coverage(field, [m("boros energy", "manual"), m("Boros Energy", "manual"),
                                 m("Living End", "mtgo_log"), m("Eldrazi Tron", "mtga_log", "Traditional_Ladder")],
                         "Esper Blink")
    assert tc[:2] == (2, 4) and abs(tc[2] - 0.14) < 1e-9          # Arena match is not testing; mirror left out
    assert tc[3] == [("Eldrazi Tron", 0.09), ("Izzet Affinity", 0.06)]
    short, tip = tested_text(tc)
    assert short == "tested vs 2 of 4 decks \u00b7 14% of the field"
    assert "Untested, 5% of the field or more: Eldrazi Tron 9%, Izzet Affinity 6%." in tip
    none = tested_coverage(field, [m("Eldrazi Tron", "mtga_log", "Traditional_Ladder")], "Esper Blink")
    assert none[0] == 0 and tested_text(none)[0] == "not tested on paper or MTGO since the ban"
    assert tested_text(tested_coverage([], [], "x")) == ("", "")


def test_deck_status_and_top_untested():
    from gui.tabs.prep_checklist import deck_status, top_untested, coverage_text
    open_ = [("Eldrazi Tron", 0.09), ("Izzet Affinity", 0.10), ("Boros Energy", 0.09), ("Dimir Midrange", 0.05)]
    assert deck_status((7, 11, 0.45), (0, 11, 0.0, open_)) == "prepared, untested"
    assert deck_status((1, 11, 0.09), None) == "partly prepared, untested"
    assert deck_status((0, 11, 0.0), (0, 11, 0.0, open_)) == "unprepared, untested"
    assert deck_status((7, 11, 0.45), (3, 11, 0.28, [])) == "prepared, tested"
    assert deck_status(None, (2, 11, 0.19, [])) == "unprepared, tested"
    assert top_untested((0, 11, 0.0, open_)) == "Izzet Affinity 10%, Eldrazi Tron 9%, Boros Energy 9%"
    assert top_untested(None) == "" and top_untested((3, 11, 0.3, [])) == ""
    assert coverage_text((7, 11, 0.45), paper=True) == "7 of 11 decks \u00b7 45% of published paper lists"
    assert coverage_text((0, 11, 0.0), paper=True) == "none of 11 decks"


def test_arena_bo3_counts_as_testing_for_standard_only():
    from gui.tabs.prep_checklist import tested_coverage
    field = [("Azorius Momo", 0.11), ("Jund Sacrifice", 0.10)]
    rows = [{"opp_deck": "Azorius Momo", "source": "mtga_log", "event_name": "Traditional_Ladder"},
            {"opp_deck": "Jund Sacrifice", "source": "mtga_log", "event_name": "Ladder"},      # best-of-one
            {"opp_deck": "", "source": "manual", "event_name": "RCQ"}]                         # opponent unknown
    assert tested_coverage(field, rows, "Izzet Prowess", format_name="standard")[:2] == (1, 2)
    assert tested_coverage(field, rows, "Izzet Prowess", format_name="modern")[0] == 0


def test_venue_window_wording():
    from analysis.tournament import venue_window, field_line
    v = {"paper": {}, "online": {}, "paper_lists": 178, "online_lists": 516, "window": "in the last 28 days"}
    assert venue_window(v) == "in the last 28 days"
    assert venue_window({"date": "2026-11-30"}) == "since the 2026-11-30 ban"
    assert field_line(None, v).startswith("Field: all events in the last 28 days, 694 lists (paper 178: too few")
