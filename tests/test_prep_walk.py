"""Found walking 'Modern RC with Boros Energy' from checklist to printout (2026-12-31)."""


def test_the_mirror_gets_a_line():
    from gui.tabs.prep_checklist import mirror_line
    rows = [{"mirror": {"share": 0.113, "plan": "none", "record": (2, 2), "name": "Boros Energy"}}]
    assert mirror_line(rows) == ("Mirror (Boros Energy): 11.3% of the field, not a row below. "
                                 "Sideboard plan: none. Your record in it: 2-2.")
    assert mirror_line([{"mirror": None}]) == "" and mirror_line([]) == ""


def _pkg(deck, plans):
    m = {"archetype": "Tron", "count": 7, "exp_rounds": 0.9, "g1_wr": 0.54, "frac": 0.15, "wr_n": 800, "wr_source": "real"}
    return {"result": {"my_archetype": "Boros Energy", "struct": {"rounds": 6, "top_cut": 8}, "players": 49,
                       "matchups": [m], "weighted_wr": 0.52, "grade": "B", "grade_label": "ok", "top_prob": 0.1,
                       "recs": []},
            "sb_plans": plans, "personal": {}, "deck": deck, "fmt": "modern", "tf_label": "2 weeks"}


def test_the_printout_flags_an_unfinished_plan_and_counts_opponents(monkeypatch):
    import gui.tabs.event_optimizer as E
    monkeypatch.setattr("analysis.legality.check_list",
                        lambda *a, **k: {"issues": [{"card": "Phlage", "issue": "Banned in modern"}]})
    deck = {"mainboard": {"Plains": 56, "Bolt": 4}, "sideboard": {"Moon": 2, "Wrath": 2}}
    plan = {"opponent_archetype": "Tron", "play_in": ["Moon", "Wrath"], "play_out": ["Bolt"],
            "draw_in": ["Moon", "Wrath"], "draw_out": ["Bolt"]}
    html = E._build_prep_html(_pkg(deck, [plan]))
    assert "Unfinished: 2 in but 1 out" in html
    assert "7 of the 48 opponents entered" in html and "% of field" not in html
    assert "Not legal to register as saved:</b> Phlage (Banned in modern)" in html


def test_the_ban_line_on_screen_is_one_sentence():
    from gui.tabs.prep_checklist import ban_short
    ev = {"date": "2026-11-30", "name": "x", "since": 19, "total": 23429}
    assert ban_short((ev, "Boros Energy", "modern")) == (
        "Modern ban 2026-11-30: 19 of Boros Energy's 23,429 recorded matches are since then, "
        "so the matchup numbers below are mostly pre-ban.")
    assert ban_short((dict(ev, since=20000), "Boros Energy", "modern")) == "" and ban_short(None) == ""


def test_register_table_never_ends_mid_row():
    from gui.tabs.prep_checklist import whole_rows_height
    assert whole_rows_height(36, [38] * 3, 340) == 36 + 114          # everything fits
    assert whole_rows_height(36, [38, 38, 54, 38, 38, 54, 38, 38, 38, 38], 340) == 36 + 298   # seven whole rows
    assert whole_rows_height(36, [400], 340) == 436                  # one row always shows
    assert whole_rows_height(36, [], 340) == 36
