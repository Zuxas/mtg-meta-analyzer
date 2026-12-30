"""Own-record lookups must not depend on how an opponent label was typed."""
from analysis.tournament import stats_by_archetype


def _s(w, l, d=0, pw=0, pl=0):
    return {"wins": w, "losses": l, "draws": d, "total": w + l + d, "play_w": pw, "play_l": pl,
            "draw_w": 0, "draw_l": 0, "wr": 0.123, "play_wr": None, "draw_wr": None}


def test_labels_for_one_archetype_are_merged():
    out = stats_by_archetype({"Niv-To-Light": _s(4, 2, pw=2, pl=1), "Niv-To Light": _s(1, 1),
                              "Niv To Light": _s(0, 3, d=1), "Boros Energy": _s(1, 0)})
    assert set(out) == {"niv to light", "boros energy"}
    niv = out["niv to light"]
    assert (niv["wins"], niv["losses"], niv["draws"], niv["total"]) == (5, 6, 1, 12)
    assert niv["wr"] == round(5 / 11, 3) and niv["play_wr"] == round(2 / 3, 3) and niv["draw_wr"] is None
    assert out["boros energy"]["wr"] == 1.0


def test_empty_and_drawn_only():
    assert stats_by_archetype({}) == {} and stats_by_archetype(None) == {}
    assert stats_by_archetype({"X": _s(0, 0, d=2)})["x"]["wr"] == 0.0


def test_prep_package_finds_the_record_under_another_spelling():
    from gui.tabs.event_optimizer import _build_prep_html
    m = {"archetype": "Niv To Light", "count": 2, "exp_rounds": 0.5, "g1_wr": 0.5, "frac": 0.2, "wr_n": 40}
    pkg = {"result": {"my_archetype": "Izzet Phoenix", "players": 33, "weighted_wr": 0.5, "grade": "B",
                      "grade_label": "ok", "top_prob": 0.3, "recs": [], "struct": {"rounds": 6, "top_cut": 8},
                      "matchups": [m]},
           "sb_plans": [], "personal": {"Niv-To-Light": {**_s(4, 2), "wr": 0.667}}, "deck": None,
           "other_deck": None, "fmt": "pioneer", "tf_label": "2 weeks"}
    assert "4-2-0 (67%)" in _build_prep_html(pkg)
