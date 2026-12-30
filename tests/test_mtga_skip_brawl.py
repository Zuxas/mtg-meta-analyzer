"""The Arena import leaves Brawl games out (scrapers.mtga_log_parser)."""
import sqlite3

from scrapers import mtga_log_parser as p


def test_is_brawl():
    assert p.is_brawl("MWM_SlowStartBrawl_20261229") and p.is_brawl("Play_Brawl_Historic")
    assert not p.is_brawl("Traditional_Ladder") and not p.is_brawl("") and not p.is_brawl(None)


def test_brawl_matches_are_not_saved(monkeypatch):
    """A Brawl match reaches neither the deck classifier nor the match log."""
    import db.match_log as ml
    import db.database as dbm
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE match_log (arena_match_id TEXT)")

    class _Ctx:
        def __enter__(self): return con
        def __exit__(self, *a): return False
    monkeypatch.setattr(dbm, "get_connection", lambda *a, **k: _Ctx())
    monkeypatch.setattr(ml, "_ensure_table", lambda: None)
    monkeypatch.setattr(p, "_ensure_arena_match_id_column", lambda: None)
    saved = []
    monkeypatch.setattr(ml, "resolve_and_save", lambda **kw: saved.append(kw["event_name"]) or 1)
    base = {"date": "2026-12-29", "my_mulligans": {}, "bo3": False, "deck_card_ids": [],
            "match_result": "win", "play_draw": "play", "opponent": "x",
            "g1_result": "W", "g2_result": "", "g3_result": ""}
    n = p.save_matches_to_db([
        {**base, "match_id": "a", "event_name": "MWM_SlowStartBrawl_20261229"},
        {**base, "match_id": "b", "event_name": "Traditional_Ladder"},
    ])
    assert n == 1 and saved == ["Traditional_Ladder"]
