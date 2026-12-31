from gui.widgets.table_helpers import iso_day as _iso


def test_guide_dates_compare_as_dates():
    """The status line took the largest DD/MM/YYYY string: 31/10/2025 beat 17/09/2026."""
    assert _iso("31/10/2025") < _iso("17/09/2026") == "2026-09-17"
    assert _iso("2026-12-25T21:19:28") == "2026-12-25" and _iso(None) == ""


def test_names_stored_as_latin1_are_repaired():
    from gui.widgets.table_helpers import site_name, unmangle
    assert unmangle("\u201cRastaf\u201d".encode().decode("latin-1")) == "\u201cRastaf\u201d"
    assert unmangle("Jos\u00e9") == "Jos\u00e9" and unmangle("Reid Duke") == "Reid Duke" and unmangle(None) == ""
    assert site_name("https://www.x.com/a/b") == "x.com" and site_name("magic.gg") == "magic.gg"
