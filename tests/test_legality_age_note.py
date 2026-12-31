"""Deck Analyzer legality check: old card data cannot confirm 'legal'."""
from datetime import date

from gui.tabs.deck_analyzer import legality_age_note

TODAY = date(2026, 12, 30)


def test_note_only_when_the_data_is_old():
    assert legality_age_note("2026-12-20T08:00:00", TODAY) == ""
    assert legality_age_note("2026-11-30", TODAY) == ""                       # 30 days: still recent
    note = legality_age_note("2026-03-20T05:27:31.586306", TODAY)
    assert "goes back to 2026-03-20" in note and "banned list" in note
    assert legality_age_note(None, TODAY) == legality_age_note("", TODAY) == legality_age_note("soon", TODAY) == ""


def _tab(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import gui.tabs.deck_analyzer as D
    monkeypatch.setattr(D.DeckAnalyzerTab, "_refresh_archetypes", lambda self: None)
    return app, D.DeckAnalyzerTab()


def test_clean_result_on_old_data_is_not_called_legal(monkeypatch):
    app, tab = _tab(monkeypatch)
    tab._show_legality({"issues": [], "main_count": 60, "side_count": 15, "fmt": "modern", "oldest": "2026-03-20"})
    text = tab._legality_summary.text()
    assert "No issues found for modern" in text and "goes back to 2026-03-20" in text and "\u2713 Legal" not in text
    tab._show_legality({"issues": [], "main_count": 60, "side_count": 15, "fmt": "modern",
                        "oldest": date.today().isoformat()})
    assert "\u2713 Legal" in tab._legality_summary.text()


def test_issue_list_on_old_data_warns_about_recent_sets(monkeypatch):
    app, tab = _tab(monkeypatch)
    tab._show_legality({"issues": [{"card": "X", "zone": "Main", "qty": 4, "issue": "Not Legal in standard"}],
                        "main_count": 60, "side_count": 15, "fmt": "standard", "oldest": "2026-04-20"})
    assert "can be listed here wrongly" in tab._legality_summary.text()
    assert tab._legality_table.rowCount() == 1
