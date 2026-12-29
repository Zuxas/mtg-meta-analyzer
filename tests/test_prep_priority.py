"""Prep Checklist practice order, and the Dashboard win-rate range."""
from gui.tabs.prep_checklist import _priority, _why
from gui.tabs.dashboard import _half_width


def _row(share, wr=None, plan=False, mine=0, n=200):
    return {"meta_share": share, "real_wr": wr, "real_sample": n, "has_plan": plan, "p_n": mine}


def test_common_bad_unplanned_matchup_comes_first():
    rows = [_row(0.04, 0.30), _row(0.15, 0.44), _row(0.15, 0.44, plan=True, mine=12), _row(0.15, 0.60)]
    order = sorted(rows, key=_priority, reverse=True)
    assert order[0] is rows[1]            # 15% of field, 44%, no plan, never played
    assert order.index(rows[2]) > order.index(rows[3]) or _priority(rows[2]) < _priority(rows[1])
    assert _why(rows[1]) == "15% of field \u00b7 bad matchup \u00b7 no plan \u00b7 never played"
    assert _why(rows[2]) == "15% of field \u00b7 bad matchup"


def test_range_narrows_with_matches_and_is_wide_open_without():
    assert _half_width(0, 0) == 50.0
    assert 9 < _half_width(50, 100) < 10.5
    assert _half_width(500, 1000) < 3.2


def test_seven_matches_do_not_set_the_order():
    thin, solid = _row(0.044, 0.14, n=7), _row(0.09, 0.52)
    assert _priority(solid) > _priority(thin)
    assert "bad matchup" not in _why(thin)
