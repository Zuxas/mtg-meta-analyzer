"""
Shared table helpers — sort-aware items and table factory.

Consolidates _NumItem, _DateSortItem, _SortItem from multiple tabs.
"""

from PyQt6.QtWidgets import QTableWidget, QTableWidgetItem, QHeaderView, QStyledItemDelegate, QStyle
from PyQt6.QtGui import QBrush, QColor, QPalette
from PyQt6.QtCore import Qt

# gui/theme.py tints a selected cell twice: the view's selection-background-color, then the
# `::item:selected` rule (rgba(94, 181, 207, 0.15) each). A cell drawn as unselected gets only the
# first, so KeepColorDelegate paints the second itself -- measured from a render, the cells match.
SELECTION_TINT = (94, 181, 207, 38)
DIM_LIGHTNESS = 120     # a text colour darker than this is lightened on a selected row


class KeepColorDelegate(QStyledItemDelegate):
    """A selected cell keeps its own text colour.

    The theme's `selection-color` paints every selected cell in one colour, and a
    stylesheet wins over the palette, so a red GAP or a dimmed "too few" lost its
    meaning the moment its row was clicked. For a cell that HAS a foreground this
    delegate draws it as unselected on the selection tint; cells without one are
    left to the theme."""

    @staticmethod
    def keeps(option, index) -> bool:
        return bool(option.state & QStyle.StateFlag.State_Selected) and \
            index.data(Qt.ItemDataRole.ForegroundRole) is not None

    def paint(self, painter, option, index):
        if self.keeps(option, index):
            painter.fillRect(option.rect, QColor(*SELECTION_TINT))
        super().paint(painter, option, index)

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        if self.keeps(option, index):
            option.state &= ~QStyle.StateFlag.State_Selected
            # the dimmest greys ("LOW PRIO", a dash) vanish on the lighter selected row
            c = QColor(index.data(Qt.ItemDataRole.ForegroundRole))
            if c.lightness() < DIM_LIGHTNESS:
                option.palette.setBrush(QPalette.ColorRole.Text, QBrush(c.lighter(170)))


def keep_colors(table):
    """Install KeepColorDelegate on a table; returns the table."""
    table.setItemDelegate(KeepColorDelegate(table))
    return table


# ── Custom sort role ──────────────────────────────────────────────────────
SORT_ROLE = Qt.ItemDataRole.UserRole + 100


# ── Sort-aware QTableWidgetItem subclasses ────────────────────────────────

class SortItem(QTableWidgetItem):
    """QTableWidgetItem that sorts by a numeric/string key stored in SORT_ROLE."""

    def __lt__(self, other):
        a = self.data(SORT_ROLE)
        b = other.data(SORT_ROLE)
        if a is not None and b is not None:
            try:
                return a < b
            except TypeError:
                pass
        return super().__lt__(other)


class NumItem(QTableWidgetItem):
    """QTableWidgetItem that sorts numerically (handles plain numbers and % strings)."""

    def __lt__(self, other):
        try:
            return float(self.text().rstrip('%')) < float(other.text().rstrip('%'))
        except (ValueError, TypeError):
            return super().__lt__(other)


class DateItem(QTableWidgetItem):
    """QTableWidgetItem that sorts dates correctly regardless of display format."""

    def __init__(self, display: str, sort_key: str = ""):
        super().__init__(display)
        self._sort_key = sort_key or display

    def __lt__(self, other):
        if isinstance(other, DateItem):
            return self._sort_key < other._sort_key
        return super().__lt__(other)


def date_sort_key(raw: str) -> str:
    """Convert DD/MM/YYYY or YYYY-MM-DD or ISO to YYYYMMDD for sorting."""
    s = (raw or "").strip()[:10]
    if not s:
        return ""
    if len(s) == 10 and s[2] == "/" and s[5] == "/":
        return s[6:10] + s[3:5] + s[0:2]
    if len(s) == 10 and s[4] == "-":
        return s.replace("-", "")
    return s


# ── Table factory ─────────────────────────────────────────────────────────

def make_table(headers: list[str], *,
               stretch_columns: list[int] | None = None,
               sortable: bool = True,
               alternating: bool = True) -> QTableWidget:
    """
    Create a read-only QTableWidget with standard configuration.

    Args:
        headers: Column header labels.
        stretch_columns: Column indices to stretch (rest get ResizeToContents).
                        If None, stretches column 0 only.
        sortable: Enable column sort headers.
        alternating: Alternate row background colors.
    """
    tbl = QTableWidget(0, len(headers))
    tbl.setHorizontalHeaderLabels(headers)
    tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
    tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
    tbl.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
    tbl.setAlternatingRowColors(alternating)
    tbl.verticalHeader().setVisible(False)
    tbl.setSortingEnabled(sortable)

    if stretch_columns is None:
        stretch_columns = [0]

    hh = tbl.horizontalHeader()
    for i in range(len(headers)):
        if i in stretch_columns:
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.Stretch)
        else:
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)

    return tbl


def iso_day(date) -> str:
    """The guide sheet writes DD/MM/YYYY; every other screen shows YYYY-MM-DD."""
    d = (date or "")[:10]
    return f"{d[6:]}-{d[3:5]}-{d[:2]}" if len(d) == 10 and d[2] == "/" and d[5] == "/" else d


def site_name(source) -> str:
    """'https://www.x.com/...' -> 'x.com'; anything else unchanged."""
    s = source or ""
    return s.split("/")[2].removeprefix("www.") if s.startswith("http") and s.count("/") >= 2 else s


def unmangle(text) -> str:
    """Repair UTF-8 that was stored as Latin-1 (guide authors' Japanese names and quotes)."""
    try:
        return (text or "").encode("latin-1").decode("utf-8")
    except UnicodeError:
        return text or ""
