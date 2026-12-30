"""The Prep Checklist deck table must render a deck that has a broken sideboard plan.

Regression (2026-12-30): the plans cell reused the name `bad` -- the worst-matchup row --
for the list of broken plans. With no broken plan the "worst: ..." text silently vanished;
with one, `bad['opponent']` raised inside the Qt slot and took the tab down.
"""
import pytest


@pytest.fixture
def tab(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QWidget
    app = QApplication.instance() or QApplication([])
    import gui.tabs.prep_checklist as P
    cls = next(getattr(P, n) for n in dir(P)
               if isinstance(getattr(P, n), type) and issubclass(getattr(P, n), QWidget)
               and hasattr(getattr(P, n), "_load_register"))
    t = cls()                       # never shown: no worker starts
    yield t
    t.cleanup()


def _row(plan_issues):
    return {"field_weighted_wr": 0.47, "observed_share": 0.40, "own": (3, 2), "own_since": (0, 0),
            "worst": [{"opponent": "Izzet Affinity", "post_board_wr": 0.33, "share": 0.10}],
            "ban_ev": {"date": "2026-08-10", "name": "x", "since": 1, "total": 10},
            "plans_cov": (2, 12, 0.16), "tested": None, "robust": {}, "plan_issues": plan_issues}


def test_broken_plan_is_listed_and_worst_matchup_survives(tab):
    tab._on_register([(1, "Izzet Prowess", _row([("Rhythm", ["takes out Slight of Hand, which is not in the main deck"])]))])
    cells = [tab._reg.item(0, c).text() for c in range(tab._reg.columnCount())]
    assert "1 plan cannot be done with this 75" in cells[1]
    assert "Slight of Hand" in tab._reg.item(0, 1).toolTip()
    assert "worst: Izzet Affinity 33%" in cells[3]


def test_sound_plans_keep_the_worst_matchup_text(tab):
    tab._on_register([(1, "Esper Blink", _row([]))])
    assert "worst: Izzet Affinity 33%" in tab._reg.item(0, 3).text()
    assert "cannot be done" not in tab._reg.item(0, 1).text()
