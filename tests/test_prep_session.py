"""The practice card for one opponent, and the 'Test next' line."""
from gui.tabs.prep_checklist import session_header_html, next_to_test, _summed, _format_plan_html


def _opp(opp, share, **kw):
    r = {"opp": opp, "meta_share": share, "real_wr": 0.43, "real_sample": 380, "p_wr": None, "p_n": 0,
         "p_since": (0, 0), "has_plan": False, "draft": False, "pre_ban": True}
    r.update(kw)
    return r


def test_header_says_why_what_and_what_is_open():
    h = session_header_html(_opp("Izzet Affinity", 0.098, has_plan=True))
    assert "<b>PLAN SET</b>" in h and "9.8% of the field" in h
    assert "43% over 380 matches, mostly pre-ban" in h and "not played since the ban" in h
    assert "Still open:</b> play it since the ban." in h
    h = session_header_html(_opp("Dimir Midrange", 0.048), {"dimir midrange"})
    assert "<b>GAP</b>" in h and "top 5" in h and "write a sideboard plan; play it since the ban" in h
    h = session_header_html(_opp("Rakdos Delirium", 0.045, real_wr=0.29, real_sample=7, draft=True))
    assert "29% over 7 matches, too few to lean on" in h and "finish the sideboard plan" in h
    h = session_header_html(_opp("New Deck", 0.03, real_wr=None, real_sample=0))
    assert "no tournament results on file" in h
    h = session_header_html(_opp("Boros Energy", 0.09, has_plan=True, p_since=(2, 1), p_n=3, p_wr=0.667))
    assert "you are 2-1 against it since the ban" in h and "Nothing open" in h
    # a format with no recent ban: all logged matches count, and READY needs no "since the ban"
    h = session_header_html(_opp("X", 0.10, has_plan=True, pre_ban=False, real_wr=0.6, p_since=None, p_n=4, p_wr=0.5))
    assert "<b>READY</b>" in h and "you have 4 logged matches against it" in h and "since the ban" not in h


def test_next_to_test_is_the_first_unplayed_gap_or_untried_plan():
    rows = [_opp("A", 0.10, has_plan=True, p_since=(1, 0), p_n=1),      # played: skip
            _opp("B", 0.03),                                            # LOW PRIO: skip
            _opp("C", 0.09, has_plan=True),                             # plan, never played
            _opp("D", 0.08)]
    assert next_to_test(rows).startswith("Test next: C -- plan saved, not played since the ban (9.0% of the field)")
    assert next_to_test(rows[:2]) == ""
    assert next_to_test(rows[:2], {"b"}).startswith("Test next: B -- no plan yet")     # top-5 everywhere: a GAP
    assert next_to_test([]) == ""


def test_plan_card_sums_copies():
    assert _summed(["Wrath", "Wrath", {"name": "Pest", "qty": 2}, "Wrath"]) == [("Wrath", 3), ("Pest", 2)]
    html = _format_plan_html({"play_in": ["Wrath", "Wrath"], "play_out": ["Push", "Push"]}, "X")
    assert html.count("Wrath") == 1 and ">2" in html


def test_a_started_plan_is_not_called_no_plan():
    from gui.tabs.prep_checklist import _readiness, row_status
    label, why = _readiness(_opp("Izzet Affinity", 0.098, draft=True))
    assert label == "GAP" and why.startswith("Sideboard plan unfinished") and "No SB plan" not in why
    assert _readiness(_opp("Izzet Affinity", 0.098))[1].startswith("No SB plan")
    assert _readiness(_opp("X", 0.02, draft=True))[1].startswith("Sideboard plan unfinished, but only")
    assert row_status(_opp("X", 0.02, draft=True), {"x"})[1].startswith("Sideboard plan unfinished. Only")


def test_draft_reason_says_finish():
    from gui.tabs.prep_checklist import _readiness
    assert _readiness(_opp("X", 0.10, draft=True))[1].endswith("High priority to finish it.")
    assert _readiness(_opp("X", 0.10))[1].endswith("High priority to build one.")
