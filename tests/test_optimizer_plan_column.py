"""The Event Optimizer's table says which matchups the loaded deck has a plan for,
calls the mirror a mirror, and marks thin samples -- as its prep package does."""
import pytest

from gui.tabs.event_optimizer import arch_key, plan_cell, plans_by_key

DECK = {"id": 3, "name": "Esper Blink", "format": "modern", "archetype": "Esper Blink"}
FULL = {"opponent_archetype": "Affinity", "play_in": ["A"], "play_out": ["B"]}
DRAFT = {"opponent_archetype": "Boros Energy", "play_in": ["A", "A"], "play_out": []}


def test_plans_are_keyed_by_normalised_name():
    plans = plans_by_key(DECK, "Esper Blink", "modern", [FULL, DRAFT])
    assert plans == {arch_key("Izzet Affinity"): True, "boros energy": False}
    assert plans_by_key(DECK, "Boros Energy", "modern", [FULL]) is None      # another deck is loaded
    assert plans_by_key(None, "Esper Blink", "modern", [FULL]) is None


def test_plan_cell_words():
    plans = {"izzet affinity": True, "boros energy": False, "esper blink mirror": True}
    assert plan_cell(plans, "Izzet Affinity")[0] == "yes"
    assert plan_cell(plans, "Boros Energy")[0] == "draft"
    assert plan_cell(plans, "Eldrazi Tron")[0] == "no"
    assert plan_cell(plans, "Esper Blink", "Esper Blink")[0] == "yes"         # saved as "... Mirror"
    assert plan_cell(None, "Izzet Affinity")[0] == "\u2014" and "Load saved deck" in plan_cell(None, "X")[1]


@pytest.fixture
def widget(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])      # keep the reference
    from db.database import init_db
    init_db()       # before the widget: its worker and _seed_matches otherwise race to create the file ("locked")
    from gui.tabs.event_optimizer import EventWidget
    w = EventWidget()
    yield w
    w.cleanup()


def test_table_shows_plan_mirror_and_thin_samples(widget):
    from analysis import tournament as T
    from tests.test_event_optimizer_math import _seed_matches
    _seed_matches([("Rock", "Scissors", 2, 5), ("Rock", "Paper", 30, 30), ("Scissors", "Paper", 30, 30)])
    out = T.rcq_equity("Rock", {"Scissors": 10, "Paper": 10, "Rock": 5}, "modern")
    out["plans"] = {"scissors": True, "paper": False}
    widget._show_results(out)
    t = widget._table
    cells = {t.item(r, 0).text(): (t.item(r, 3).text(), t.item(r, 8).text()) for r in range(t.rowCount())}
    assert cells["Scissors"] == ("44% (7: too few)", "yes")
    assert cells["Paper"][1] == "draft" and "too few" not in cells["Paper"][0]
    assert cells["Rock"] == ("50% mirror", "no")
    out["plan_labels"] = {"scissors": "Hard"}
    widget._show_results(out)
    est = {t.item(r, 0).text(): t.item(r, 4) for r in range(t.rowCount())}
    assert est["Scissors"].text() == "41%" and "marked Hard" in est["Scissors"].toolTip()    # 44% matches = 46% games, -5
    assert est["Paper"].text() == "\u2014" and not t.isColumnHidden(4)                       # no plan: nothing
    out["plans"] = None
    widget._show_results(out)
    assert t.item(0, 8).text() == "\u2014"
    del out["plan_labels"]
    widget._show_results(out)
    assert t.isColumnHidden(4)


def test_verdict_words_and_dead_sideboard_column(widget):
    from analysis import tournament as T
    from tests.test_event_optimizer_math import _seed_matches
    _seed_matches([("Rock", "Scissors", 2, 5), ("Rock", "Paper", 215, 243), ("Scissors", "Paper", 30, 30)])
    out = T.rcq_equity("Rock", {"Scissors": 10, "Paper": 10}, "modern")
    widget._show_results(out)
    t = widget._table
    verdict = {t.item(r, 0).text(): t.item(r, 7).text() for r in range(t.rowCount())}
    assert verdict["Scissors"].endswith("oo few matches")          # 7 matches
    assert verdict["Paper"].lower().endswith("no clear disadvantage")     # 47% of 458: not "Unclear"
    assert t.isColumnHidden(4)                                     # no guide moves any number


def test_open_in_prep_checklist_emits_archetype_and_format(widget):
    got = []
    widget.open_checklist.connect(lambda a, f: got.append((a, f)))
    widget._my_arch.setCurrentText("")
    widget._emit_open_checklist()
    assert got == []                                     # nothing to open without an archetype
    widget._my_arch.setCurrentText("Mono Green Landfall")
    widget._checklist_btn.click()
    assert got == [("Mono Green Landfall", widget._fmt.currentText())]
