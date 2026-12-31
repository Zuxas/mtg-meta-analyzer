from analysis.finishes import finish_text, ordinal
from analysis.scout import get_pilot_counts
from analysis.tournament import id_recommendation, standing_analysis


def test_a_league_list_is_a_5_0_not_a_placing():
    assert finish_text(7, "MTGO League 2026-12-29") == "5-0"
    assert finish_text(7, "MTGO Challenge 32") == "#7"
    assert finish_text(None, "RCQ") == ""
    assert [ordinal(n) for n in (None, 1, 2, 3, 4, 11, 12, 21, 22, 113)] == [
        "", "1st", "2nd", "3rd", "4th", "11th", "12th", "21st", "22nd", "113th"]


def test_leagues_are_not_top_cuts_or_a_best_finish():
    base = {"archetype": "Boros Energy", "date": "2026-12-20", "handle": None, "url": ""}
    rows = [dict(base, player="A", placement=1, event_name="MTGO League"),
            dict(base, player="A", placement=6, event_name="RCQ Store"),
            dict(base, player="B", placement=1, event_name="MTGO League")]
    got = {p["player"]: p for p in get_pilot_counts(rows)}
    assert (got["A"]["count"], got["A"]["leagues"], got["A"]["best"]) == (1, 1, 6)
    assert (got["B"]["count"], got["B"]["leagues"], got["B"]["best"]) == (0, 1, None)


def test_before_round_one_and_the_events_own_cut():
    assert standing_analysis(0, 0, 0, 32)["status"] == "BEFORE ROUND 1"
    assert standing_analysis(3, 1, 0, 32, top_cut=4)["top_cut"] == 4
    assert id_recommendation(4, 0, 0, 4, 0, 0, 32, 4)["me"]["top_cut"] == 4


def test_breaker_page_text_has_no_unfilled_placeholders():
    import inspect
    from gui.tabs import breaker_math
    html = breaker_math._EDU_HTML + breaker_math._WORKED_EXAMPLE_HTML
    assert "{theme" not in html and "reduces your OMW" not in html
    assert "= '<span style=\"color:{theme" not in inspect.getsource(breaker_math)


def test_dashboard_panels_give_the_deck_name_its_full_width():
    """As the Stretch column it was three dots wide in the Win Rate panel at 1700 px."""
    import inspect
    from gui.tabs.dashboard import DashboardTab
    src = inspect.getsource(DashboardTab._build_ranked_panel)
    assert "setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)" not in src
    assert "setStretchLastSection(True)" in src
