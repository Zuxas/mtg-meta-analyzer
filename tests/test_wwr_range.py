"""Range around the Event Optimizer's field-weighted win rate."""
from analysis.tournament import wwr_half_width


def _m(arch, frac, wr, n):
    return {"archetype": arch, "frac": frac, "matchup_wr": wr, "wr_n": n}


def test_all_estimates_is_twenty_points():
    assert abs(wwr_half_width([_m("A", 0.6, 0.5, 0), _m("B", 0.4, 0.5, 0)]) - 0.20) < 1e-9


def test_more_matches_narrows_the_range():
    few = wwr_half_width([_m("A", 1.0, 0.5, 20)])
    many = wwr_half_width([_m("A", 1.0, 0.5, 2000)])
    assert many < few < 0.25 and many < 0.03


def test_uncovered_field_widens_the_range():
    rows = [_m("A", 1.0, 0.5, 2000)]
    assert abs(wwr_half_width(rows, field_cover=0.0) - 0.20) < 1e-9
    assert wwr_half_width(rows) < wwr_half_width(rows, field_cover=0.65) < 0.10


def test_mirror_adds_nothing():
    rows = [_m("Mine", 0.5, 0.5, 0), _m("A", 0.5, 0.5, 400)]
    assert wwr_half_width(rows, "mine") < wwr_half_width(rows)
