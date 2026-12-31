"""Bookmark delete asks first; a puzzle with no question or answer is not saved. No database is touched."""
import types


def test_puzzle_needs_question_and_solution(monkeypatch):
    import PyQt6.QtWidgets as QW
    from gui.widgets import puzzle_author_dialog as PA
    warned, saved = [], []
    monkeypatch.setattr(QW.QMessageBox, "warning", staticmethod(lambda *a: warned.append(a[1])))
    box = lambda t: types.SimpleNamespace(text=lambda: t, toPlainText=lambda: t)
    d = types.SimpleNamespace(_question_edit=box("Find lethal"), _solution_edit=box("  "),
                              _save_and_return_id=lambda: saved.append(1), accept=lambda: saved.append("closed"))
    PA.PuzzleAuthorDialog._on_save(d)
    assert warned == ["Not saved"] and saved == []
    d._solution_edit = box("Attack with everything")
    PA.PuzzleAuthorDialog._on_save(d)
    assert saved == [1, "closed"]


def test_bookmark_delete_asks_first(monkeypatch):
    import PyQt6.QtWidgets as QW
    from PyQt6.QtCore import Qt
    from gui.tabs import knowledge_base as KB
    started = []
    monkeypatch.setattr(KB, "DataLoadWorker", lambda f: started.append(f))
    monkeypatch.setattr(QW.QMessageBox, "question", staticmethod(lambda *a: QW.QMessageBox.StandardButton.No))
    item = types.SimpleNamespace(text=lambda: "My guide",
                                 data=lambda role: "bookmark" if role != Qt.ItemDataRole.UserRole else "http://x")
    tab = types.SimpleNamespace(_table=types.SimpleNamespace(selectedItems=lambda: [1], currentRow=lambda: 0,
                                                             item=lambda r, c: item), _workers=[])
    KB.KnowledgeBaseTab._delete_selected(tab)
    assert started == []


def test_replay_timeline_has_no_stale_turn_before_turn_one():
    from gui.replay_view_model import build_timeline_tree
    ev = lambda g, t, seat=1: {"game_num": g, "turn_num": t, "active_seat": seat, "phase": None, "kind": "zone", "seq": 0}
    tree = build_timeline_tree([ev(1, 0, None), ev(1, 1), ev(1, 14, 2), ev(2, 14, 2), ev(2, 1, 2), ev(2, 2)], 1, 2, "Opp")
    assert [t["label"] for t in tree[0]["children"]] == ["Before turn 1", "Turn 1 \u2014 You", "Turn 14 \u2014 Opp"]
    assert [t["label"] for t in tree[1]["children"]] == ["Before turn 1", "Turn 1 \u2014 Opp", "Turn 2 \u2014 You"]
    # a log cut off mid-game (no turn 1) keeps its real turn numbers
    assert build_timeline_tree([ev(1, 5)], 1, 2, "Opp")[0]["children"][0]["label"] == "Turn 5 \u2014 You"


def test_replay_zone_changes_say_what_moved():
    from gui.replay_view_model import event_summary, jump_to_targets
    z = lambda **k: dict({"kind": "zone_change"}, **k)
    assert event_summary(z(card_name="Lively Dirge", details={"category": "Discard"})) == "Discard: Lively Dirge"
    assert event_summary(z(board_diff=[{"card": None, "to": "stack"}])) == "Ability \u2192 stack"
    assert event_summary(z(board_diff=[{"card": "Swamp", "to": "battlefield"}])) == "Swamp \u2192 battlefield"
    assert event_summary(z(board_diff=[{"card": None, "to": "hand"}] * 7)) == "7 cards \u2192 hand"
    assert event_summary(z()) == "Board update"
    meta = {"key_events_by_turn": [{"turn": 14, "kind": "concede", "actor": "opp", "seq": 5},
                                   {"turn": 11, "kind": "concede", "actor": "opp", "seq": 9}]}
    evs = [{"seq": 5, "game_num": 1}, {"seq": 9, "game_num": 2}]
    assert [t["label"] for t in jump_to_targets(meta, evs)] == ["G1 T14 Concede (opp)", "G2 T11 Concede (opp)"]
    assert [t["label"] for t in jump_to_targets(meta)] == ["T14 Concede (opp)", "T11 Concede (opp)"]


def test_match_history_shows_all_when_a_deck_has_no_ranked_matches(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    _app = QApplication.instance() or QApplication([])
    import db.match_log as DM
    from gui.widgets.deck_match_history import DeckMatchHistory
    rows = [{"id": 1, "event_name": "RCQ at the store", "result": "win", "opp_deck": "X", "event_date": "2026-12-01"}]
    monkeypatch.setattr(DM, "get_matches", lambda **k: rows)
    monkeypatch.setattr(DeckMatchHistory, "_render_mulligans", lambda self, *a: None)   # reads the database
    w = DeckMatchHistory()
    assert w._filter.currentData() == "ranked"
    w.set_deck(5)
    assert w._filter.currentData() == "all" and "No matches" not in w._summary.text()


def test_matchup_header_breaks_a_long_name_over_two_lines():
    from gui.tabs.heatmap_tab import two_line_header

    class M:                                    # 6 px a letter
        def horizontalAdvance(self, s): return 6 * len(s)
    assert two_line_header("Dimir Midrange", M(), 60) == "Dimir\nMidrange"
    assert two_line_header("Mono Blue Belcher", M(), 60) == "Mono Blue\nBelcher"
    assert two_line_header("Affinity", M(), 30) is None            # one word
    assert two_line_header("Dimir Midrange", M(), 40) is None      # "Midrange" alone is too wide
