"""Synthetic-row tests for the Prep Checklist's table-filling slots.

These slots run inside Qt signal delivery: an exception there takes the tab down
(pass 98 shipped one). Every branch that a row can take is exercised here.
"""
import pytest


@pytest.fixture
def tab(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QWidget
    app = QApplication.instance() or QApplication([])   # keep the reference: an unnamed one is collected and Qt aborts
    import gui.tabs.prep_checklist as P
    cls = next(getattr(P, n) for n in dir(P)
               if isinstance(getattr(P, n), type) and issubclass(getattr(P, n), QWidget)
               and hasattr(getattr(P, n), "_load_register"))
    t = cls()                       # never shown: no worker starts
    yield t
    t.cleanup()


VENUE = {"paper": {"izzet affinity": 0.098, "boros energy": 0.093}, "online": {"izzet affinity": 0.08},
         "paper_lists": 399, "online_lists": 867, "window": "since the 2026-11-30 ban", "date": "2026-11-30"}
SPREAD = {"events": 76, "by_deck": {"izzet affinity": 26, "boros energy": 27}, "window": "since the 2026-11-30 ban"}


def _opp(opp="Izzet Affinity", **kw):
    r = {"opp": opp, "meta_share": 0.098, "ban_shift": 3.3,
         "ban_meta": {"date": "2026-11-30", "lists_now": 1266, "lists_before": 900},
         "real_wr": 0.33, "real_sample": 203, "src": "real", "p_wr": None, "p_n": 0, "p_since": (0, 0),
         "has_plan": False, "plan": None, "draft": False, "pre_ban": True, "venue": VENUE, "week": {},
         "scope": None, "paper_first": True, "shape": ("short", "long"), "seats": False,
         "spread": SPREAD, "all_share": 0.09}
    r.update(kw)
    return r


def _cells(tab):
    t = tab._table
    return [[(t.item(r, c).text() if t.item(r, c) else "") for c in range(t.columnCount())]
            for r in range(t.rowCount())]


def test_opponent_table_takes_every_kind_of_row(tab):
    plan = {"opponent_archetype": "Boros Energy", "play_in": ["A"], "play_out": ["B"],
            "draw_in": ["A"], "draw_out": ["B"], "notes": "", "difficulty": "Medium"}
    rows = [
        _opp(),                                                                     # no plan, big pre-ban sample
        _opp("Boros Energy", has_plan=True, plan=plan, real_sample=5, real_wr=0.4),  # plan, small sample
        _opp("Rakdos Delirium", draft=True, plan={"opponent_archetype": "Rakdos Delirium", "play_in": ["A"],
                                                  "play_out": []}, real_sample=0, real_wr=None,
             ban_shift="new", pre_ban=False, spread={}, venue={}),                   # draft, no results, new deck
        _opp("Domain Zoo", pre_ban=False, paper_first=False, ban_shift=None, ban_meta=None,
             p_wr=0.5, p_n=4, p_since=(2, 2), src="mtgdecks"),                       # own matches, scraped number
    ]
    tab._on_data(rows)
    cells = _cells(tab)
    assert [c[0] for c in cells] == ["Izzet Affinity", "Boros Energy", "Rakdos Delirium", "Domain Zoo"]
    assert "26 events" in cells[0][1]
    assert "too few" in cells[1][2] or "too few" in "".join(cells[1])


def test_opponent_table_with_match_seats(tab):
    tab._on_data([_opp(seats=True, paper_first=False, venue={}, spread={})])
    assert "match seats" in tab._ban_lbl.text()
    assert tab._rows and "match seats" in tab._above        # what Export summary writes


def _deck(**kw):
    r = {"field_weighted_wr": 0.52, "observed_share": 0.80, "own": (3, 2),
         "rows": [{"share": 0.5, "sample_n": 200, "pre_board_wr": 0.5, "source": "paper"}],
         "worst": [{"opponent": "Jund Sacrifice", "post_board_wr": 0.40, "share": 0.10}],
         "ban_ev": None, "plans_cov": (2, 12, 0.16), "tested": None, "robust": {}, "plan_issues": []}
    r.update(kw)
    return r


def test_deck_table_plain_layout_with_and_without_broken_plans(tab):
    tab._on_register([(1, "Izzet Prowess", _deck(plan_issues=[("Rhythm", ["takes out X, which is not in the main deck"])])),
                      (2, "Dimir Aggro", _deck(observed_share=0.30))])
    reg = tab._reg
    names = [reg.item(r, 0).text() for r in range(reg.rowCount())]
    assert any("1 plan cannot be done with this 75" in n for n in names)
    assert reg.horizontalHeaderItem(1).text() == "Win rate vs field"
    assert any("Jund Sacrifice" in reg.item(r, 3).text() for r in range(reg.rowCount()))
    assert any(reg.item(r, 1).text() == "not enough data" for r in range(reg.rowCount()))


def test_ready_column_follows_the_deck_table_when_it_arrives_second(tab):
    """Opponent table first (LOW PRIO), then the deck table says the deck is top-5 in
    every field reading and never played: the Ready cell becomes GAP."""
    tab._current_deck = {"id": 7, "name": "Esper Blink", "format": "modern"}
    tab._on_data([_opp("Dimir Midrange", meta_share=0.048), _opp("Boros Energy")])
    assert tab._table.item(0, 5).text() == "LOW PRIO"
    tab._on_register([(7, "Esper Blink", _deck(robust={"per": [("a", 0.4, 0.0), ("b", 0.4, 0.0)],
                                                       "always_untested": ["Dimir Midrange"], "moves": []}))])
    assert tab._table.item(0, 5).text() == "GAP" and "top 5" in tab._table.item(0, 5).toolTip()
    assert tab._table.item(1, 5).text() == "GAP"       # 9.8%, no plan: unchanged


def test_row_click_fills_the_practice_card(tab, monkeypatch):
    """`_on_row_changed` with a plan (found under a short saved name), with a plan that
    cannot be done, and without a plan. No database: plans and the opponent's list are stubbed."""
    import db.saved_decks as sd
    import gui.tabs.prep_checklist as P
    plans = [{"opponent_archetype": "Affinity", "play_in": ["Wrath", "Wrath"], "play_out": ["Push", "Push"]},
             {"opponent_archetype": "Boros Energy", "play_in": ["Wrath"], "play_out": ["Not In Deck"]}]
    monkeypatch.setattr(sd, "get_sb_plans", lambda _id: plans)
    monkeypatch.setattr(P, "_opp_list_html", lambda fmt, opp, has_plan=False: "<p>THEIR LIST</p>")
    tab._current_deck = {"id": 7, "name": "Esper Blink", "format": "modern",
                         "mainboard": {"Push": 4}, "sideboard": {"Wrath": 2}}
    tab._on_data([_opp("Izzet Affinity", has_plan=True, plan=plans[0]),
                  _opp("Boros Energy", has_plan=True, plan=plans[1]),
                  _opp("Dimir Midrange", meta_share=0.048)])
    tab._on_row_changed(0)
    text = tab._plan_view.toPlainText()
    assert "PLAN SET" in text and "Still open: play it since the ban." in text
    assert "Wrath" in text and "THEIR LIST" in text and "cannot be done" not in text
    tab._on_row_changed(1)
    assert "This plan cannot be done with the saved 75" in tab._plan_view.toPlainText()
    tab._on_row_changed(2)
    text = tab._plan_view.toPlainText()
    assert "No sideboard plan for Dimir Midrange" in text and "write a sideboard plan" in text
    tab._on_row_changed(-1)                 # nothing selected: no error, pane unchanged
    assert "Dimir Midrange" in tab._plan_view.toPlainText()


def test_checklist_opens_for_an_archetype_without_a_saved_deck(tab, monkeypatch):
    """A typed archetype becomes an entry of the deck box and flows through the same
    code with no deck id: no plans are read, the practice card still works."""
    import db.saved_decks as sd
    import gui.tabs.prep_checklist as P
    assert P.pseudo_deck("  ", "standard") is None and P.pseudo_deck("X", "vintage") is None
    d = P.pseudo_deck("mono green landfall", "Standard")
    assert d["id"] is None and d["format"] == "standard" and d["name"].endswith("[standard]  (no saved deck)")

    opened = []
    monkeypatch.setattr(tab, "_refresh_checklist", lambda: opened.append(tab._current_deck))
    monkeypatch.setattr(sd, "get_sb_plans", lambda _id: (_ for _ in ()).throw(AssertionError("no plans without a deck")))
    monkeypatch.setattr(P, "_opp_list_html", lambda fmt, opp, has_plan=False: "<p>THEIR LIST</p>")
    n = tab._deck_combo.count()
    assert tab.open_archetype("Mono Green Landfall", "standard") and not tab.open_archetype("", "standard")
    assert tab._deck_combo.count() == n + 1 and "(no saved deck)" in tab._deck_combo.currentText()
    assert opened and opened[-1]["id"] is None and opened[-1]["archetype"]
    tab.open_archetype("Mono Green Landfall", "standard")            # again: no second entry
    assert tab._deck_combo.count() == n + 1
    tab._on_data([_opp("Azorius Momo", meta_share=0.113)])
    tab._on_row_changed(0)
    text = tab._plan_view.toPlainText()
    assert "No sideboard plan for Azorius Momo" in text and "THEIR LIST" in text
    assert "save your 75 in My Decks first" in text


def test_open_for_prefers_the_saved_deck(tab, monkeypatch):
    import gui.tabs.prep_checklist as P
    decks = [{"id": 1, "name": "A", "archetype": "Boros Energy", "format": "modern"},
             {"id": 2, "name": "B", "archetype": "Esper Blink", "format": "modern"},
             {"id": 3, "name": "C", "archetype": "Esper Blink", "format": "legacy"}]
    assert P.saved_deck_index(decks, "esper blink", "Modern") == 1
    assert P.saved_deck_index(decks, "Esper Blink", "standard") is None
    assert P.saved_deck_index(decks, "", "modern") is None and P.saved_deck_index([], "X", "modern") is None

    monkeypatch.setattr(tab, "_refresh_checklist", lambda: None)
    tab._decks = decks
    tab._deck_combo.blockSignals(True); tab._deck_combo.clear()
    tab._deck_combo.addItems(["-- pick a saved deck --", "A  [modern]", "B  [modern]", "C  [legacy]"])
    tab._deck_combo.blockSignals(False)
    assert tab.open_for("Esper Blink", "modern") == "B  [modern]" and tab._current_deck["id"] == 2
    text = tab.open_for("Mono Green Landfall", "standard")
    assert "(no saved deck)" in text and tab._current_deck["id"] is None
    assert tab.open_for("", "standard") == ""


def test_open_in_optimizer_emits_the_current_deck(tab, monkeypatch):
    got = []
    tab.open_optimizer.connect(got.append)
    tab._current_deck = None
    tab._optimizer_btn.click()
    assert got == []                                   # no deck, nothing to open
    monkeypatch.setattr(tab, "_refresh_checklist", lambda: None)
    assert tab.open_archetype("Mono Green Landfall", "standard")
    tab._optimizer_btn.click()
    assert got[-1]["id"] is None and got[-1]["format"] == "standard"
    saved = {"id": 7, "name": "X", "archetype": "Esper Blink", "format": "modern"}
    tab._current_deck = saved
    tab._optimizer_btn.click()
    assert got[-1] is saved


def test_last_typed_archetype_is_remembered(monkeypatch, tmp_path):
    import gui.state as S
    import gui.tabs.prep_checklist as P
    from gui.state_keys import PREP_LAST_ARCHETYPE
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    monkeypatch.setattr(S, "PREFERENCES_PATH", tmp_path / "preferences.json")
    monkeypatch.setattr("gui.state.UIState._instance", None)
    monkeypatch.setattr(P.PrepChecklistTab, "_refresh_checklist", lambda self: None)
    monkeypatch.setattr(P.PrepChecklistTab, "_load_decks", lambda self: None)
    first = P.PrepChecklistTab()
    assert first._arch_edit.text() == ""
    assert first.open_archetype("Mono Green Landfall", "standard")
    assert not first.open_archetype("", "standard")           # a miss does not overwrite it
    S.UIState.instance().flush()
    monkeypatch.setattr("gui.state.UIState._instance", None)   # a restart: read the file again
    second = P.PrepChecklistTab()
    assert second._arch_edit.text() == S.UIState.instance().get(PREP_LAST_ARCHETYPE)["archetype"]
    assert second._arch_fmt.currentText() == "standard"
    assert second._deck_combo.currentIndex() <= 0             # restored into the box, not opened
    S.UIState.instance().set(PREP_LAST_ARCHETYPE, "junk")     # a bad value is ignored
    assert P.PrepChecklistTab()._arch_edit.text() == ""
