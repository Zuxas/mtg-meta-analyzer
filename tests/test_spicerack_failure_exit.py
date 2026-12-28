"""#73: a failed Spicerack fetch exits non-zero instead of reading as 'no events'."""
import sys
import urllib.error

import pytest

from scrapers import spicerack_scraper as sp


def test_fetch_failure_raises_and_main_exits_nonzero(monkeypatch):
    def boom(*a, **k):
        raise urllib.error.URLError("timed out")
    monkeypatch.setattr(sp, "_get_json", boom)
    with pytest.raises(urllib.error.URLError):
        sp.fetch_tournaments("modern")
    monkeypatch.setattr(sys, "argv", ["spicerack", "--format", "modern", "--dry-run"])
    with pytest.raises(SystemExit) as e:
        sp.main()
    assert e.value.code                     # non-zero / message, not a silent 0


def test_empty_result_is_still_success(monkeypatch):
    monkeypatch.setattr(sp, "_get_json", lambda *a, **k: [])
    monkeypatch.setattr(sys, "argv", ["spicerack", "--format", "modern", "--dry-run"])
    sp.main()                               # no SystemExit


def test_import_migrates_an_old_schema_before_writing(monkeypatch):
    # Codex round 2: the CLI write path hit `no column named source_archetype`
    # on a pre-#73 DB. conftest points DB_PATH at a tmp file.
    import db.database as dbm
    dbm.init_db()
    c = dbm.get_connection()
    c.execute("ALTER TABLE decks DROP COLUMN source_archetype")
    c.commit(); c.close()
    t = {"TID": 1, "tournamentName": "RCQ Test", "players": 64, "startDate": 1764000000,
         "bracketUrl": "b", "standings": [{"name": "p1", "decklist": "https://moxfield.com/decks/abc"}]}
    monkeypatch.setattr(sp, "_get_json", lambda *a, **k: [t])
    monkeypatch.setattr(sp, "fetch_moxfield_deck", lambda url: ({"Island": 60}, {}))
    monkeypatch.setattr(sp, "REQUEST_DELAY", 0)
    monkeypatch.setattr(sys, "argv", ["spicerack", "--format", "modern"])
    sp.main()                                               # no SystemExit
    c = dbm.get_connection()
    assert c.execute("SELECT COUNT(*) FROM decks").fetchone()[0] == 1
    c.close()


def test_dry_run_does_not_touch_the_db(monkeypatch):
    import db.database as dbm
    monkeypatch.setattr(dbm, "init_db", lambda: (_ for _ in ()).throw(AssertionError("init_db on dry run")))
    t = {"TID": 2, "tournamentName": "RCQ", "players": 64, "standings": []}
    monkeypatch.setattr(sp, "_get_json", lambda *a, **k: [t])
    monkeypatch.setattr(sys, "argv", ["spicerack", "--format", "modern", "--dry-run"])
    sp.main()
