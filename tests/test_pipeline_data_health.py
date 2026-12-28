"""report_data_health flags a format whose scheduled match source went stale,
so the daily fill output shows a silently-frozen feed instead of printing "ok"
while a source sits dead. describe_recency is stubbed and rec is injected, so
this is pure logic (no DB). Run: python -m pytest tests/test_pipeline_data_health.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analysis.source_recency as sr
from scripts import run_fill_from_prefs as rf


def test_flags_stale_scheduled_source(monkeypatch, capsys):
    monkeypatch.setattr(sr, "describe_recency", lambda fmt, info: [f"{fmt}: {info['diagnosis']}"])
    rec = {
        "standard": {"diagnosis": "source_stale", "stale_sources": ["mtgmelee"]},
        "modern": {"diagnosis": "ok", "stale_sources": []},
    }
    flagged = rf.report_data_health(["standard", "modern"], rec=rec)
    assert flagged == ["standard (mtgmelee)"]
    out = capsys.readouterr().out
    assert "STALE MATCH DATA" in out
    assert "standard (mtgmelee)" in out


def test_format_stale_also_flags(monkeypatch):
    monkeypatch.setattr(sr, "describe_recency", lambda fmt, info: [])
    rec = {"pioneer": {"diagnosis": "format_stale", "stale_sources": ["mtgmelee", "mtgtop8"]}}
    assert rf.report_data_health(["pioneer"], rec=rec) == ["pioneer (mtgmelee, mtgtop8)"]


def test_no_flag_when_ok_or_no_data(monkeypatch, capsys):
    monkeypatch.setattr(sr, "describe_recency", lambda fmt, info: [])
    rec = {
        "modern": {"diagnosis": "ok", "stale_sources": []},
        "pauper": {"diagnosis": "no_data", "stale_sources": []},
    }
    assert rf.report_data_health(["modern", "pauper"], rec=rec) == []
    assert "STALE MATCH DATA" not in capsys.readouterr().out


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))
