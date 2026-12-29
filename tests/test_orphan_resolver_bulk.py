import os
import sqlite3

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication, QMessageBox


def test_attach_all_from_event(monkeypatch):
    """92 untagged Arena matches took 92 clicks; one event can be attached at once."""
    app = QApplication.instance() or QApplication([])
    import gui.widgets.orphan_resolver as mod

    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE match_log (id INTEGER PRIMARY KEY, event_date TEXT, event_name TEXT, "
                "format TEXT, my_deck TEXT, opp_deck TEXT, result TEXT, my_deck_id INTEGER, "
                "my_variant_hash TEXT, backfill_status TEXT)")
    rows = [("2026-12-28", "Traditional_Ladder", "standard"), ("2026-12-28", "Traditional_Ladder", "standard"),
            ("2026-12-27", "Traditional_Ladder", "standard"),
            ("2026-12-26", "Traditional_Ladder", "modern"), ("2026-12-25", "Other", "standard")]
    con.executemany("INSERT INTO match_log (event_date, event_name, format, my_deck, opp_deck, result, "
                    "backfill_status) VALUES (?, ?, ?, '', '', 'win', 'orphan')", rows)
    monkeypatch.setattr(mod, "get_connection", lambda: con)
    monkeypatch.setattr(mod, "get_decks", lambda: [{"id": 7, "name": "Deck", "archetype": "A"}])
    monkeypatch.setattr(mod, "upsert_variant", lambda **kw: "h")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)

    dlg = mod.OrphanResolverDialog()
    assert dlg._attach_event_btn.text() == "Attach all 2 from this event"
    dlg._on_attach_event()
    tagged = con.execute("SELECT event_date FROM match_log WHERE my_deck_id = 7 ORDER BY 1").fetchall()
    assert [r[0] for r in tagged] == ["2026-12-28", "2026-12-28"]      # same event, format AND date only
    assert len(dlg._queue) == 2 and dlg._current["event_date"] == "2026-12-27"
    assert app is not None
