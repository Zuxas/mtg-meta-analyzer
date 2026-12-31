"""A selected cell keeps its own text colour (no pixels: the style option is checked)."""
import pytest


@pytest.fixture
def table(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication, QTableWidget, QTableWidgetItem
    from PyQt6.QtGui import QColor
    app = QApplication.instance() or QApplication([])      # keep the reference
    from gui.widgets.table_helpers import keep_colors
    t = keep_colors(QTableWidget(1, 2))
    red = QTableWidgetItem("GAP"); red.setForeground(QColor("#f04040"))
    t.setItem(0, 0, QTableWidgetItem("plain")); t.setItem(0, 1, red)
    yield t
    t.deleteLater()


def _option(table, col, selected):
    from PyQt6.QtWidgets import QStyleOptionViewItem, QStyle
    opt = QStyleOptionViewItem()
    if selected:
        opt.state |= QStyle.StateFlag.State_Selected
    table.itemDelegate().initStyleOption(opt, table.model().index(0, col))
    return opt


def test_coloured_cell_is_drawn_unselected_on_the_tint(table):
    from PyQt6.QtWidgets import QStyle
    from PyQt6.QtWidgets import QStyleOptionViewItem
    from gui.widgets.table_helpers import KeepColorDelegate
    sel = QStyleOptionViewItem(); sel.state |= QStyle.StateFlag.State_Selected
    assert KeepColorDelegate.keeps(sel, table.model().index(0, 1))          # it will paint the tint itself
    assert not KeepColorDelegate.keeps(sel, table.model().index(0, 0))
    opt = _option(table, 1, True)
    assert not (opt.state & QStyle.StateFlag.State_Selected)                # so its own colour is used


def test_plain_cell_and_unselected_cell_are_left_to_the_theme(table):
    from PyQt6.QtWidgets import QStyle
    assert _option(table, 0, True).state & QStyle.StateFlag.State_Selected      # no foreground: theme colour
    opt = _option(table, 1, False)
    assert not (opt.state & QStyle.StateFlag.State_Selected)


def test_very_dim_text_is_lightened_on_the_selected_row(table):
    from PyQt6.QtWidgets import QTableWidgetItem
    from PyQt6.QtGui import QColor, QPalette
    dim = QTableWidgetItem("LOW PRIO"); dim.setForeground(QColor("#4a5060"))
    table.setColumnCount(3); table.setItem(0, 2, dim)
    sel = _option(table, 2, True).palette.color(QPalette.ColorRole.Text)
    assert sel.lightness() > QColor("#4a5060").lightness()
    red = _option(table, 1, True).palette.color(QPalette.ColorRole.Text)
    assert red.name() == "#f04040"                              # a readable colour is left alone
