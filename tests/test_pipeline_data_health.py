"""report_data_health flags a format whose scheduled source went stale, so the
daily fill output shows a silently-frozen feed instead of printing "ok". It
covers BOTH match and event sources (the banner reads "STALE SOURCE DATA"), and
the reporter must never raise into the pipeline. describe_recency is stubbed and
rec is injected -> pure logic, no DB.
Run: python -m pytest tests/test_pipeline_data_health.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analysis.source_recency as sr
from scripts import run_fill_from_prefs as rf


def test_flags_stale_match_source(monkeypatch, capsys):
    monkeypatch.setattr(sr, "describe_recency", lambda fmt, info: [f"{fmt}: {info['diagnosis']}"])
    rec = {
        "standard": {"diagnosis": "source_stale", "stale_sources": ["mtgmelee"]},
        "modern": {"diagnosis": "ok", "stale_sources": []},
    }
    flagged = rf.report_data_health(["standard", "modern"], rec=rec)
    assert flagged == ["standard (mtgmelee)"]
    out = capsys.readouterr().out
    assert "STALE SOURCE DATA" in out
    assert "standard (mtgmelee)" in out


def test_flags_stale_event_source_with_fresh_matches(monkeypatch, capsys):
    # F1 (Tom): a stale EVENT source must still warn, but as a source issue --
    # not mislabelled as stale MATCH data while matches are fresh.
    monkeypatch.setattr(sr, "describe_recency", lambda fmt, info: [])
    rec = {"modern": {"diagnosis": "source_stale", "stale_sources": ["mtgtop8"]}}
    flagged = rf.report_data_health(["modern"], rec=rec)
    assert flagged == ["modern (mtgtop8)"]
    out = capsys.readouterr().out
    assert "STALE SOURCE DATA" in out
    assert "STALE MATCH DATA" not in out


def test_format_stale_lists_all_stale_sources(monkeypatch):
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
    assert "STALE SOURCE DATA" not in capsys.readouterr().out


def test_reporter_never_raises_into_pipeline(monkeypatch, capsys):
    # The reporter must swallow its own failure so the daily fill is never
    # broken by a health report (the guarantee behind the main() try/except).
    def boom(*a, **k):
        raise RuntimeError("recency blew up")
    monkeypatch.setattr(sr, "source_recency", boom)
    assert rf.report_data_health(["standard"]) == []   # rec=None -> calls source_recency
    assert "skipped" in capsys.readouterr().out


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))
