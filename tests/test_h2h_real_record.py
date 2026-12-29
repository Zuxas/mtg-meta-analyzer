from gui.tabs.search import real_record_html


def test_real_record_leads_and_says_when_unclear():
    html = real_record_html("A", "B", (0.53, 58, "real"))
    assert "won 31 of 58 matches against B: 53%" in html
    assert "includes 50%" in html and "tournament match results" in html
    clear = real_record_html("A", "B", (0.70, 200, "mtgdecks"))
    assert "includes 50%" not in clear and "MTGDecks" in clear


def test_no_matches_says_so():
    assert "No match results filed under the names A and B" in real_record_html("A", "B", None)
