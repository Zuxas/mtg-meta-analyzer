"""#71: building the window must not parse the MTGA log or import scipy."""
import math
import sys

import pytest


@pytest.fixture(scope="module")
def app():
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_dashboard_does_not_parse_the_log_until_the_rank_label_is_clicked(app, monkeypatch):
    import analysis.rank_tracker as rt
    from gui.tabs.dashboard import DashboardTab
    calls = []
    monkeypatch.setattr(rt, "capture_current_rank", lambda **k: calls.append(k))
    tab = DashboardTab()
    try:
        tab.refresh()
        assert calls == [], "Player.log was parsed on the UI thread during construction/refresh"
        tab._refresh_rank_label(capture=True)            # what a click on the label does
        assert calls == [{"notes": "dashboard_open"}]
    finally:
        tab.cleanup()
        tab.deleteLater()
        app.processEvents()


def test_log_watcher_captures_rank_at_launch_in_the_background():
    import inspect
    from gui import mtga_log_watcher
    src = inspect.getsource(mtga_log_watcher)
    run = src[src.index("    def run(self)"):]
    assert 'capture_current_rank(notes="launch")' in run
    assert run.index('notes="launch"') < run.index("while "), "must run once, before the tail loop"


def test_odds_calculator_is_exact_and_needs_no_scipy(app, monkeypatch):
    monkeypatch.setitem(sys.modules, "scipy", None)       # importing scipy now raises
    monkeypatch.setitem(sys.modules, "scipy.stats", None)
    from gui.tabs.deck_analyzer import DeckAnalyzerTab
    tab = DeckAnalyzerTab()
    try:
        for N, K, n, k in ((60, 4, 7, 1), (60, 24, 7, 2), (40, 17, 7, 3), (60, 4, 60, 4), (60, 0, 7, 0)):
            for box, v in ((tab._hyper_deck, N), (tab._hyper_copies, K), (tab._hyper_drawn, n), (tab._hyper_want, k)):
                box.setText(str(v))
            tab._calc_hypergeom()
            want = sum(math.comb(K, i) * math.comb(N - K, n - i) for i in range(k, min(K, n) + 1)) / math.comb(N, n)
            assert f"{want * 100:.1f}%" in tab._hyper_result.text(), (N, K, n, k, tab._hyper_result.text())
        tab._hyper_deck.setText("60"); tab._hyper_copies.setText("4")
        tab._hyper_drawn.setText("7"); tab._hyper_want.setText("1")
        tab._calc_hypergeom()
        assert "39.9%" in tab._hyper_result.text()        # the textbook 4-of in an opening hand
    finally:
        if hasattr(tab, "cleanup"):
            tab.cleanup()
        tab.deleteLater()
        app.processEvents()
