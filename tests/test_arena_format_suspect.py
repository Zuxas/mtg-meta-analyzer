from gui.tabs.my_decks import arena_format_suspect


def test_arena_import_in_a_format_arena_lacks():
    note = "Auto-imported from MTGA Player.log on 2026-12-25."
    assert arena_format_suspect({"notes": note, "format": "modern"})
    assert not arena_format_suspect({"notes": note, "format": "standard"})
    assert not arena_format_suspect({"notes": "hand built", "format": "modern"})
    assert not arena_format_suspect({"format": "modern"})
