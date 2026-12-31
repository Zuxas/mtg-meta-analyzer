"""Arena import: a match is filed under the format of its event, not the caller's."""
import sqlite3

from scrapers import mtga_log_parser as p


def test_arena_format_reads_the_event_name():
    f = p.arena_format
    for ev in ("Traditional_Ladder", "Ladder", "Ranked", "Constructed_BestOf3", "Play", "Standard Event",
               "Traditional Event", "Ranked (Bo3)"):
        assert f(ev, "modern") == "standard", ev
    assert f("Traditional_Explorer_Ladder", "standard") == f("Traditional_Explorer_Play", "modern") == "pioneer"
    assert f("MWM_Historic_20260929", "standard") == "historic"
    assert f("Alchemy_Ladder", "standard") == "alchemy" and f("Timeless_Play", "standard") == "timeless"
    for ev in ("TradDraft_FRA_20260929", "Premier Draft", "Quick Draft", "ArenaDirect_HOB_Collector_Sealed_20260814"):
        assert f(ev, "standard") == "limited", ev
    for ev in ("Direct Game (Bo1)", "Direct Game (Bo3)", "Bot Match", "MWM_Something_New", "", None):
        assert f(ev, "pioneer") == "pioneer", ev          # the event does not say: the caller's format stands


def test_saved_rows_carry_the_event_format(monkeypatch):
    import db.match_log as ml
    import db.database as dbm
    import analysis.my_deck_classifier as mdc
    import analysis.auto_save_deck as asd
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE match_log (arena_match_id TEXT)")

    class _Ctx:
        def __enter__(self): return con
        def __exit__(self, *a): return False
    monkeypatch.setattr(dbm, "get_connection", lambda *a, **k: _Ctx())
    monkeypatch.setattr(ml, "_ensure_table", lambda: None)
    monkeypatch.setattr(p, "_ensure_arena_match_id_column", lambda: None)
    saved, classified, created = {}, [], []
    monkeypatch.setattr(ml, "resolve_and_save",
                        lambda **kw: saved.__setitem__(kw["arena_match_id"], (kw["format_name"], kw["my_deck_id"])) or 1)
    monkeypatch.setattr(mdc, "classify_my_deck", lambda ids, fmt: classified.append(fmt))
    monkeypatch.setattr(asd, "find_or_create_deck", lambda ids, fmt, cat, **kw: created.append(fmt) or 99)
    base = {"date": "2026-12-29", "my_mulligans": {}, "bo3": False, "deck_card_ids": [1, 2, 3],
            "match_result": "win", "play_draw": "play", "opponent": "x",
            "g1_result": "W", "g2_result": "", "g3_result": ""}
    n = p.save_matches_to_db([
        {**base, "match_id": "a", "event_name": "Traditional_Ladder"},
        {**base, "match_id": "b", "event_name": "Traditional_Explorer_Ladder"},
        {**base, "match_id": "c", "event_name": "TradDraft_FRA_20260929"},
        {**base, "match_id": "d", "event_name": "Direct Game (Bo3)"},
    ], format_name="modern")
    assert n == 4
    assert saved == {"a": ("standard", 99), "b": ("pioneer", 99), "c": ("limited", None), "d": ("modern", 99)}
    assert classified == created == ["standard", "pioneer", "modern"]     # no deck is made from a draft pool
