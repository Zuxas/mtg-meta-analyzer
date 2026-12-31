from gui.tabs.predictions import accuracy_cards


def test_overall_is_the_sum_when_missing():
    rep = {"_old": True, "top_meta": {"correct": 3, "total": 24, "accuracy": 0.125},
           "trending_up": {"correct": 9, "total": 30}, "trending_down": {"correct": 8, "total": 17}}
    cards = accuracy_cards(rep)
    assert cards["overall"] == {"correct": 20, "total": 71} and cards["_old"] is True


def test_overall_kept_when_present_and_empty_report():
    assert accuracy_cards({"overall": {"correct": 1, "total": 2}})["overall"] == {"correct": 1, "total": 2}
    assert accuracy_cards(None)["overall"]["total"] == 0


def test_pending_text_says_when_a_week_can_be_scored():
    from datetime import date
    from gui.tabs.predictions import pending_text
    assert pending_text("2026-12-28", date(2026, 12, 30)) == "week ends Jan 3"
    assert pending_text("2026-12-28", date(2027, 1, 3)) == "week ends Jan 3"      # Sunday: still running
    assert pending_text("2026-12-28", date(2027, 1, 4)) == "week over: scored at the next daily run"
    assert pending_text("2026-12-28T00:00:00", date(2026, 12, 30)) == "week ends Jan 3"
    assert pending_text(None, date(2027, 1, 4)) == pending_text("soon", date(2027, 1, 4)) == "not yet scored"


def test_newest_line_names_the_newest_row():
    from gui.tabs.predictions import newest_line
    rows = [{"created_at": "2026-03-20T10:00:00", "target_week": "2026-03-30"},
            {"created_at": "2026-12-28T08:30:57", "target_week": "2027-01-04"},
            {"created_at": None, "target_week": "2030-01-01"}]
    assert newest_line(rows) == "Newest predictions: made 2026-12-28 for the week of 2027-01-04."
    assert newest_line([{"created_at": "2026-12-28T08:30:57"}]) == "Newest predictions: made 2026-12-28."
    assert newest_line([]) == newest_line(None) == newest_line([{"created_at": None}]) == ""


def test_table_uses_the_plain_call_words(monkeypatch):
    from PyQt6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    import gui.tabs.predictions as P
    monkeypatch.setattr(P.PredictionsTab, "_load", lambda self: None)
    tab = P.PredictionsTab()
    tab._populate([
        {"archetype": "A", "prediction_type": "top_meta", "predicted_rank": 1, "target_week": "2000-01-03",
         "correct": None, "created_at": "1999-12-27T00:00:00"},
        {"archetype": "B", "prediction_type": "trending_up", "predicted_share": 0.1, "target_week": "2000-01-03",
         "correct": 1, "actual_share": 0.12, "created_at": "1999-12-27T00:00:00"},
        {"archetype": "C", "prediction_type": "odd", "target_week": None, "correct": 0}])
    cell = lambda r, c: tab._table.item(r, c).text()
    assert [cell(r, 1) for r in range(3)] == ["Stays top 5", "Share rises", "odd"]
    assert cell(0, 5) == "week over: scored at the next daily run" and "correct" in cell(1, 5) and "wrong" in cell(2, 5)
    assert "top_meta" not in tab._table.horizontalHeaderItem(1).toolTip()
    assert tab._status.text() == "Newest predictions: made 1999-12-27 for the week of 2000-01-03."


def test_actual_text_answers_in_the_unit_of_the_call():
    from gui.tabs.predictions import actual_text
    assert actual_text("trending_up", 8, 0.0462) == "to 4.6%"        # was "#8" next to "from 3.6%"
    assert actual_text("trending_down", 13, 0.0204) == "to 2.0%"
    assert actual_text("top_meta", 25, 0.0103) == "#25"
    assert actual_text("top_meta", None, 0.0) == actual_text("trending_up", None, 0.0) == "no lists that week"
    assert actual_text("top_meta", None, None) == "\u2014"
    assert actual_text("top_meta", None, 0.05) == "5.0%" and actual_text("trending_up", 3, None) == "#3"
