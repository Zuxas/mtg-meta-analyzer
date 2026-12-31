"""Dashboard > Meta Shift: shares carry their list counts; thin rows are marked."""
from gui.tabs.dashboard import SHIFT_FEW_LISTS, shift_is_thin, shift_share_text, shift_status_text

LABELS = {"new": "New", "gone": "Gone", "rising": "Rising"}


def test_share_text_has_the_list_count():
    assert shift_share_text(0.047, 34) == "4.7% (34)" and shift_share_text(0.0, 0) == "0.0% (0)"


def test_thin_rows():
    assert shift_is_thin({"current_apps": 4, "prior_apps": 0})
    assert shift_is_thin({"current_apps": None, "prior_apps": SHIFT_FEW_LISTS - 1})
    assert not shift_is_thin({"current_apps": SHIFT_FEW_LISTS, "prior_apps": 0})
    assert not shift_is_thin({"current_apps": 0, "prior_apps": 65})


def test_status_text():
    assert shift_status_text({"status": "new", "current_apps": 4, "prior_apps": 0}, LABELS) == "New (few lists)"
    assert shift_status_text({"status": "new", "current_apps": 15, "prior_apps": 0}, LABELS) == "New"
    assert shift_status_text({"status": "odd", "current_apps": 50, "prior_apps": 50}, LABELS) == "odd"
