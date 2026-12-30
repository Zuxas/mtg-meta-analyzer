"""recent_meta_standings: the current field, widening only when it is thin."""
from datetime import datetime, timedelta

import analysis.win_rates as wr


def _fake(sizes, calls):
    def get(fmt, top=20, since=None, **kw):
        days = None if since is None else round((datetime.now() - since) / timedelta(days=1))
        calls.append(days)
        return [{"archetype": f"D{i}"} for i in range(sizes[days])]
    return get


def test_uses_recent_window_when_it_has_enough(monkeypatch):
    calls = []
    monkeypatch.setattr(wr, "_ban_floor", lambda fmt: None)
    monkeypatch.setattr(wr, "get_meta_standings", _fake({28: 12, 90: 20, None: 20}, calls))
    assert len(wr.recent_meta_standings("standard", top=12)) == 12
    assert calls == [28]


def test_widens_then_falls_back_to_all_time(monkeypatch):
    calls = []
    monkeypatch.setattr(wr, "_ban_floor", lambda fmt: None)
    monkeypatch.setattr(wr, "get_meta_standings", _fake({28: 2, 90: 3, None: 9}, calls))
    assert len(wr.recent_meta_standings("legacy", top=12)) == 9
    assert calls == [28, 90, None]


def test_window_never_reaches_back_past_the_newest_ban(monkeypatch):
    calls = []
    monkeypatch.setattr(wr, "_ban_floor", lambda fmt: datetime.now() - timedelta(days=10))
    monkeypatch.setattr(wr, "get_meta_standings", _fake({10: 12}, calls))
    assert len(wr.recent_meta_standings("modern", top=12)) == 12
    assert calls == [10]            # 28 days asked, 10 days since the ban used
