"""A table that sorts while it is being filled moves rows under the loop: Recent Lists lost
every card count that way (2026-12-31). Sorting is switched on after the fill, or off first."""
import ast
import pathlib


def _calls(fn):
    for node in ast.walk(fn):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            yield node.lineno, ast.unparse(node.func.value), node.func.attr, [ast.unparse(a) for a in node.args]


def test_no_table_is_filled_while_sorting_is_on():
    bad = []
    for path in pathlib.Path("gui").rglob("*.py"):
        for fn in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(fn, ast.FunctionDef):
                continue
            on = set()
            for line, obj, name, args in sorted(_calls(fn)):
                if name == "setSortingEnabled":
                    (on.add if args == ["True"] else on.discard)(obj)
                elif name == "setItem" and obj in on:
                    bad.append(f"{path}:{line} {obj}")
    assert not bad, bad


def test_the_inbox_acts_on_the_row_you_see(monkeypatch):
    from PyQt6.QtCore import Qt
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from gui.tabs import puzzles as P
    base = {"arena_match_id": "abc", "game_num": 1, "evidence": None}
    rows = [dict(base, id=1, category="find_lethal", heuristic_score=.9, turn_num=10),
            dict(base, id=2, category="stabilize", heuristic_score=.5, turn_num=9)]
    monkeypatch.setattr(P.db_puzzles, "get_inbox", lambda **k: rows)
    tab = P.PuzzlesTab()
    tab._refresh_inbox()
    tab._inbox_table.sortItems(2, Qt.SortOrder.AscendingOrder)      # turn 9 before turn 10
    tab._inbox_table.setCurrentCell(0, 0)
    assert tab._selected_inbox_row()["id"] == 2 and app


def test_the_inbox_does_not_print_the_solution():
    import json
    from gui.tabs.puzzles import _inbox_position
    ev = json.dumps({"solution_line": ["Secret Card"], "scene": {"you": {"name": "Boros", "life": 12, "hand": [1, 2]},
                                                                 "opp": {"name": "Tron", "life": 7}}})
    text = _inbox_position({"evidence": ev})
    assert text == "Boros at 12 against Tron at 7, 2 cards in hand"


def test_the_ranked_panels_start_at_a_ban_inside_the_window(monkeypatch):
    from datetime import datetime, timedelta
    import analysis.tournament as T
    import analysis.win_rates as W
    from gui.tabs.dashboard import _ban_cut
    ban = datetime.now() - timedelta(days=30)
    monkeypatch.setattr(T, "newest_ban", lambda f: (ban.strftime("%Y-%m-%d"), "x"))
    monkeypatch.setattr(W, "get_meta_standings", lambda **k: [{"appearances": 400}])
    now = datetime.now()
    assert _ban_cut("modern", now - timedelta(weeks=8)).date() == (ban + timedelta(days=1)).date()
    assert _ban_cut("modern", now - timedelta(weeks=2)) is None and _ban_cut("modern", None) is None
    monkeypatch.setattr(W, "get_meta_standings", lambda **k: [{"appearances": 40}])
    assert _ban_cut("modern", now - timedelta(weeks=8)) is None
