"""Two mistakes that Qt does not report as errors."""
import ast
import re
from pathlib import Path

GUI = Path(__file__).resolve().parent.parent / "gui"


def test_no_doubled_brace_reaches_a_stylesheet():
    """`f"... {{ a; " "b; }}"`: the second piece is not an f-string, so "}}" stays doubled and
    Qt drops the whole style ("Could not parse stylesheet"), which left buttons unstyled."""
    bad = []
    for path in GUI.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.JoinedStr) and any(
                    isinstance(v, ast.Constant) and re.search(r"[{]{2}|[}]{2}", str(v.value)) for v in node.values):
                bad.append(f"{path.name}:{node.lineno}")
    assert not bad, bad


def test_long_tables_are_emptied_before_a_refill():
    """Refilling laid-out rows is quadratic with ResizeToContents columns (300 rows: 9 s)."""
    long_lists = {"match_log.py": 1, "card_browser.py": 1, "event_finder_tab.py": 1, "event_hub_tab.py": 2,
                  "ladder_meta.py": 3, "knowledge_base.py": 1, "search.py": 1, "dashboard.py": 3}
    for path in GUI.rglob("*.py"):
        if path.name in long_lists:
            code = path.read_text(encoding="utf-8")
            pairs = re.findall(r"(\S+)\.setRowCount\(0\).*\n\s*\1\.setRowCount\(len\(", code)
            assert len(pairs) >= long_lists[path.name], (path.name, len(pairs))


def test_event_hub_calendar_puts_every_day_under_its_weekday():
    from datetime import date
    from gui.tabs.event_hub_tab import DAYS_OF_WEEK, month_weeks
    assert DAYS_OF_WEEK[0].startswith("Sun")
    assert month_weeks(2026, 12)[0] == [0, 0, 1, 2, 3, 4, 5] and month_weeks(2026, 12)[1][0] == 6
    for month in range(1, 13):
        weeks = month_weeks(2027, month)
        for week in weeks:
            for col, day in enumerate(week):
                assert not day or (date(2027, month, day).weekday() + 1) % 7 == col
        days = [d for w in weeks for d in w if d]
        assert days == sorted(days) and len(days) >= 28
