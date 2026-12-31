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
