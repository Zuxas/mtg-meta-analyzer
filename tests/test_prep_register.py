"""Prep Checklist "which of my decks": best first, no number without data."""
import pytest

pytest.importorskip("PyQt6")
from PyQt6.QtWidgets import QApplication


def _r(wr, seen, worst=()):
    return {"field_weighted_wr": wr, "observed_share": seen, "worst": list(worst),
            "rows": [{"share": 1.0, "pre_board_wr": wr, "sample_n": 400, "source": "paper"}]}


def test_register_table_orders_and_hides_unsupported_numbers():
    app = QApplication.instance() or QApplication([])
    from gui.tabs.prep_checklist import PrepChecklistTab
    tab = PrepChecklistTab()
    tab._on_register([
        (1, "Guessy", _r(0.58, 0.10)),
        (2, "Solid", _r(0.52, 0.70, [{"opponent": "Azorius Momo", "post_board_wr": 0.41, "share": 0.16},
                                     {"opponent": "Rare Deck", "post_board_wr": 0.30, "share": 0.02}])),
        (3, "Better", _r(0.55, 0.60)),
    ])
    col = lambda c: [tab._reg.item(i, c).text() for i in range(3)]
    assert col(0) == ["Better", "Solid", "Guessy"]
    assert col(1) == ["55% \u00b15", "52% \u00b15", "not enough data"]
    assert col(3)[1].startswith("Azorius Momo  41%")      # the common bad matchup, not the rarest
    assert not tab._reg.isHidden()
    tab.cleanup()
