"""Event types: what counts as Magic Online, and that a scrape cannot blank a stored type."""
from scrapers.challenges import classify_event_type as f


def test_mtgo_events():
    assert f("MTGO Challenge 64") == "mtgo_challenge_64"
    assert f("MTGO Challenge 32") == f("MTGO Challenge 16") == f("MTGO Showcase Challenge") == "mtgo_challenge_32"
    assert f("MTGO League") == "mtgo_league" and f("MTGO Preliminary") == "mtgo_preliminary"
    for name in ("MTGO Last Chance", "MTGO RC Super Qualifier", "MTGO Showcase Qualifier",
                 "MTGO Championship Week Finals", "Magic Online Champions Showcase"):
        assert f(name) == "mtgo_other", name


def test_paper_events():
    for name in ("RCQ", "FNM", "Store Championship", "Hareruya Cup", "Event", "", None,
                 "MtgOnes Thursday Event", "Thursday Night Event - MTGONES"):
        assert f(name) == "paper", name


def test_leagues_by_source():
    # Other sources call Magic Online leagues "Modern League"; without a source the old rule holds.
    assert f("Modern League") == f("MTGO League") == f("Modern League", source="mtgdecks") == "mtgo_league"
    assert f("Pioneer Preliminary") == "mtgo_preliminary"
    # mtgtop8 says "MTGO League" for the online one; its other leagues are paper stores.
    assert f("MTGO League", source="mtgtop8") == "mtgo_league"
    assert f("Modern Challenge 32") == "mtgo_challenge_32" and f("MTGO Challenge 64", source="mtgtop8") == "mtgo_challenge_64"
    for name in ("League Cologne", "Merlion League: Week 7", "MTGones League 6 - Day 12", "Weekly League",
                 "Eternal Challenge 38", "LDXP SEA26 - Challenge", "Challenger #2 - Infinity420"):
        assert f(name, source="mtgtop8") == "paper", name
    assert f("MTGO Last Chance", source="mtgtop8") == "mtgo_other"


def test_a_paper_store_league_still_has_no_bracket():
    """Typed paper, but the bracket inference must go on skipping it (Swiss only)."""
    import inspect
    import scrapers.mtgmelee_scraper as m
    src = inspect.getsource(m)
    assert src.count('classify_event_type(r["name"] or "") in NO_BRACKET_TYPES') == 1
    assert src.count('or classify_event_type(r["name"] or "") in ("mtgo_league", "mtgo_preliminary")') == 1


def test_upsert_keeps_a_stored_type_when_the_caller_has_none(tmp_path, monkeypatch):
    import sqlite3
    import db.database as d
    con = sqlite3.connect(":memory:")
    con.row_factory = sqlite3.Row
    con.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, source TEXT, source_id TEXT, name TEXT, date TEXT, "
                "format TEXT, url TEXT, event_type TEXT, event_fingerprint TEXT, event_fingerprint_cs TEXT, "
                "UNIQUE(source, source_id))")

    class _Ctx:
        def __enter__(self): return con
        def __exit__(self, *a): return False
    monkeypatch.setattr(d, "get_connection", lambda *a, **k: _Ctx())
    d.upsert_event("mtgtop8", "1", "MTGO League", "2026-12-01", "modern", "u", event_type="mtgo_league")
    d.upsert_event("mtgtop8", "1", "MTGO League", "2026-12-01", "modern", "u")            # no type given
    assert con.execute("SELECT event_type FROM events").fetchone()[0] == "mtgo_league"
    d.upsert_event("mtgtop8", "1", "MTGO League", "2026-12-01", "modern", "u", event_type="paper")
    assert con.execute("SELECT event_type FROM events").fetchone()[0] == "paper"          # a given type still wins
