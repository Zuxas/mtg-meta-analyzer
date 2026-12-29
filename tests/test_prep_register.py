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
    assert col(1) == ["55% \u00b19", "52% \u00b18", "not enough data"]
    assert col(3)[1].startswith("Azorius Momo  41%")      # the common bad matchup, not the rarest
    assert not tab._reg.isHidden()
    tab.cleanup()


def test_matchup_vs_reads_either_direction():
    from gui.tabs.prep_checklist import matchup_vs
    table = {"boros energy": {"eldrazi tron": {"winrate": 0.54, "matches": 744}}}
    assert matchup_vs(table, "Boros Energy", "Eldrazi Tron") == (0.54, 744)
    wr, n = matchup_vs(table, "Eldrazi Tron", "Boros Energy")
    assert abs(wr - 0.46) < 1e-9 and n == 744
    assert matchup_vs(table, "Boros Energy", "Living End") == (None, 0)


def test_matchup_src_names_the_source():
    from gui.tabs.prep_checklist import matchup_src
    table = {"a": {"b": {"winrate": 0.5, "matches": 30, "src": "real"}},
             "c": {"a": {"winrate": 0.5, "matches": 30, "src": "mtgdecks"}}}
    assert matchup_src(table, "A", "B") == "real"
    assert matchup_src(table, "A", "C") == "mtgdecks"      # found the other way round
    assert matchup_src(table, "A", "Z") is None
