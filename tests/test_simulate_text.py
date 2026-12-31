"""Simulate tab result text: margins, honest sim-vs-real wording, known-wrong matchups."""
from gui.tabs import simulate as S

REC = {"direction": "INFLATED", "sim": "~96%", "truth": "unknown", "why": "x"}


def test_margin_pts():
    assert S.margin_pts(53.0, 200) == 6.9 and S.margin_pts(50, 2000) == 2.2
    assert S.margin_pts(50, 0) is None and S.margin_pts(50, None) is None
    assert S.margin_pts(100, 200) == 0.0


def test_sim_vs_real_text():
    f = S.sim_vs_real_text
    assert "too few to judge" in f("A", 60.0, 200, 40.0, 12)                 # 20 points off, 12 real matches
    assert "inside the noise" in f("A", 55.0, 200, 50.0, 100)               # 5 pts, noise 6.9 + 9.8
    assert "over-predicts A" in f("A", 70.0, 2000, 50.0, 1000) and f("A", 70.0, 2000, 50.0, 1000).startswith("+20.0 pts")
    assert "under-predicts A" in f("A", 30.0, 2000, 50.0, 1000)


def _matchup(**kw):
    d = {"a_label": "A (Modern)", "b_label": "Living End (Modern)", "n_games": 200, "a_wins": 106, "b_wins": 94,
         "a_win_pct": 53.0, "avg_turns": 7.1, "real_a_wr": None, "personal_wr": None, "mismodel": {}}
    d.update(kw)
    return S.SimulateTab._format_matchup(d)


def test_matchup_text_carries_the_margin_and_plain_no_data_line():
    t = _matchup()
    assert "(n=200, +-6.9 pts)" in t and "fewer than 10 recorded matches" in t and "min_matches" not in t
    assert "!!" not in t


def test_matchup_text_flags_a_known_wrong_matchup():
    t = _matchup(mismodel=REC)
    assert "!! Known sim weakness vs Living End (Modern): INFLATED (sim ~96%, real unknown)" in t


def test_matchup_text_real_data_line():
    t = _matchup(real_a_wr=0.40, real_sample_size=12)
    assert "Real (meta)" in t and "only 12 real matches: too few to judge the sim" in t


def test_field_text_marks_flagged_rows_and_says_simulated():
    data = {"a_label": "A (Modern)", "n_per_matchup": 100, "expected_field_wr": 0.55, "coverage_meta_share": 0.6,
            "top_n": 0, "per_matchup": [
                {"opp_label": "Living End (Modern)", "meta_share": 0.03, "sim_wr": 0.96, "mismodel": REC},
                {"opp_label": "Boros Energy (Modern)", "meta_share": 0.11, "sim_wr": 0.48, "mismodel": None}]}
    t = S.SimulateTab._format_field(data)
    assert "+-10 pts at 100 games" in t and "simulated games, not recorded matches" in t
    row = [ln for ln in t.splitlines() if ln.strip().startswith("Living End")][0]
    assert row.rstrip().endswith("!") and "  ! Living End (Modern): INFLATED" in t
    assert not [ln for ln in t.splitlines() if ln.strip().startswith("Boros Energy")][0].rstrip().endswith("!")


def test_mismodel_record_never_raises(monkeypatch):
    monkeypatch.setattr(S, "_MTG_SIM_PATH", r"Z:\no\such\place")
    assert S.mismodel_record("Living End (Modern)") is None and S.mismodel_line("Living End (Modern)") == ""


def test_borrowed_pilot_flag_only_for_the_deck_that_borrows():
    rec = {"direction": "BORROWED APL", "sim": "x", "truth": "y", "why": "piloted by murktide_match, which never names"}
    rows = [("Dimir Midrange (Modern)", "g", "G", "apl.murktide_match", "M", "d"),
            ("Dimir Midrange (Standard)", "g", "G", "apl.dimir_midrange_standard_match", "M", "d")]
    assert S._borrowed_applies(rec, "Dimir Midrange (Modern)", rows) is rec
    assert S._borrowed_applies(rec, "Dimir Midrange (Standard)", rows) is None
    assert S._borrowed_applies(rec, "Not Listed (Modern)", rows) is rec
    other = {"direction": "INFLATED", "sim": "x", "truth": "y", "why": "z"}
    assert S._borrowed_applies(other, "Dimir Midrange (Standard)", rows) is other and S._borrowed_applies(None, "A", rows) is None


def _forge(**kw):
    d = {"a_label": "A (Modern)", "b_label": "B (Modern)", "games": 100, "a_wins": 60, "b_wins": 40, "draws": 0,
         "a_win_pct": 60.0, "play_pct": 80.0, "draw_pct": 50.0, "a_source": "Event X, 2026-12-20",
         "b_source": "your pasted list", "unsupported": [], "real_a_wr": None, "real_sample_size": 0}
    d.update(kw)
    return S.format_forge(d)


def test_forge_text():
    t = _forge()
    assert "A (Modern): 60.0%  (+-9." in t and "On the play 80.0%, on the draw 50.0%" in t
    assert "Event X, 2026-12-20" in t and "your pasted list" in t and "not to pick a deck" in t and "!!" not in t
    assert "Fewer than 10 recorded matches" in t
    t = _forge(unsupported=["Odd Card"], real_a_wr=0.5, real_sample_size=300, play_pct=None)
    assert "!! Forge does not know" in t and "Odd Card" in t and "Real matches  50.0%  (n=300)" in t and "On the play" not in t
    t = _forge(dead_a={"Scapeshift": 4, "Pact": 2}, dead_b={})
    assert "cannot use 6 cards of A (Modern)" in t and "4 Scapeshift, 2 Pact" in t and "cards of B" not in t
    assert "Stopped before a game finished" in _forge(games=0, a_wins=0, b_wins=0, a_win_pct=None)


def test_forge_button_needs_forge_and_an_opponent(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import analysis.forge_runner as F
    tab = S.SimulateTab()
    monkeypatch.setattr(F, "find_forge", lambda: None)
    tab._forge_btn.click()
    assert "not installed" in tab._results.toPlainText() and tab._forge_stop is None
    monkeypatch.setattr(F, "find_forge", lambda: {"home": "x"})
    tab._opponent.setCurrentIndex(0)
    tab._forge_btn.click()
    if tab._opponent.currentIndex() == 0:
        assert "Pick an opponent" in tab._status.text() and tab._forge_stop is None
