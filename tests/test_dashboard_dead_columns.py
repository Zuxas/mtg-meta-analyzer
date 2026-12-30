"""Dashboard: a column that cannot compare anything is hidden; thin numbers are marked."""
from gui.tabs.dashboard import RATED_ROWS_MIN, rated_rows, vs_cell_text


def test_rating_column_needs_several_rated_decks():
    ranked = [{"archetype": a} for a in ("A", "B", "C", "D")]
    assert rated_rows(ranked, {"B": object()}) == 1 < RATED_ROWS_MIN           # one rating compares with nothing
    assert rated_rows(ranked, {"A": 1, "B": 1, "C": 1}) == 3 >= RATED_ROWS_MIN
    assert rated_rows(ranked, None) == 0 and rated_rows(None, {"A": 1}) == 0


def test_vs_cell_marks_thin_samples():
    assert vs_cell_text(0.41, 7) == "41% (7: too few)"
    assert vs_cell_text(0.52, 1091) == "52% (1091)"
