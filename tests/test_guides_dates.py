from gui.tabs.knowledge_base import _iso


def test_guide_dates_compare_as_dates():
    """The status line took the largest DD/MM/YYYY string: 31/10/2025 beat 17/09/2026."""
    assert _iso("31/10/2025") < _iso("17/09/2026") == "2026-09-17"
    assert _iso("2026-12-25T21:19:28") == "2026-12-25" and _iso(None) == ""
