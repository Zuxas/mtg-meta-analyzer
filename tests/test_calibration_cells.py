"""Calibration matrix cells: a real rate from a handful of matches is shown but not judged."""
from gui.tabs.calibration import cell_view


def test_no_real_results():
    text, tone, tip = cell_view(61.2, None, 0)
    assert text == "61%\n(no real)" and tone == "none" and "fewer than 5" in tip


def test_thin_sample_is_shown_but_not_coloured():
    text, tone, tip = cell_view(55.0, 80.0, 5)          # 25 points off, on 5 matches
    assert tone == "thin" and text == "55% / 80%\n(5: too few)" and "not coloured" in tip
    assert cell_view(55.0, 80.0, 19)[1] == "thin" and cell_view(55.0, 80.0, 20)[1] == "red"


def test_tones_by_distance():
    assert cell_view(52.0, 50.0, 200)[:2] == ("52% / 50%\n+2.0", "green")
    assert cell_view(45.0, 50.0, 200)[:2] == ("45% / 50%\n-5.0", "amber")
    assert cell_view(40.0, 50.0, 200)[1] == "red" and "n=200" in cell_view(40.0, 50.0, 200)[2]


def test_tab_paints_a_thin_cell_grey(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import gui.tabs.calibration as C
    tab = C.CalibrationTab()
    if tab._table.rowCount() < 2:
        return
    tab._on_cell(0, 1, {"sim_pct": 55.0, "real_pct": 80.0, "sample_size": 5})
    tab._on_cell(1, 0, {"sim_pct": 45.0, "real_pct": 20.0, "sample_size": 50})
    rgb = lambda r, c: tab._table.item(r, c).background().color().getRgb()[:3]
    assert rgb(0, 1) == C._TONE_RGB["thin"] and rgb(1, 0) == C._TONE_RGB["red"]
    assert "too few" in tab._table.item(0, 1).text()


def test_flagged_cell_is_marked_and_explained():
    from gui.tabs.calibration import flag_text
    rec = {"direction": "INFLATED", "sim": "~96%", "truth": "unknown"}
    flag = flag_text([("A (Modern)", None), ("Living End (Modern)", rec)])
    assert flag == "! Living End (Modern): INFLATED (sim ~96%, real unknown)"
    assert flag_text([("A", None), ("B", None)]) == ""
    text, tone, tip = cell_view(52.0, 50.0, 200, flag)
    assert text == "52% / 50%\n! +2.0" and tone == "green" and "trust the direction" in tip and "Living End" in tip
    assert cell_view(61.0, None, 0, flag)[0] == "61%\n! (no real)"
    assert cell_view(52.0, 50.0, 200) == cell_view(52.0, 50.0, 200, "")          # unflagged: unchanged


def test_tab_flags_a_cell_from_the_table_records(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import gui.tabs.calibration as C
    tab = C.CalibrationTab()
    if tab._table.rowCount() < 3:
        return
    tab._mismodel = {tab._active[1][0]: {"direction": "INVERTED", "sim": "~75%", "truth": "~38%"}}
    tab._on_cell(0, 1, {"sim_pct": 75.0, "real_pct": 40.0, "sample_size": 80})
    tab._on_cell(0, 2, {"sim_pct": 55.0, "real_pct": 50.0, "sample_size": 80})
    assert "\n! " in tab._table.item(0, 1).text() and "INVERTED" in tab._table.item(0, 1).toolTip()
    assert "!" not in tab._table.item(0, 2).text()
