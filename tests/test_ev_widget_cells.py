"""EV vs Field table: a guess is not printed as a result, a label-driven shift says so,
thin samples are marked."""
from tests.test_match_math import _fake_result


def _row(opp, **kw):
    r = {"opponent": opp, "share": 0.05, "pre_board_wr": 0.515, "post_board_wr": 0.515, "difficulty": None,
         "source": "paper", "sample_n": 550, "contribution": 0.02, "required_q_for_even": 0.49, "p1": 0.515}
    r.update(kw)
    return r


def test_guess_shift_and_thin_sample_cells(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from gui.widgets.deck_ev_widget import DeckEvWidget
    w = DeckEvWidget()
    rows = [_row("Izzet Prowess", post_board_wr=0.465, difficulty="Hard"),
            _row("Lantern Control", pre_board_wr=0.5, post_board_wr=0.5, source="guess", sample_n=0),
            _row("Golgari Necro", pre_board_wr=0.812, post_board_wr=0.812, sample_n=19),
            _row("Domain Zoo", difficulty="Medium")]
    w._render({**_fake_result(), "rows": rows, "best": [], "worst": []})
    t = w._tbl
    cell = {t.item(r, 0).text(): [t.item(r, c) for c in range(t.columnCount())] for r in range(t.rowCount())}
    assert cell["Lantern Control"][2].text() == "\u2014" and cell["Lantern Control"][3].text() == "\u2014"
    assert "counted as 50%" in cell["Lantern Control"][2].toolTip()
    assert cell["Izzet Prowess"][3].text() == "46.5%"
    assert "moved -5 points by your 'Hard' label" in cell["Izzet Prowess"][3].toolTip()
    assert cell["Domain Zoo"][3].toolTip() == ""                    # Medium: nothing moved
    assert cell["Golgari Necro"][6].text() == "19: too few" and cell["Izzet Prowess"][6].text() == "550"
    assert "Hard -5" in t.horizontalHeaderItem(3).toolTip()
    w.deleteLater(); app.processEvents()
