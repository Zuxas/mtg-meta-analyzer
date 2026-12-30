"""format_events.json carries the ban dates the Event Optimizer dates its results against."""
import json
import os

from analysis.tournament import newest_ban

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_file_is_valid_and_sorted():
    with open(os.path.join(ROOT, "format_events.json"), encoding="utf-8") as f:
        data = json.load(f)
    for fmt, rows in data.items():
        dates = [e["date"] for e in rows]
        assert dates == sorted(dates), fmt
        assert all({"date", "type", "name", "short"} <= set(e) for e in rows), fmt


def test_newest_ban_per_format():
    assert newest_ban("modern")[0] >= "2026-11-30"
    assert newest_ban("Standard")[0] >= "2026-08-10"
    assert newest_ban("no-such-format") is None
