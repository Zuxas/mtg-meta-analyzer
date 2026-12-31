"""'Which of my decks': a list that cannot be registered goes last and says so."""
import inspect

import pytest


@pytest.fixture
def tab(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import gui.tabs.prep_checklist as P
    monkeypatch.setattr(P.PrepChecklistTab, "_load_decks", lambda self: None)
    t = P.PrepChecklistTab()
    t._app = app
    return t


def _row(wr, illegal=()):
    return {"field_weighted_wr": wr, "observed_share": 0.9, "worst": [], "own": (0, 0), "rows": [],
            "illegal": list(illegal)}


def test_an_illegal_list_is_last_and_marked(tab):
    tab._on_register([(1, "Banned Pile", _row(0.60, ["Stormchaser's Talent: Banned in standard"])),
                      (2, "Legal Deck", _row(0.48))])
    first, last = tab._reg.item(0, 0), tab._reg.item(1, 0)
    assert first.text() == "Legal Deck"
    assert "NOT LEGAL: 1 problem" in last.text() and "Stormchaser" in last.toolTip()


def test_the_loader_checks_legality():
    import gui.tabs.prep_checklist as P
    assert "check_list(" in inspect.getsource(P.PrepChecklistTab._load_register)
