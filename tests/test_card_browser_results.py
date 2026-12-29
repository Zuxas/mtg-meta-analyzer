import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtWidgets import QApplication


def test_results_fill_every_row():
    """theme.TEXT_FG did not exist, so filling the table raised on the first row:
    the browser never showed more than one result (found 2026-12-29)."""
    app = QApplication.instance() or QApplication([])
    from gui.tabs.card_browser import CardBrowserTab
    tab = CardBrowserTab()
    cards = [{"name": n, "mana_cost": "{U}", "type_line": "Instant", "cmc": 1.0, "rarity": r, "set": "abc"}
             for n, r in (("A", "rare"), ("B", ""), ("C", "common"))]
    tab._on_results(cards)
    assert [tab._table.item(i, 5).text() for i in range(3)] == ["ABC"] * 3
    tab.cleanup()
    assert app is not None
