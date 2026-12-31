"""Deck Search says when its list was cut at the limit."""
from gui.tabs.search import DECK_SEARCH_LIMIT, deck_count_text


def test_count_text():
    assert deck_count_text(0) == "0 results" and deck_count_text(1) == "1 result" and deck_count_text(42) == "42 results"
    cut = deck_count_text(DECK_SEARCH_LIMIT)
    assert cut.startswith(f"Newest {DECK_SEARCH_LIMIT} results shown") and "Narrow the search" in cut
    assert deck_count_text(DECK_SEARCH_LIMIT - 1) == f"{DECK_SEARCH_LIMIT - 1} results"
