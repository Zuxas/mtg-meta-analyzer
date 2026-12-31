"""
Tab — Matchup Data Heatmap

Displays win-rate data as a colour-coded grid. Four data sources merged:

  1. **Real Match Data (DB)** — 221k+ actual match results from MTGMelee.
     Uses get_real_matchup_winrates() with min_matches=20.  Highest priority.
  2. **MTGDecks Live** — scraped from MTGDecks.net /winrates.  Fills gaps.
  3. **Untapped MTGA Bo3 ladder** — Traditional_Ladder data via
     get_untapped_matchup_matrix(); aggregated across rank tiers.
     Different population (online ladder, not paper), used only when
     real + scraped have no data for the matchup.
  4. **Paste Data** — manual CSV / JSON paste (Frank Karsten, etc.)

Combined view:  real (★) > scraped > untapped (•).  Paste replaces all.
Only archetypes in get_meta_standings(top=30) are shown; sorted by meta share.

Color scale:
  ≥ 60 %   deep green
  55–59 %  light green
  45–54 %  grey  (roughly even)
  40–44 %  light red
  ≤ 39 %   deep red
  diagonal — dark neutral (mirror match / no data)
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QComboBox, QTableWidget, QTableWidgetItem, QHeaderView,
    QDialog, QPlainTextEdit, QDialogButtonBox,
    QFrame, QSizePolicy, QMenu,
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics

import gui.theme as theme
from gui.widgets.kit import toast_info
from gui.state import UIState
from gui.state_keys import MATCHUP_DATA_FORMAT, MATCHUP_DATA_TIMEFRAME
from gui.widgets.flow_layout import FlowLayout
from gui.widgets.header_elide import elide_headers_unique
from PyQt6.QtWidgets import QStyledItemDelegate, QStyleOptionViewItem


# ---------------------------------------------------------------------------
# Colour helpers
# ---------------------------------------------------------------------------


class _HeatCellDelegate(QStyledItemDelegate):
    """Paint each cell's BackgroundRole fill directly.

    The global ``QTableWidget::item`` stylesheet rule puts the view into
    "styled" mode, where Qt silently ignores ``item.setBackground()`` -- which
    is why the matchup heatmap rendered flat. A delegate paints the fill itself,
    independent of the stylesheet, then lets the base class draw the text with
    no background of its own."""

    def paint(self, painter, option, index):
        from PyQt6.QtGui import QBrush
        bg = index.data(Qt.ItemDataRole.BackgroundRole)
        if bg is not None:
            painter.fillRect(option.rect, bg)
        opt = QStyleOptionViewItem(option)
        opt.backgroundBrush = QBrush()   # base must not overpaint our fill
        super().paint(painter, opt, index)

# Back-compat aliases — the actual palette lives in theme.py so calibration,
# heatmap, and any future matchup surface share one source of truth.
_wr_bg = theme.winrate_bg
_wr_fg = theme.winrate_fg


def _heatmap_fg(winrate: float):
    """Light, high-contrast text for the saturated matchup-cell fills: the cell
    background carries the green/red signal now, so the digits just need to stay
    readable (a subtle band tint keeps a secondary, colour-blind-safe cue)."""
    pct = winrate * 100
    if pct >= 55:
        return QColor(216, 240, 224)   # light green-white (favored)
    if pct >= 45:
        return QColor(208, 212, 224)   # light slate (even)
    return QColor(245, 220, 217)       # light red-white (unfavored)


def _wr_label(winrate: float) -> str:
    pct = winrate * 100
    if pct >= 55:
        return "Favored"
    if pct >= 45:
        return "Even"
    return "Unfavored"


# ---------------------------------------------------------------------------
# Background workers
# ---------------------------------------------------------------------------

def pool_real_matchups(real_raw: dict, norm) -> dict:
    """Bidirectional {a: {b: {"winrate", "matches"}}} from
    get_real_matchup_winrates() output, keyed by normalized name.

    Raw pairs that normalize to the same pair ('UR Prowess' and 'Izzet
    Prowess' vs Dimir) are POOLED: wins, losses and totals are summed and the
    win rate recomputed (wins / decisive games, 0.5 if none), the same formula
    get_real_matchup_winrates uses. Pairs that normalize to a mirror are
    dropped (#32)."""
    acc: dict = {}
    for a, opps in real_raw.items():
        na = norm(a)
        for b, st in opps.items():
            nb = norm(b)
            if na.casefold() == nb.casefold():
                continue
            for x, y, w, l in ((na, nb, st["wins"], st["losses"]),
                               (nb, na, st["losses"], st["wins"])):
                c = acc.setdefault(x, {}).setdefault(y, [0, 0, 0])
                c[0] += w
                c[1] += l
                c[2] += st["total"]
    return {x: {y: {"winrate": round(w / (w + l), 4) if w + l else 0.5, "matches": n}
                for y, (w, l, n) in ys.items()} for x, ys in acc.items()}


def layered_real_matchups(fmt: str, since, norm):
    """(matrix, source) of recorded match results. Each pairing uses the chosen window if
    it has REAL_MIN_WINDOW matches there, else everything since the last ban, else all
    dates: the Event Optimizer's rule, so both screens show the same number. A 2-week
    window left most Standard cells empty or on a handful of matches (2026-12-31).
    source: {(a, b): "real" | "real_ban" | "real_all"}."""
    from datetime import datetime
    from analysis.tournament import REAL_MIN_MATCHES, REAL_MIN_WINDOW, newest_ban
    from analysis.win_rates import get_real_matchup_winrates
    layers = [("real", since)]
    if since is not None:
        ban = newest_ban(fmt)
        day = datetime.strptime(ban[0], "%Y-%m-%d") if ban else None
        if day and day < since:
            layers.append(("real_ban", day))
        layers.append(("real_all", None))
    matrix, source = {}, {}
    for tag, start in layers:
        floor = REAL_MIN_MATCHES if start is None else REAL_MIN_WINDOW
        # Pooled first, then the floor: spellings of one deck count together.
        raw = get_real_matchup_winrates(fmt, since=start, min_matches=1 if start else floor)
        for a, opps in pool_real_matchups(raw, norm).items():
            for b, cell in opps.items():
                if cell["matches"] >= floor and (a, b) not in source:
                    matrix.setdefault(a, {})[b] = cell
                    source[(a, b)] = tag
    return matrix, source


def shrunk_pairs(grid: dict) -> dict:
    """{a: {b: {"win_rate"}}} (a < b) for the equilibrium, pulled toward 50% by REAL_PRIOR
    pseudo-matches: solved on raw rates, a 91% over 11 matches decides the whole answer."""
    from analysis.tournament import REAL_PRIOR
    return {a: {b: {"win_rate": (c["winrate"] * c["matches"] + REAL_PRIOR / 2) / (c["matches"] + REAL_PRIOR)}
                for b, c in opps.items() if a < b} for a, opps in grid.items()}


class _FetchWorker(QThread):
    done  = pyqtSignal(str, dict)  # (format_name, matrix)
    error = pyqtSignal(str)

    def __init__(self, format_name: str):
        super().__init__()
        self.format_name = format_name

    def run(self):
        try:
            from scrapers.matchup_scraper import scrape_winrates
            from db.matchup_queries import save_matchup_data
            data = scrape_winrates(self.format_name)
            if data:
                save_matchup_data(self.format_name, data)
            self.done.emit(self.format_name, data or {})
        except Exception as exc:
            self.error.emit(str(exc))


class _LoadWorker(QThread):
    done  = pyqtSignal(str, dict)  # (format_name, matrix)
    error = pyqtSignal(str)

    def __init__(self, format_name: str):
        super().__init__()
        self.format_name = format_name

    def run(self):
        try:
            from db.matchup_queries import get_matchup_matrix
            self.done.emit(self.format_name,
                           get_matchup_matrix(self.format_name))
        except Exception as exc:
            self.error.emit(str(exc))


class _CombinedWorker(QThread):
    """Load real match data + cached scraped data and merge them."""
    done  = pyqtSignal(str, dict, dict)  # (format_name, combined_matrix, source_map)
    error = pyqtSignal(str)

    def __init__(self, format_name: str, since=None):
        super().__init__()
        self.format_name = format_name
        self.since = since

    def run(self):
        try:
            from analysis.archetypes import normalize as norm_arch

            # 1) Real match data from matches table
            real_matrix, real_src = layered_real_matchups(
                self.format_name, self.since, norm_arch)

            # 2) Cached scraped data for this specific format
            from db.matchup_queries import get_matchup_matrix
            scraped_raw = get_matchup_matrix(self.format_name)
            # Normalize scraped keys too
            scraped = {}
            for a, opps in scraped_raw.items():
                na = norm_arch(a)
                scraped[na] = {}
                for b, v in opps.items():
                    scraped[na][norm_arch(b)] = v

            # 3) Untapped MTGA Bo3 ladder (already normalized by the query layer)
            from db.untapped_queries import get_untapped_matchup_matrix
            untapped = get_untapped_matchup_matrix(self.format_name)

            # 4) Merge priority: real > scraped > untapped
            combined = {}
            source   = {}   # {(a,b): "real"|"scraped"|"untapped"}
            all_archs = set(real_matrix) | set(scraped) | set(untapped)

            for a in all_archs:
                combined[a] = {}
                real_opps     = real_matrix.get(a, {})
                scraped_opps  = scraped.get(a, {})
                untapped_opps = untapped.get(a, {})
                for b in all_archs:
                    if a == b:
                        continue
                    if b in real_opps:
                        combined[a][b] = real_opps[b]
                        source[(a, b)] = real_src[(a, b)]
                    elif b in scraped_opps:
                        combined[a][b] = scraped_opps[b]
                        source[(a, b)] = "scraped"
                    elif b in untapped_opps:
                        combined[a][b] = untapped_opps[b]
                        source[(a, b)] = "untapped"

            self.done.emit(self.format_name, combined, source)
        except Exception as exc:
            self.error.emit(str(exc))


# ---------------------------------------------------------------------------
# Paste dialog
# ---------------------------------------------------------------------------

class _PasteDialog(QDialog):
    """
    Let the user paste a CSV or JSON matchup table and parse it into a matrix.

    Accepted CSV format (header row + data rows):
        ,Izzet Prowess,Dimir Midrange,...
        Izzet Prowess,50,48,...
        Dimir Midrange,52,50,...

    Accepted JSON format:
        {"Izzet Prowess": {"Dimir Midrange": 48, ...}, ...}

    Win-rate values may be 0–1 (fractions) or 0–100 (percentages).
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Paste Matchup Data")
        self.setMinimumSize(560, 400)
        self.setWindowFlags(
            self.windowFlags() & ~Qt.WindowType.WindowContextHelpButtonHint
        )

        layout = QVBoxLayout(self)

        hint = QLabel(
            "Paste CSV or JSON matchup data below.\n"
            "CSV: first row = column headers (opponent names), "
            "first column = row labels (your deck). Values = win % (0-100 or 0-1).\n"
            "JSON: {\"Deck A\": {\"Deck B\": 54, ...}, ...}"
        )
        hint.setWordWrap(True)
        hint.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        layout.addWidget(hint)

        self._edit = QPlainTextEdit()
        self._edit.setFont(QFont("Consolas", 9))
        self._edit.setPlaceholderText(
            ",Izzet Prowess,Dimir Midrange\n"
            "Izzet Prowess,50,52\n"
            "Dimir Midrange,48,50"
        )
        layout.addWidget(self._edit, 1)

        self._error_lbl = QLabel("")
        self._error_lbl.setStyleSheet(f"color: {theme.ERR};")
        self._error_lbl.setWordWrap(True)
        layout.addWidget(self._error_lbl)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._validate)
        btns.rejected.connect(self.reject)
        layout.addWidget(btns)

        self.result_matrix: dict = {}

    def _validate(self):
        text = self._edit.toPlainText().strip()
        if not text:
            self._error_lbl.setText("Nothing pasted.")
            return
        try:
            matrix = _parse_pasted(text)
        except Exception as exc:
            self._error_lbl.setText(f"Parse error: {exc}")
            return
        if not matrix:
            self._error_lbl.setText(
                "No matchup data found. Check the format is correct "
                "and the pasted data follows CSV or JSON format."
            )
            return
        self.result_matrix = matrix
        self.accept()


def _parse_pasted(text: str) -> dict:
    """Try JSON first, fall back to CSV."""
    import json, csv, io

    text = text.strip()

    # JSON
    if text.startswith("{"):
        raw = json.loads(text)
        matrix = {}
        for arch_a, opponents in raw.items():
            matrix[arch_a] = {}
            for arch_b, wr in opponents.items():
                val = float(wr)
                matrix[arch_a][arch_b] = {
                    "winrate": val / 100.0 if val > 1 else val,
                    "matches": 0,
                }
        return matrix

    # CSV
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if len(rows) < 2:
        raise ValueError("Need at least a header row and one data row.")
    opponents = [c.strip() for c in rows[0][1:]]
    matrix = {}
    for row in rows[1:]:
        if not row:
            continue
        arch = row[0].strip()
        matrix[arch] = {}
        for i, val in enumerate(row[1:]):
            if i >= len(opponents) or not val.strip():
                continue
            wr = float(val.strip().rstrip("%"))
            matrix[arch][opponents[i]] = {
                "winrate": wr / 100.0 if wr > 1 else wr,
                "matches": 0,
            }
    return matrix


def two_line_header(name: str, metrics, width: int):
    """`name` broken at the space that makes the two lines most even, or None when it has
    one word or a line would still be wider than `width`."""
    words = name.split()
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        w = max(metrics.horizontalAdvance(a), metrics.horizontalAdvance(b))
        if w <= width and (best is None or w < best[0]):
            best = (w, f"{a}\n{b}")
    return best[1] if best else None


# ---------------------------------------------------------------------------
# Matchup grid table (GR-2: fill the viewport, elide headers safely)
# ---------------------------------------------------------------------------

class _MatchupTableWidget(QTableWidget):
    """QTableWidget for the matchup grid.

    Its N archetype ("opponent") columns are re-distributed to fill the
    full viewport width on every resize -- instead of a fixed 72px/column
    that leaves the tail of a wide window as dead gutter -- and each
    column's header text is re-elided to fit whatever width it ends up
    with, via a middle-out, collision-free scheme
    (gui/widgets/header_elide.py) so 27 archetype names never clip
    mid-glyph or collapse into duplicate-looking headers. Every header
    also gets a full-name tooltip regardless of whether it was truncated.
    """

    def __init__(self, rows: int, cols: int, archetype_names: list,
                 overall_width: int = 78, min_col_width: int = 48):
        super().__init__(rows, cols)
        self._archetype_names = archetype_names   # columns 1..n, in order
        self._overall_width = overall_width
        self._min_col_width = min_col_width
        self.apply_layout()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.apply_layout()

    def apply_layout(self) -> None:
        """Recompute archetype-column widths for the current viewport
        size and re-elide/re-tooltip header text to match. Safe to call
        before the widget has real geometry (falls back to minimum
        widths, corrected on the next real resizeEvent once it's actually
        shown inside a laid-out window)."""
        n = len(self._archetype_names)
        if n == 0 or self.columnCount() < n + 1:
            return

        hh = self.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        hh.resizeSection(0, self._overall_width)

        viewport_w = self.viewport().width()
        available = max(0, viewport_w - self._overall_width)
        if available < self._min_col_width * n:
            # Not enough room even at minimum width -- fall back to the
            # minimum (a horizontal scrollbar appears); there is no free
            # space to fill in this case, so no "dead gutter" concept
            # applies.
            widths = [self._min_col_width] * n
        else:
            base, extra = divmod(available, n)
            # Distribute the remainder across the first `extra` columns
            # so the columns' widths sum to exactly `available` -- zero
            # dead gutter whenever there's room to fill.
            widths = [base + (1 if i < extra else 0) for i in range(n)]

        metrics = QFontMetrics(hh.font())
        pad = 10  # breathing room either side of the elided text
        # 0.75: the header paints wider than these metrics say (styled caps and
        # letter spacing), so text elided to the full column width was clipped at
        # both ends -- "ZZET PROWES", "ONO-R...AGGR" at 21 columns (2026-12-29).
        elided = elide_headers_unique(
            self._archetype_names, metrics,
            [max(4, int((w - pad) * 0.75)) for w in widths],
        )

        two = False
        for i, name in enumerate(self._archetype_names):
            col = i + 1
            hh.setSectionResizeMode(col, QHeaderView.ResizeMode.Fixed)
            hh.resizeSection(col, widths[i])
            item = self.horizontalHeaderItem(col)
            if item is None:
                item = QTableWidgetItem()
                self.setHorizontalHeaderItem(col, item)
            text = elided[name]
            if text != name:        # "DIMIR...RANGE": the full name on two lines when that fits
                split = two_line_header(name, metrics, max(4, int((widths[i] - pad) * 0.75)))
                if split:
                    text, two = split, True
            item.setText(text)
            item.setToolTip(name)
        hh.setMinimumHeight(44 if two else 0)


# ---------------------------------------------------------------------------
# Main tab
# ---------------------------------------------------------------------------

class HeatmapTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hydrated_state = False
        self._worker = None
        self._load_gen: int = 0          # monotonic counter — stale callbacks ignored
        self._current_matrix: dict = {}
        self._source_map: dict = {}      # {(a,b): "real"|"scraped"|"untapped"}
        self._loaded_format: str = ""    # format that _current_matrix belongs to
        self._load_source: str = ""      # "combined"|"fetch"|"cache"|"paste"
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM)
        outer.setSpacing(6)

        # ── Toolbar ───────────────────────────────────────────────────
        # Grouped into three labeled clusters (Sources | Analysis | Export)
        # so data-source buttons, derived-analysis buttons, and I/O buttons
        # read as distinct zones instead of one flat row of look-alike
        # buttons (GR-5). Format/Timeframe stay bare — they're filters that
        # apply across every cluster, not a cluster themselves.
        toolbar = QFrame()
        toolbar.setStyleSheet(
            f"background: {theme.PANEL}; border-radius: 4px; padding: 2px;"
        )
        # FlowLayout (not QHBoxLayout) so this row wraps onto additional
        # lines at narrow widths (e.g. the 1200x700 default) instead of
        # clipping clusters off the right edge of the window -- same fix
        # as the Dashboard filter row (GR-1). Each cluster below is built
        # as a single QWidget, so FlowLayout wraps BETWEEN clusters, never
        # splitting one open mid-row.
        tl = FlowLayout(toolbar, h_spacing=theme.SPACE_SM, v_spacing=theme.SPACE_XS)
        tl.setContentsMargins(8, 4, 8, 4)

        def _separator() -> QFrame:
            """Theme-consistent vertical divider between toolbar clusters —
            same recipe as the Dashboard tab's own filter-row separators."""
            sep = QFrame()
            sep.setFrameShape(QFrame.Shape.VLine)
            sep.setFixedWidth(1)
            sep.setStyleSheet(f"background: {theme.BORDER};")
            return sep

        def _cluster(title: str, buttons: list, object_name: str) -> QWidget:
            """Wrap related buttons in a small labeled group: an uppercase
            header row above a row of buttons. `object_name` lets tests find
            each named group in the widget tree."""
            box = QWidget()
            box.setObjectName(object_name)
            vb = QVBoxLayout(box)
            vb.setContentsMargins(0, 0, 0, 0)
            vb.setSpacing(2)
            header = QLabel(title)
            header.setObjectName(f"{object_name}_label")
            header.setStyleSheet(theme.h3_style())
            vb.addWidget(header)
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(theme.SPACE_XS)
            for b in buttons:
                row.addWidget(b)
            vb.addLayout(row)
            return box

        tl.addWidget(QLabel("Format:"))
        self._fmt = QComboBox()
        self._fmt.addItems(["standard", "pioneer", "modern", "legacy", "pauper"])
        self._fmt.setFixedWidth(100)
        self._fmt.currentIndexChanged.connect(lambda _: self._load_combined())
        self._fmt.currentTextChanged.connect(
            lambda txt: UIState.instance().set(MATCHUP_DATA_FORMAT, txt)
        )
        tl.addWidget(self._fmt)

        tl.addWidget(QLabel("Timeframe:"))
        self._tf = QComboBox()
        self._TIMEFRAME_OPTIONS = theme.TIMEFRAME_OPTIONS
        for label, _ in self._TIMEFRAME_OPTIONS:
            self._tf.addItem(label)
        # Default to "8 weeks"
        for i, (label, _) in enumerate(self._TIMEFRAME_OPTIONS):
            if label == "8 weeks":
                self._tf.setCurrentIndex(i)
                break
        self._tf.setFixedWidth(100)
        self._tf.currentIndexChanged.connect(lambda _: self._load_combined())
        self._tf.currentTextChanged.connect(
            lambda txt: UIState.instance().set(MATCHUP_DATA_TIMEFRAME, txt)
        )
        tl.addWidget(self._tf)

        tl.addWidget(_separator())

        # ── Sources cluster: where the matchup data comes from ─────────
        self._combined_btn = QPushButton("Real Match Data (DB)")
        self._combined_btn.setStyleSheet(theme.btn_primary())
        self._combined_btn.setToolTip(
            "Build heatmap from 221k+ real match results.\n"
            "Scraped MTGDecks data fills gaps where real data is thin.\n"
            "Untapped MTGA Bo3 ladder data fills remaining gaps "
            "(Standard / Pioneer only)."
        )
        self._combined_btn.clicked.connect(self._load_combined)

        self._fetch_btn = QPushButton("MTGDecks Live")
        self._fetch_btn.setStyleSheet(theme.btn_secondary())
        self._fetch_btn.setToolTip("Scrape current win-rates from MTGDecks.net and save to DB")
        self._fetch_btn.clicked.connect(self._fetch_live)

        self._cache_btn = QPushButton("Use Cached")
        self._cache_btn.setStyleSheet(theme.btn_secondary())
        self._cache_btn.setToolTip("Load the last saved MTGDecks snapshot from the local DB")
        self._cache_btn.clicked.connect(self._load_cached)

        tl.addWidget(_cluster(
            "Sources",
            [self._combined_btn, self._fetch_btn, self._cache_btn],
            "heatmap_group_sources",
        ))

        tl.addWidget(_separator())

        # ── Analysis cluster: derived views over the loaded matrix ─────
        self._gauntlet_btn = QPushButton("Gauntlet")
        self._gauntlet_btn.setStyleSheet(theme.btn_secondary())
        self._gauntlet_btn.setToolTip(
            "Build a live gauntlet from the top 12 meta decks\n"
            "Uses real match data to populate the matchup grid"
        )
        self._gauntlet_btn.clicked.connect(self._load_gauntlet)

        self._eq_btn = QPushButton("Equilibrium")
        self._eq_btn.setStyleSheet(theme.btn_secondary())
        self._eq_btn.setToolTip(
            "Nash Equilibrium + RPS Cycles\n"
            "Shows optimal meta shares vs actual, and detects\n"
            "Rock-Paper-Scissors cycles in the matchup data."
        )
        self._eq_btn.clicked.connect(self._show_equilibrium)

        tl.addWidget(_cluster(
            "Analysis",
            [self._gauntlet_btn, self._eq_btn],
            "heatmap_group_analysis",
        ))

        tl.addWidget(_separator())

        # ── Export cluster: getting data in/out of the app ─────────────
        self._build_gauntlet_btn = QPushButton("Export Decks")
        self._build_gauntlet_btn.setStyleSheet(theme.btn_secondary())
        self._build_gauntlet_btn.setToolTip(
            "Export top meta decklists as .txt files for mtg-sim gauntlet testing"
        )
        self._build_gauntlet_btn.clicked.connect(self._export_gauntlet_decks)

        self._paste_btn = QPushButton("Paste Data")
        self._paste_btn.setStyleSheet(theme.btn_secondary())
        self._paste_btn.setToolTip(
            "Manually paste CSV or JSON matchup data "
            "(e.g. from Frank Karsten or I Love Azorius tweets)"
        )
        self._paste_btn.clicked.connect(self._open_paste_dialog)

        self._export_btn = QPushButton("Export")
        self._export_btn.setStyleSheet(theme.btn_secondary())
        self._export_btn.setToolTip("Export current matchup data as JSON for team sharing")
        self._export_btn.clicked.connect(self._export_gauntlet)

        tl.addWidget(_cluster(
            "Export",
            [self._build_gauntlet_btn, self._paste_btn, self._export_btn],
            "heatmap_group_export",
        ))

        tl.addStretch()

        self._updated_lbl = QLabel("")
        self._updated_lbl.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 11px;"
        )
        tl.addWidget(self._updated_lbl)

        outer.addWidget(toolbar)

        from gui.widgets.summary_bar import SummaryBar
        self._summary_bar = SummaryBar()
        outer.addWidget(self._summary_bar)

        # ── Status label ──────────────────────────────────────────────
        self._status = QLabel(
            "Click \u2018Real Match Data (DB)\u2019 for heatmap from actual match results, "
            "or \u2018MTGDecks Live\u2019 to scrape."
        )
        self._status.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._status.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 12px; padding: 8px;"
        )
        self._status.setWordWrap(True)
        outer.addWidget(self._status)

        # Indeterminate progress bar (visible during loading)
        from PyQt6.QtWidgets import QProgressBar
        self._progress = QProgressBar()
        self._progress.setRange(0, 0)  # indeterminate
        self._progress.setFixedHeight(3)
        self._progress.setTextVisible(False)
        self._progress.setVisible(False)
        outer.addWidget(self._progress)

        # ── Grid container (QTableWidget has its own scrolling with sticky headers)
        self._grid_container = QWidget()
        self._grid_container.setVisible(False)
        self._grid_layout = QVBoxLayout(self._grid_container)
        self._grid_layout.setContentsMargins(0, 0, 0, 0)
        self._grid_layout.setSpacing(2)
        outer.addWidget(self._grid_container, 1)

        # ── Legend ────────────────────────────────────────────────────
        legend = self._build_legend()
        outer.addWidget(legend)

    # ------------------------------------------------------------------
    # Legend
    # ------------------------------------------------------------------

    def _build_legend(self) -> QWidget:
        """Legend row (color-scale key + source markers).

        Uses FlowLayout (not QHBoxLayout) so it wraps onto additional
        lines at narrow widths instead of forcing the whole tab's
        minimumSizeHint wide enough to fit every swatch+label+the
        source-legend string on one row -- this was the folded-in
        pre-existing defect keeping HeatmapTab from ever genuinely
        fitting a ~1200px-wide window (documented in
        tests/test_heatmap_toolbar_groups.py's docstring: "HeatmapTab's
        legend row has its own wide minimum width... keeps Qt from ever
        honoring a literal 1200px window for this tab"). Each swatch+
        label pair is one atomic QWidget, so FlowLayout only ever wraps
        BETWEEN entries, never splitting a swatch from its own label.
        """
        row = QWidget()
        fl = FlowLayout(row, h_spacing=theme.SPACE_MD, v_spacing=theme.SPACE_XS)
        fl.setContentsMargins(4, 2, 4, 2)

        fl.addWidget(QLabel("Legend:"))

        for label, color in [
            ("\u226560% (Strong Fav)", QColor(50, 220, 90)),
            ("55\u201359% (Favored)",  QColor(70, 190, 90)),
            ("45\u201354% (Even)",     QColor(140, 145, 160)),
            ("40\u201344% (Unfav)",    QColor(230, 90, 70)),
            ("\u226439% (Bad)",        QColor(240, 60, 50)),
        ]:
            entry = QWidget()
            eh = QHBoxLayout(entry)
            eh.setContentsMargins(0, 0, 0, 0)
            eh.setSpacing(4)
            swatch = QLabel()
            swatch.setFixedSize(14, 14)
            swatch.setStyleSheet(
                f"background: rgb({color.red()},{color.green()},{color.blue()});"
                " border-radius: 2px;"
            )
            lbl = QLabel(label)
            lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
            eh.addWidget(swatch)
            eh.addWidget(lbl)
            fl.addWidget(entry)

        # Neutral key: enough matches, but the range still includes 50%
        neutral_entry = QWidget()
        nh = QHBoxLayout(neutral_entry)
        nh.setContentsMargins(0, 0, 0, 0)
        nh.setSpacing(4)
        n_swatch = QLabel()
        n_swatch.setFixedSize(14, 14)
        n_swatch.setStyleSheet(
            "background: rgb({},{},{}); border-radius: 2px;".format(*theme.NEUTRAL_CELL))
        n_lbl = QLabel("Grey = no clear edge (range includes 50%)")
        n_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
        nh.addWidget(n_swatch)
        nh.addWidget(n_lbl)
        fl.addWidget(neutral_entry)

        # Low-N key (GR-8): a two-stop alpha-ramp swatch showing that the
        # SAME favorable win rate renders more faded at a tiny sample size
        # than at a well-supported one -- see theme.winrate_bg_n().
        low_n_entry = QWidget()
        low_n_entry.setObjectName("heatmap_legend_low_n_key")
        lnh = QHBoxLayout(low_n_entry)
        lnh.setContentsMargins(0, 0, 0, 0)
        lnh.setSpacing(4)
        faded_c  = theme.winrate_bg_n(0.55, 1)    # single-match sample
        opaque_c = theme.winrate_bg_n(0.55, 50)   # robust sample
        low_n_swatch = QLabel()
        low_n_swatch.setFixedSize(28, 14)
        low_n_swatch.setStyleSheet(
            "border-radius: 2px; "
            f"background: qlineargradient(x1:0, y1:0, x2:1, y2:0, "
            f"stop:0 rgba({faded_c.red()},{faded_c.green()},{faded_c.blue()},{faded_c.alpha()}), "
            f"stop:1 rgba({opaque_c.red()},{opaque_c.green()},{opaque_c.blue()},{opaque_c.alpha()}));"
        )
        low_n_lbl = QLabel("Faded = low N (few matches, less confident)")
        low_n_lbl.setObjectName("heatmap_legend_low_n_label")
        low_n_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
        lnh.addWidget(low_n_swatch)
        lnh.addWidget(low_n_lbl)
        fl.addWidget(low_n_entry)

        # Source legend
        src_lbl = QLabel(
            "\u2605 = real matches in this timeframe   "
            "\u2606 = real matches, older   "
            "(no marker) = MTGDecks   "
            "\u2022 = MTGA Bo3 ladder"
        )
        src_lbl.setStyleSheet(f"color: {theme.ACCENT}; font-size: 10px;")
        fl.addWidget(src_lbl)

        return row

    # ------------------------------------------------------------------
    # Sticky state
    # ------------------------------------------------------------------

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_hydrated_state", False):
            return
        self._hydrate_from_state()
        self._hydrated_state = True
        # GR-4: don't leave the tab an empty void until a source button is
        # clicked -- auto-fire the same async load a click would. Guarded by
        # the same one-shot flag as hydration above, so switching back to
        # this tab later never re-triggers a second (redundant) load.
        self._auto_load_on_first_show()

    def _auto_load_on_first_show(self) -> None:
        """Load on first show, so the tab never opens empty. Always the merged view:
        recorded results, the MTGDecks table only where there are none. It opened on the
        MTGDecks table alone, under other deck names, with the "Real Match Data" button
        highlighted (2026-12-31)."""
        self._load_combined()

    def _hydrate_from_state(self) -> None:
        state = UIState.instance()

        # Format (QComboBox) — actual attr: self._fmt
        fmt = state.get(MATCHUP_DATA_FORMAT)
        if fmt and hasattr(self, "_fmt"):
            self._fmt.blockSignals(True)
            idx = self._fmt.findText(fmt)
            if idx >= 0:
                self._fmt.setCurrentIndex(idx)
            self._fmt.blockSignals(False)

        # Timeframe (QComboBox) — actual attr: self._tf
        # NOTE: plan guessed top_n/source_combo; those don't exist on this tab.
        tf = state.get(MATCHUP_DATA_TIMEFRAME)
        if tf and hasattr(self, "_tf"):
            self._tf.blockSignals(True)
            idx = self._tf.findText(tf)
            if idx >= 0:
                self._tf.setCurrentIndex(idx)
            self._tf.blockSignals(False)

    # ------------------------------------------------------------------
    # Worker lifecycle — safe start / cancel
    # ------------------------------------------------------------------

    def _field_since(self, fmt: str):
        """Where the list of decks starts: the timeframe, but not before the last ban if
        that falls inside it (Broodscale Combo was still a row a month after its ban)."""
        from analysis.tournament import since_after_ban
        since = self._since_dt()
        return since if since is None else since_after_ban(fmt, since)[0]

    def _since_dt(self):
        """Return a datetime for the selected timeframe, or None for All Time."""
        from datetime import datetime, timedelta
        weeks = self._TIMEFRAME_OPTIONS[self._tf.currentIndex()][1]
        return (datetime.now() - timedelta(weeks=weeks)) if weeks is not None else None

    def _set_busy(self, busy: bool):
        self._progress.setVisible(busy)
        self._combined_btn.setEnabled(not busy)
        self._fetch_btn.setEnabled(not busy)
        self._cache_btn.setEnabled(not busy)
        self._gauntlet_btn.setEnabled(not busy)
        self._paste_btn.setEnabled(not busy)
        self._eq_btn.setEnabled(not busy)
        self._export_btn.setEnabled(not busy)
        self._fmt.setEnabled(not busy)
        self._tf.setEnabled(not busy)

    def cleanup(self):
        """Stop running worker. Called by MainWindow on app exit."""
        from gui.worker_utils import stop_worker
        stop_worker(self._worker)
        self._worker = None

    def _cancel_worker(self):
        """Block signals on any running worker so its callbacks are ignored."""
        from gui.worker_utils import cancel_worker
        cancel_worker(self._worker)
        self._worker = None

    def _prepare_load(self, source: str):
        """Common pre-load steps: cancel old worker, reset state, show loading UI."""
        self._cancel_worker()
        self._load_gen += 1          # new generation — stale callbacks will be ignored
        self._load_source = source
        self._current_matrix = {}
        self._source_map = {}
        self._status.setVisible(True)
        self._grid_container.setVisible(False)
        self._updated_lbl.setText("")
        self._set_busy(True)

    def _wire_worker(self, worker):
        """Store worker reference and wire finished → deleteLater safely."""
        self._worker = worker
        gen = self._load_gen  # snapshot — callbacks check this to detect staleness
        worker.error.connect(lambda msg: self._on_error(msg, gen))
        worker.finished.connect(lambda: self._on_worker_finished(worker, gen))
        worker.start()

    def _on_worker_finished(self, w, gen: int):
        """Clean up after a worker finishes. Re-enable UI only if still current."""
        if self._worker is w:
            self._worker = None
            # Only re-enable buttons if this is still the active generation
            if gen == self._load_gen:
                self._set_busy(False)
        try:
            w.deleteLater()
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Load actions
    # ------------------------------------------------------------------

    def _load_combined(self):
        """Default action: real match data + scraped fills gaps."""
        fmt = self._fmt.currentText()
        since = self._since_dt()
        self._prepare_load("combined")
        gen = self._load_gen
        tf_label = self._TIMEFRAME_OPTIONS[self._tf.currentIndex()][0]
        self._status.setText(f"Loading {fmt} match data ({tf_label})\u2026")

        worker = _CombinedWorker(fmt, since=since)
        worker.done.connect(
            lambda f, m, s: self._on_combined_data(f, m, s, gen))
        self._wire_worker(worker)

    def _on_combined_data(self, fmt: str, matrix: dict, source_map: dict,
                          gen: int):
        if gen != self._load_gen:
            return  # stale result from a cancelled load
        self._source_map = source_map
        self._on_data(fmt, matrix, gen)

    def _fetch_live(self):
        fmt = self._fmt.currentText()
        self._prepare_load("fetch")
        gen = self._load_gen
        self._status.setText(f"Fetching {fmt} win-rates from MTGDecks\u2026")

        worker = _FetchWorker(fmt)
        worker.done.connect(lambda f, m: self._on_data(f, m, gen))
        self._wire_worker(worker)

    def _load_cached(self):
        fmt = self._fmt.currentText()
        self._prepare_load("cache")
        gen = self._load_gen
        self._status.setText(f"Loading cached {fmt} data\u2026")

        worker = _LoadWorker(fmt)
        worker.done.connect(lambda f, m: self._on_data(f, m, gen))
        self._wire_worker(worker)

    def _load_gauntlet(self):
        """Build a live gauntlet: top 12 meta decks with real matchup data."""
        fmt = self._fmt.currentText()
        since, field_since = self._since_dt(), self._field_since(fmt)
        self._prepare_load("gauntlet")
        gen = self._load_gen
        self._status.setText(f"Building {fmt} gauntlet from top 12 meta decks\u2026")

        def _do():
            from analysis.win_rates import get_meta_standings
            from analysis.archetypes import normalize as norm_arch

            # Get top 12 by appearances
            standings = get_meta_standings(fmt, top=12, since=field_since,
                                           sort_by="appearances")
            if not standings:
                return None, {}

            top_names = [s["archetype"] for s in standings]

            real, real_src = layered_real_matchups(fmt, since, norm_arch)

            # Build bidirectional matrix for just these 12 decks; every raw
            # spelling of a pair is pooled, not just the first one found (#32)
            pooled = {x.lower(): {y.lower(): v for y, v in ys.items()}
                      for x, ys in real.items()}
            tags = {(x.lower(), y.lower()): t for (x, y), t in real_src.items()}
            matrix = {}
            source = {}
            for a in top_names:
                matrix[a] = {}
                na = norm_arch(a).lower()
                for b in top_names:
                    if a == b:
                        continue
                    cell = pooled.get(na, {}).get(norm_arch(b).lower())
                    if cell:
                        matrix[a][b] = dict(cell)
                        source[(a, b)] = tags[(na, norm_arch(b).lower())]

            return matrix, source

        def _done(result):
            if result is None:
                self._on_error("No meta data available for gauntlet", gen)
                return
            matrix, src = result
            self._source_map = src
            filled = sum(1 for a in matrix for b in matrix[a] if matrix[a].get(b))
            total_possible = len(matrix) * (len(matrix) - 1)
            self._updated_lbl.setText(
                f"{fmt.upper()}  \u2022  Gauntlet: top {len(matrix)} decks, "
                f"{filled}/{total_possible} matchup cells filled from real data")
            self._on_data(fmt, matrix, gen)

        from gui.worker_threads import DataLoadWorker
        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda e: self._on_error(e, gen))
        self._wire_worker(w)

    def _open_paste_dialog(self):
        dlg = _PasteDialog(self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.result_matrix:
            fmt = self._fmt.currentText()
            self._load_source = "paste"
            self._source_map = {}
            self._on_data(fmt, dlg.result_matrix, self._load_gen)

    # ------------------------------------------------------------------
    # Data callbacks
    # ------------------------------------------------------------------

    def _on_error(self, msg: str, gen: int = -1):
        if gen != -1 and gen != self._load_gen:
            return  # stale error from a cancelled load
        self._grid_container.setVisible(False)
        self._status.setVisible(True)
        self._status.setText(theme.friendly_error(msg))

    def _on_data(self, fmt: str, matrix: dict, gen: int = -1):
        if gen != -1 and gen != self._load_gen:
            return  # stale result from a cancelled load
        self._loaded_format = fmt

        if not matrix:
            self._grid_container.setVisible(False)
            self._status.setVisible(True)
            # Hero-sized empty message — same styling as theme.empty_state_label
            # so the tab feels intentional rather than broken.
            if self._load_source == "cache":
                title = f"No cached matchup data for {fmt.capitalize()}"
                hint = ("Click <b>Real Match Data (DB)</b> or "
                        "<b>MTGDecks Live</b> above to populate the cache.")
            elif self._load_source == "combined":
                title = f"No match data found for {fmt.capitalize()}"
                hint = ("Run the MTGMelee scraper, or click "
                        "<b>MTGDecks Live</b> to fetch from the web.")
            else:
                title = f"No matchup data for {fmt.capitalize()}"
                hint = ("Try <b>Real Match Data (DB)</b> or "
                        "<b>MTGDecks Live</b> above.")
            self._status.setTextFormat(Qt.TextFormat.RichText)
            self._status.setText(
                f"<div style='color: {theme.TEXT}; text-align: center;"
                f" line-height: 1.6;'>"
                f"<div style='font-size: 14px; margin-bottom: 6px;'>"
                f"{title}</div>"
                f"<div style='color: {theme.TEXT_DIM}; font-size: 11px;'>"
                f"{hint}</div></div>"
            )
            return

        self._current_matrix = matrix
        # Use the format the data was loaded for, NOT the current combo value
        filtered, ordered = self._filter_to_meta(matrix, fmt)
        # As many decks as fit with readable cells: at 24 columns every cell was "48%..."
        # under a header like "AZ...O" (2026-12-31). A pasted table is shown whole.
        fits = max(8, (self.width() - 260) // 105)
        if self._load_source != "paste" and len(ordered) > fits:
            filtered, ordered = self._build_filtered(matrix, ordered[:fits])
        self._draw_grid(filtered, ordered, total_archetypes=len(matrix), fmt=fmt)

        # Summary bar
        n_archetypes = len(ordered)
        total_cells = sum(len(v) for v in filtered.values())
        stats = [f"{n_archetypes} archetypes", f"{total_cells} matchup cells"]
        self._summary_bar.update(fmt.upper() + " MATCHUPS", stats)

        # Update last-updated label
        if self._load_source == "combined":
            self._updated_lbl.setText("")      # the line above the grid says where the cells come from
        else:
            try:
                from db.matchup_queries import get_last_updated
                ts = get_last_updated(fmt)
                self._updated_lbl.setText(
                    f"{fmt.upper()}  \u2022  "
                    f"Last updated: {ts[:10] if ts else 'just now'}"
                )
            except Exception:
                self._updated_lbl.setText(f"{fmt.upper()}")

    # ------------------------------------------------------------------
    # Meta filtering
    # ------------------------------------------------------------------

    def _filter_to_meta(self, matrix: dict, format_name: str, top: int = 30):
        """
        Return (filtered_matrix, ordered_archetypes) keeping only the top-N
        archetypes, sorted by relevance.

        Strategy:
          1. Try matching meta standings names to matrix keys (normalized).
          2. If overlap is good (≥40% of meta names found), use meta order.
          3. Otherwise fall back to sorting by data density (most matchup
             cells first) — this handles real match data where melee.gg
             names don't match the local archetype naming.
        """
        # -- Sort by data density (always available) --
        by_density = sorted(matrix.keys(),
                            key=lambda a: -len(matrix.get(a, {})))[:top]

        try:
            from analysis.win_rates import get_meta_standings
            standings = get_meta_standings(format_name, top=top, min_appearances=2,
                                           since=self._field_since(format_name), sort_by="appearances")
        except Exception:
            standings = []

        if not standings:
            return self._build_filtered(matrix, by_density)

        # -- Try name matching --
        from analysis.archetypes import normalize as norm_arch

        # Normalize matrix keys: norm_lower → original_key
        norm_to_orig = {}
        for k in matrix:
            nk = norm_arch(k).lower()
            norm_to_orig.setdefault(nk, k)

        ordered = []
        used    = set()

        for s in standings:
            meta_low = norm_arch(s["archetype"]).lower()

            # Exact normalized match
            if meta_low in norm_to_orig and meta_low not in used:
                used.add(meta_low)
                ordered.append(norm_to_orig[meta_low])
                continue

            # Substring match
            for nk, orig in norm_to_orig.items():
                if nk not in used and (meta_low in nk or nk in meta_low):
                    used.add(nk)
                    ordered.append(orig)
                    break

        overlap_pct = len(ordered) / len(standings) if standings else 0
        # Debug removed — was: [HEATMAP] _filter_to_meta overlap info

        if overlap_pct >= 0.4:
            # Good overlap — use meta-share ordering
            return self._build_filtered(matrix, ordered)
        else:
            # Poor overlap (real match data vs different naming) — use data density
            pass  # poor name overlap — using data-density sort
            return self._build_filtered(matrix, by_density)

    @staticmethod
    def _build_filtered(matrix: dict, ordered: list):
        """Build a filtered matrix containing only the ordered archetypes."""
        # Drop archetypes with no cell against anyone left: a top-by-meta-share
        # deck without match data was a blank row AND a blank column (seven of 21
        # columns on Standard, 2026-12-29). Repeat until stable.
        # A result known one way round is known the other way: Gruul Aggro vs
        # Izzet Prowess 29% (7) left Izzet Prowess vs Gruul Aggro blank.
        matrix = {a: dict(v) for a, v in matrix.items()}
        for a in list(matrix):
            for b, mu in list(matrix[a].items()):
                if a != b and a not in matrix.setdefault(b, {}):
                    matrix[b][a] = dict(mu, winrate=1.0 - mu["winrate"])
        # A deck with a handful of matches in the whole grid is a row of 0% / 100%.
        def _n(a):
            return sum((mu.get("matches") or 0) for mu in matrix.get(a, {}).values())
        if any(_n(a) for a in ordered if a in matrix):
            best = lambda a: max((mu.get("matches") or 0) for mu in matrix[a].values()) if matrix.get(a) else 0
            ordered = [a for a in ordered if a not in matrix or not _n(a)
                       or (_n(a) >= 20 and best(a) >= 20)]
        ordered = [a for a in ordered if a in matrix]
        while True:
            keep = set(ordered)
            has = {a for a in ordered if any(b in keep and b != a for b in matrix.get(a, {}))}
            has |= {b for a in ordered for b in matrix.get(a, {}) if b in keep and b != a}
            if len(has) == len(ordered) or not has:
                break
            ordered = [a for a in ordered if a in has]
        ordered_set = set(ordered)
        filtered = {
            a: {b: v for b, v in matrix.get(a, {}).items() if b in ordered_set}
            for a in ordered
        }
        return filtered, ordered

    # ------------------------------------------------------------------
    # Grid drawing
    # ------------------------------------------------------------------

    def _draw_grid(self, matrix: dict, ordered_archetypes: list = None,
                   total_archetypes: int = None, fmt: str = ""):
        archetypes = ordered_archetypes if ordered_archetypes is not None \
                     else sorted(matrix.keys())
        n = len(archetypes)
        source_map = self._source_map
        ncols = n + 1  # +1 for Overall column at index 0

        # Load team notes for this format
        try:
            from db.matchup_queries import get_matchup_notes
            notes = get_matchup_notes(fmt) if fmt else {}
        except Exception:
            notes = {}
        self._grid_archetypes = archetypes
        self._grid_format = fmt
        self._grid_notes = notes

        # _MatchupTableWidget (GR-2): archetype columns fill the viewport
        # width (instead of a fixed 72px/column that leaves the tail of a
        # wide window empty) and their header text is elided with a
        # collision-free middle-out scheme -- see class docstring.
        tbl = _MatchupTableWidget(n, ncols, archetypes)
        tbl.setItemDelegate(_HeatCellDelegate(tbl))  # paint cell fills despite the global ::item QSS
        # CRITICAL: The global stylesheet sets QTableWidget::item { padding }
        # which prevents setBackground() from working. Override with a
        # stylesheet that does NOT touch background at all — only padding/border.
        # The "color: white" on ::item is needed so Qt enters "styled" mode
        # but still respects BackgroundRole from setBackground().
        tbl.setStyleSheet("")  # clear inherited styles
        tbl.setAlternatingRowColors(False)
        # Apply via palette instead of stylesheet for cell backgrounds
        from PyQt6.QtGui import QPalette
        pal = tbl.palette()
        pal.setColor(QPalette.ColorRole.Base, QColor(theme.BG))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(theme.BG))
        tbl.setPalette(pal)
        # Column 0 ("Overall") keeps its literal label -- only the N
        # archetype columns (1..n) get the elide treatment, handled
        # entirely inside _MatchupTableWidget.apply_layout().
        tbl.setHorizontalHeaderItem(0, QTableWidgetItem("Overall"))
        tbl.setVerticalHeaderLabels(archetypes)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionMode(QTableWidget.SelectionMode.NoSelection)

        hh = tbl.horizontalHeader()
        vh = tbl.verticalHeader()
        vh.setDefaultSectionSize(26)
        vh.setDefaultAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

        header_font = QFont()
        header_font.setPointSize(8)
        tbl.horizontalHeader().setFont(header_font)
        tbl.verticalHeader().setFont(header_font)
        # Re-run column sizing/eliding now that the header font is final
        # (the constructor's first pass used the default font's metrics).
        tbl.apply_layout()

        # Populate Overall column (index 0) — weighted avg WR across all matchups
        for ri, arch_a in enumerate(archetypes):
            opps = matrix.get(arch_a, {})
            total_w = 0.0
            total_n = 0
            for arch_b, mu in opps.items():
                m = mu.get("matches", 0) or 1
                total_w += mu["winrate"] * m
                total_n += m
            if total_n > 0:
                overall_wr = total_w / total_n
                pct = round(overall_wr * 100)
                item = QTableWidgetItem(f"{pct}%")
                o_neutral = theme.matchup_cell_neutral(overall_wr, total_n)
                item.setBackground(QColor(*theme.NEUTRAL_CELL) if o_neutral else _wr_bg(overall_wr))
                item.setForeground(QColor(208, 212, 224) if o_neutral else _heatmap_fg(overall_wr))
                bold = QFont(); bold.setBold(True); item.setFont(bold)
                item.setToolTip(
                    f"{arch_a}\nOverall WR: {pct}% (weighted by sample size)\n"
                    f"Total matches: n={total_n:,}"
                    + ("\nThe range around it includes 50%: shown grey." if o_neutral else "")
                )
            else:
                item = QTableWidgetItem("\u2014")
                item.setBackground(QColor(40, 40, 50))
                item.setForeground(QColor(theme.TEXT_DIM))
                total_n = 0
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            tbl.setItem(ri, 0, item)

        # Populate matchup cells (columns 1..n)
        for ri, arch_a in enumerate(archetypes):
            for ci, arch_b in enumerate(archetypes):
                col = ci + 1  # offset by 1 for Overall column
                if arch_a == arch_b:
                    item = QTableWidgetItem("\u2014")
                    item.setBackground(QColor(40, 40, 50))
                    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    item.setForeground(QColor(theme.TEXT_DIM))
                else:
                    matchup = matrix.get(arch_a, {}).get(arch_b)
                    if matchup is None:
                        item = QTableWidgetItem("")
                        item.setBackground(QColor(35, 35, 45))
                    else:
                        wr = matchup["winrate"]
                        matches = matchup.get("matches", 0) or 0
                        pct = round(wr * 100)
                        src = source_map.get((arch_a, arch_b))
                        marker = {"real": "\u2605", "real_ban": "\u2606", "real_all": "\u2606", "untapped": "\u2022"}.get(src, "")
                        # The sample size is part of the number: "100%" off 2 matches and
                        # "58%" off 140 looked equally authoritative without it.
                        n_txt = f" ({matches})" if matches else ""
                        item = QTableWidgetItem(f"{pct}%{marker}{n_txt}")
                        # GR-8: tint by sample size, not just win rate -- a
                        # 100%-off-1-match cell must read as visibly less
                        # certain than a robust same-WR cell (theme.winrate_bg_n
                        # is a linear alpha ramp by N, opaque at N>=20;
                        # additive helper, winrate_bg/winrate_fg untouched).
                        neutral = theme.matchup_cell_neutral(wr, matches)
                        item.setBackground(theme.matchup_cell_bg(wr, matches))
                        item.setForeground(QColor(208, 212, 224) if neutral else _heatmap_fg(wr))
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                        verdict = _wr_label(wr)
                        src_tag = {
                            "real":     "Real match data, this timeframe",
                            "real_ban": "Real match data since the last ban (too few in this timeframe)",
                            "real_all": "Real match data from all dates (too few since the last ban)",
                            "scraped":  "Scraped (MTGDecks)",
                            "untapped": "Untapped MTGA Bo3 ladder",
                        }.get(src, "Scraped (MTGDecks)")
                        tooltip = (
                            f"{arch_a}  vs  {arch_b}\n"
                            f"Win rate: {pct}%  ({verdict})\n"
                            f"Source: {src_tag}"
                        )
                        # N always shown (GR-8) -- a 0-match cell is exactly
                        # the "no confidence" case the low-N tint is flagging.
                        tooltip += f"\nMatches logged: {matches:,}"
                        if matches:
                            from analysis.wilson import wilson_bounds
                            lo, hi = wilson_bounds(round(wr * matches), matches)
                            tooltip += f"\n95% range: {lo:.0%} to {hi:.0%}"
                            if neutral:
                                tooltip += "  (includes 50%: no clear edge, cell shown grey)"
                        if matches < theme.LOW_N_THRESHOLD:
                            tooltip += "  (low sample size \u2014 cell shown faded)"
                        cell_note = notes.get((arch_a, arch_b), "")
                        if cell_note:
                            tooltip += f"\n\nTeam Note:\n{cell_note}"
                        tooltip += "\n\nRight-click to add/edit note"
                        item.setToolTip(tooltip)
                        low_n = 0 < matches < theme.LOW_N_THRESHOLD
                        if low_n:
                            item.setForeground(QColor(theme.TEXT_DIM))
                        elif (pct < 43 or pct > 57) and not neutral:
                            f = QFont()
                            f.setBold(True)
                            item.setFont(f)

                tbl.setItem(ri, col, item)

        # Column widths (including the dead-gutter fill + header eliding)
        # are fully owned by _MatchupTableWidget.apply_layout(), called
        # above and again on every resizeEvent -- no separate fixed-width
        # pass needed here.
        tbl.verticalHeader().setMinimumSectionSize(26)
        tbl.verticalHeader().setMaximumSectionSize(44)
        tbl.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)

        # Clear existing grid content
        while self._grid_layout.count():
            child = self._grid_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        vl = self._grid_layout

        # Info label
        if total_archetypes and total_archetypes > n:
            filter_note = "the most played (a wider window fits more)  \u00b7  "
        else:
            filter_note = ""
        cells = [(a, b) for a in archetypes for b in matrix.get(a, {}) if a != b]
        n_real = sum(1 for k in cells if source_map.get(k) == "real")
        src_note = ""
        if cells and source_map:
            older = {t: sum(1 for k in cells if source_map.get(k) == t) for t in ("real_ban", "real_all")}
            other = len(cells) - n_real - sum(older.values())
            src_note = (f"  \u00b7  real results: {n_real} cells from this timeframe (\u2605)"
                        + (f", {older['real_ban']} since the last ban (\u2606)" if older["real_ban"] else "")
                        + (f", {older['real_all']} from all dates (\u2606)" if older["real_all"] else "")
                        + (f"  \u00b7  {other} from MTGDecks or the Arena ladder" if other else ""))
        try:
            from analysis.win_rates import get_event_scope
            if get_event_scope():
                src_note += (f"  \u00b7  NOT split by paper/online: the {get_event_scope()} switch "
                             "picks which decks are listed, the results pool both")
        except Exception:
            pass
        info = QLabel(
            f"{n} archetypes  \u00b7  {filter_note}"
            f"Row = your deck  \u00b7  Column = opponent  \u00b7  Cell = your win % (matches)"
            f"{src_note}"
        )
        info.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px; padding: 4px;")
        vl.addWidget(info)

        # Low-coverage warning for sparse formats
        if n < 8 and fmt and fmt.lower() != "standard":
            warn = QLabel(
                f"Limited data \u2014 only {n} archetypes with 20+ matches for "
                f"{fmt.capitalize()}. Run more {fmt.capitalize()} scrapes "
                f"(MTGMelee or MTGDecks) to improve coverage."
            )
            warn.setWordWrap(True)
            warn.setStyleSheet(
                f"color: {theme.WARN}; font-size: 10px; padding: 4px; "
                f"background: #1a1510; border-radius: 3px;"
            )
            vl.addWidget(warn)

        # Right-click context menu for team notes
        tbl.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        tbl.customContextMenuRequested.connect(
            lambda pos, t=tbl: self._show_note_menu(t, pos))

        vl.addWidget(tbl, 1)

        self._status.setVisible(False)
        self._grid_container.setVisible(True)

    # ------------------------------------------------------------------
    # Team notes (right-click on matchup cell)
    # ------------------------------------------------------------------

    def _show_note_menu(self, tbl: QTableWidget, pos):
        item = tbl.itemAt(pos)
        if not item:
            return
        row = tbl.row(item)
        col = tbl.column(item)
        archetypes = getattr(self, "_grid_archetypes", [])
        fmt = getattr(self, "_grid_format", "")
        if not archetypes or col < 1:
            return  # skip Overall column
        arch_a = archetypes[row] if row < len(archetypes) else None
        arch_b = archetypes[col - 1] if (col - 1) < len(archetypes) else None
        if not arch_a or not arch_b or arch_a == arch_b:
            return

        notes = getattr(self, "_grid_notes", {})
        existing = notes.get((arch_a, arch_b), "")

        menu = QMenu(self)
        edit_action = menu.addAction("Add/Edit Note\u2026" if not existing else "Edit Note\u2026")
        clear_action = None
        if existing:
            menu.addSeparator()
            clear_action = menu.addAction("Clear Note")

        action = menu.exec(tbl.viewport().mapToGlobal(pos))
        if action is None:
            return

        if action == clear_action:
            from db.matchup_queries import save_matchup_note
            save_matchup_note(fmt, arch_a, arch_b, "")
            self._grid_notes.pop((arch_a, arch_b), None)
            # Update tooltip — strip note section
            tip = item.toolTip()
            if "\n\nTeam Note:" in tip:
                tip = tip.split("\n\nTeam Note:")[0] + "\n\nRight-click to add/edit note"
            item.setToolTip(tip)
            return

        if action == edit_action:
            dlg = QDialog(self)
            dlg.setWindowTitle(f"Note: {arch_a} vs {arch_b}")
            dlg.setStyleSheet(f"background: {theme.BG}; color: {theme.TEXT};")
            layout = QVBoxLayout(dlg)

            text_edit = QPlainTextEdit()
            text_edit.setPlainText(existing)
            text_edit.setMinimumSize(400, 180)
            text_edit.setStyleSheet(
                f"background: {theme.PANEL}; color: {theme.TEXT}; "
                f"border: 1px solid {theme.ACCENT}; padding: 6px;"
            )
            layout.addWidget(text_edit)

            btns = QDialogButtonBox(
                QDialogButtonBox.StandardButton.Ok
                | QDialogButtonBox.StandardButton.Cancel
            )
            btns.accepted.connect(dlg.accept)
            btns.rejected.connect(dlg.reject)
            layout.addWidget(btns)

            if dlg.exec() == QDialog.DialogCode.Accepted:
                note = text_edit.toPlainText().strip()
                from db.matchup_queries import save_matchup_note
                save_matchup_note(fmt, arch_a, arch_b, note)
                if note:
                    self._grid_notes[(arch_a, arch_b)] = note
                else:
                    self._grid_notes.pop((arch_a, arch_b), None)
                # Update tooltip
                tip = item.toolTip()
                if "\n\nTeam Note:" in tip:
                    tip = tip.split("\n\nTeam Note:")[0]
                else:
                    tip = tip.replace("\n\nRight-click to add/edit note", "")
                if note:
                    tip += f"\n\nTeam Note:\n{note}"
                tip = tip.rstrip() + "\n\nRight-click to add/edit note"
                item.setToolTip(tip)

    # ------------------------------------------------------------------
    # Meta Equilibrium dialog
    # ------------------------------------------------------------------

    def _show_equilibrium(self):
        """Open a dialog showing Nash equilibrium and RPS cycles."""
        fmt = self._fmt.currentText()
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Meta Equilibrium \u2014 {fmt.capitalize()}")
        dlg.setMinimumSize(750, 550)
        dlg.setStyleSheet(f"background: {theme.BG}; color: {theme.TEXT};")

        layout = QVBoxLayout(dlg)

        status = QLabel("Computing equilibrium\u2026")
        status.setStyleSheet(f"color: {theme.TEXT_DIM};")
        layout.addWidget(status)

        # Run analysis in this thread (it's fast — cached data, numpy math)
        try:
            from analysis.equilibrium import analyze_metagame
            from analysis.archetypes import normalize
            # the same results as the grid: the window alone held no matches at 2 weeks
            grid, _src = layered_real_matchups(fmt, self._since_dt(), normalize)
            result = analyze_metagame(fmt, since=self._field_since(fmt), top=15, method="nash",
                                      matchup_data=shrunk_pairs(grid))
        except Exception as e:
            status.setText(theme.friendly_error(e))
            dlg.exec()
            return

        eq = result.get("equilibrium")
        cycles = result.get("cycles", [])

        if not eq or not eq.archetypes:
            status.setText(
                f"Not enough matchup data for {fmt}. "
                f"Pick a longer timeframe."
            )
            dlg.exec()
            return

        status.setText(
            f"Nash equilibrium for {fmt.upper()} \u2014 "
            f"{len(eq.archetypes)} archetypes analyzed"
            + ("" if eq.converged else " (did not fully converge)")
        )

        # ── Equilibrium table ────────────────────────────────────────
        layout.addWidget(QLabel("Optimal vs Actual Meta Shares:"))

        tbl = QTableWidget()
        tbl.setColumnCount(5)
        tbl.setHorizontalHeaderLabels(
            ["Archetype", "Current", "Optimal", "Delta", "Status"])
        hh = tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, 5):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        tbl.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)

        # Sort by absolute delta (biggest mismatch first)
        sorted_archs = sorted(
            eq.archetypes,
            key=lambda a: -abs(eq.deltas[a])
        )
        tbl.setRowCount(len(sorted_archs))

        for ri, a in enumerate(sorted_archs):
            cur = eq.current_shares[a] * 100
            opt = eq.optimal_shares[a] * 100
            d = eq.deltas[a] * 100
            st = eq.statuses[a]

            tbl.setItem(ri, 0, QTableWidgetItem(a))

            cur_item = QTableWidgetItem(f"{cur:.1f}%")
            cur_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            tbl.setItem(ri, 1, cur_item)

            opt_item = QTableWidgetItem(f"{opt:.1f}%")
            opt_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if opt > 0.5:
                opt_item.setForeground(QColor(theme.OK))
            tbl.setItem(ri, 2, opt_item)

            sign = "+" if d > 0 else ""
            d_item = QTableWidgetItem(f"{sign}{d:.1f}%")
            d_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            d_clr = (QColor(theme.OK) if d > 2 else
                     QColor(theme.ERR) if d < -2 else
                     QColor(theme.TEXT_DIM))
            d_item.setForeground(d_clr)
            tbl.setItem(ri, 3, d_item)

            st_item = QTableWidgetItem(st)
            st_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            st_clr = {"Underplayed": QColor("#f0c040"),
                       "Overplayed": QColor(theme.ERR),
                       "Balanced": QColor(theme.TEXT_DIM)}.get(st, QColor(theme.TEXT))
            st_item.setForeground(st_clr)
            f = st_item.font(); f.setBold(True); st_item.setFont(f)
            tbl.setItem(ri, 4, st_item)

        layout.addWidget(tbl, 1)

        # ── RPS Cycles ───────────────────────────────────────────────
        if cycles:
            layout.addWidget(QLabel(
                f"Rock-Paper-Scissors Cycles ({len(cycles)} found):"
            ))

            cycle_tbl = QTableWidget()
            cycle_tbl.setColumnCount(4)
            cycle_tbl.setHorizontalHeaderLabels(
                ["A beats B", "B beats C", "C beats A", "Strength"])
            ch = cycle_tbl.horizontalHeader()
            for c in range(4):
                ch.setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch)
            cycle_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            cycle_tbl.setRowCount(min(len(cycles), 10))

            for ri, cyc in enumerate(cycles[:10]):
                a, b, cc = cyc.archetypes
                w1, w2, w3 = cyc.win_rates

                tbl_items = [
                    f"{a} > {b} ({w1*100:.0f}%)",
                    f"{b} > {cc} ({w2*100:.0f}%)",
                    f"{cc} > {a} ({w3*100:.0f}%)",
                    f"{cyc.strength*100:.1f}%",
                ]
                for ci, text in enumerate(tbl_items):
                    item = QTableWidgetItem(text)
                    if ci == 3:
                        item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                        strength_clr = (QColor(theme.ERR) if cyc.strength > 0.58 else
                                        QColor(theme.WARN) if cyc.strength > 0.55 else
                                        QColor(theme.TEXT_DIM))
                        item.setForeground(strength_clr)
                    cycle_tbl.setItem(ri, ci, item)

            layout.addWidget(cycle_tbl)
        else:
            layout.addWidget(QLabel(
                "No Rock-Paper-Scissors cycles detected (need WR \u226553% on all edges)."
            ))

        # ── Interpretation ───────────────────────────────────────────
        underplayed = [a for a in sorted_archs if eq.statuses[a] == "Underplayed"
                       and eq.optimal_shares[a] > 0.01]
        overplayed = [a for a in sorted_archs if eq.statuses[a] == "Overplayed"
                      and eq.current_shares[a] > 0.03]
        if underplayed or overplayed:
            tip_parts = []
            if underplayed:
                names = ", ".join(underplayed[:3])
                tip_parts.append(f"Played less than their results suggest: {names}")
            if overplayed:
                names = ", ".join(overplayed[:3])
                tip_parts.append(f"Played more than their results suggest: {names}")
            tip_parts.append("Solved from recorded results, mostly older than this timeframe, as if everyone "
                             "picked perfectly. A hint, not a forecast.")
            tip = QLabel("\n".join(tip_parts))
            tip.setWordWrap(True)
            tip.setStyleSheet(
                f"color: {theme.ACCENT}; font-size: 11px; padding: 6px; "
                f"background: {theme.PANEL}; border-radius: 4px;"
            )
            layout.addWidget(tip)

        # ── Monte Carlo Simulation ───────────────────────────────────
        mc_bar = QWidget()
        mc_bar.setStyleSheet(f"background: {theme.PANEL}; border-radius: 4px;")
        mc_layout = QVBoxLayout(mc_bar)
        mc_layout.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM)
        mc_layout.setSpacing(6)

        mc_header = QLabel("Monte Carlo Tournament Simulation")
        mc_header.setStyleSheet(f"color: {theme.ACCENT}; font-weight: bold;")
        mc_layout.addWidget(mc_header)

        mc_controls = QHBoxLayout()

        from PyQt6.QtWidgets import QSpinBox
        players_lbl = QLabel("Players:")
        players_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        mc_controls.addWidget(players_lbl)
        players_spin = QSpinBox()
        players_spin.setRange(32, 2000)
        players_spin.setValue(128)
        players_spin.setSingleStep(32)
        mc_controls.addWidget(players_spin)

        rounds_lbl = QLabel("Rounds:")
        rounds_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        mc_controls.addWidget(rounds_lbl)
        rounds_spin = QSpinBox()
        rounds_spin.setRange(4, 15)
        rounds_spin.setValue(7)
        mc_controls.addWidget(rounds_spin)

        sims_lbl = QLabel("Simulations:")
        sims_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        mc_controls.addWidget(sims_lbl)
        sims_spin = QSpinBox()
        sims_spin.setRange(1000, 100000)
        sims_spin.setValue(10000)
        sims_spin.setSingleStep(1000)
        mc_controls.addWidget(sims_spin)

        run_mc_btn = QPushButton("Run Simulation")
        run_mc_btn.setStyleSheet(theme.btn_primary())
        mc_controls.addWidget(run_mc_btn)
        mc_controls.addStretch()
        mc_layout.addLayout(mc_controls)

        mc_status = QLabel("Configure parameters and click Run Simulation.")
        mc_status.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        mc_layout.addWidget(mc_status)

        mc_result_tbl = QTableWidget()
        mc_result_tbl.setColumnCount(3)
        mc_result_tbl.setHorizontalHeaderLabels(["Archetype", "Top-8 Rate", "Sim Win Rate"])
        mc_result_tbl.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2):
            mc_result_tbl.horizontalHeader().setSectionResizeMode(
                c, QHeaderView.ResizeMode.ResizeToContents)
        mc_result_tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        mc_result_tbl.setVisible(False)
        mc_layout.addWidget(mc_result_tbl)
        layout.addWidget(mc_bar)

        # Wire Run button
        _mc_worker_ref = [None]

        def _run_monte_carlo():
            run_mc_btn.setEnabled(False)
            mc_status.setText("Running simulation…")
            mc_result_tbl.setVisible(False)

            worker = _MonteCarloWorker(
                result=result,
                players=players_spin.value(),
                rounds=rounds_spin.value(),
                simulations=sims_spin.value(),
            )
            _mc_worker_ref[0] = worker

            def _on_done(sim_result):
                mc_result_tbl.setRowCount(len(sim_result.top8_rates))
                for ri, (arch, rate) in enumerate(sim_result.top8_rates.items()):
                    mc_result_tbl.setItem(ri, 0, QTableWidgetItem(arch))

                    rate_item = QTableWidgetItem(f"{rate*100:.2f}%")
                    rate_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    clr = (QColor(theme.OK) if rate > 0.10 else
                           QColor(theme.WARN) if rate > 0.06 else
                           QColor(theme.TEXT))
                    rate_item.setForeground(clr)
                    mc_result_tbl.setItem(ri, 1, rate_item)

                    wr = sim_result.win_rates.get(arch, 0)
                    wr_item = QTableWidgetItem(f"{wr*100:.1f}%")
                    wr_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                    mc_result_tbl.setItem(ri, 2, wr_item)

                mc_result_tbl.setVisible(True)
                mc_status.setText(
                    f"Done — {sim_result.simulations:,} tournaments simulated. "
                    f"Top-8 rate = appearances / (simulations × top_cut)."
                )
                run_mc_btn.setEnabled(True)
                worker.deleteLater()

            def _on_error(msg):
                mc_status.setText(theme.friendly_error(msg))
                run_mc_btn.setEnabled(True)
                worker.deleteLater()

            worker.finished_ok.connect(_on_done)
            worker.error.connect(_on_error)
            worker.start()

        run_mc_btn.clicked.connect(_run_monte_carlo)

        dlg.exec()

    # ------------------------------------------------------------------
    # Gauntlet deck export (for mtg-sim)
    # ------------------------------------------------------------------

    def _export_gauntlet_decks(self):
        """Export top meta average decklists as .txt files for mtg-sim."""
        import os
        from PyQt6.QtWidgets import QFileDialog, QMessageBox

        fmt = self._fmt.currentText()
        weeks_val = self._TIMEFRAME_OPTIONS[self._tf.currentIndex()][1] or 8

        # Pick export directory
        sim_decks = os.path.join(
            os.path.dirname(__file__), "..", "..", "..", "mtg-sim", "decks"
        )
        if not os.path.isdir(sim_decks):
            sim_decks = os.path.join(os.path.dirname(__file__), "..", "..", "exports")

        export_dir = QFileDialog.getExistingDirectory(
            self, "Export Gauntlet Decks", sim_decks)
        if not export_dir:
            return

        try:
            from analysis.gauntlet_builder import build_gauntlet
            result = build_gauntlet(
                fmt, top=12, weeks=weeks_val, export_dir=export_dir,
            )
        except Exception as e:
            QMessageBox.warning(self, "Gauntlet Export", theme.friendly_error(e))
            return

        n = result["archetypes"]
        out = result.get("exported_to", export_dir)
        toast_info(
            self, "Gauntlet Export",
            f"Exported {n} average decklists + field.csv to:\n{out}\n\n"
            f"Total lists analyzed: {result['total_decks_analyzed']:,}\n"
            f"Format: mtg-sim compatible .txt files"
        )

    # Gauntlet export / import
    # ------------------------------------------------------------------

    def _export_gauntlet(self):
        """Export current matchup matrix as a shareable JSON file."""
        import json, os
        from datetime import datetime
        from PyQt6.QtWidgets import QFileDialog

        if not self._current_matrix:
            from PyQt6.QtWidgets import QMessageBox
            toast_info(self, "Export", "No matchup data loaded. Load data first.")
            return

        fmt = self._loaded_format or self._fmt.currentText()
        tf_label = self._TIMEFRAME_OPTIONS[self._tf.currentIndex()][0]

        export_data = {
            "type": "mtg_meta_gauntlet",
            "format": fmt,
            "timeframe": tf_label,
            "exported_at": datetime.now().isoformat(),
            "archetypes": sorted(self._current_matrix.keys()),
            "matchups": {},
            "sources": {},
        }

        for a, opps in self._current_matrix.items():
            export_data["matchups"][a] = {}
            for b, stats in opps.items():
                export_data["matchups"][a][b] = {
                    "winrate": stats.get("winrate", 0.5),
                    "matches": stats.get("matches", 0),
                }
                src = self._source_map.get((a, b), "unknown")
                export_data["sources"][f"{a} vs {b}"] = src

        exports_dir = os.path.join(os.path.dirname(__file__), "..", "..", "exports")
        os.makedirs(exports_dir, exist_ok=True)
        default_name = f"gauntlet_{fmt}_{datetime.now().strftime('%Y%m%d')}.json"
        default_path = os.path.join(exports_dir, default_name)

        path, _ = QFileDialog.getSaveFileName(
            self, "Export Gauntlet", default_path,
            "JSON Files (*.json);;All Files (*)")
        if not path:
            return

        with open(path, "w", encoding="utf-8") as f:
            json.dump(export_data, f, indent=2, ensure_ascii=False)

        self._updated_lbl.setText(f"Exported to {os.path.basename(path)}")


# ======================================================================
# Monte Carlo simulation worker
# ======================================================================

class _MonteCarloWorker(QThread):
    finished_ok = pyqtSignal(object)   # SimulationResult
    error       = pyqtSignal(str)

    def __init__(self, result: dict, players: int, rounds: int, simulations: int):
        super().__init__()
        self._result      = result
        self._players     = players
        self._rounds      = rounds
        self._simulations = simulations

    def run(self):
        try:
            from analysis.equilibrium import simulate_tournament
            import numpy as np

            eq = self._result.get("equilibrium")
            raw_matrix = self._result.get("matrix")  # may be None

            if not eq or not eq.archetypes:
                self.error.emit("No equilibrium data — load the heatmap first.")
                return

            # Build payoff matrix from equilibrium data if raw matrix not stored
            archs = eq.archetypes
            n = len(archs)
            idx = {a: i for i, a in enumerate(archs)}

            if raw_matrix is not None and hasattr(raw_matrix, "shape"):
                matrix = raw_matrix
            else:
                # Reconstruct from win_rates stored on eq object (if available)
                matrix = np.full((n, n), 0.5)
                if hasattr(eq, "win_rates"):
                    for a in archs:
                        for b in archs:
                            if a != b and (a, b) in eq.win_rates:
                                matrix[idx[a]][idx[b]] = eq.win_rates[(a, b)]

            sim_result = simulate_tournament(
                matrix=matrix,
                arch_list=archs,
                field_shares=eq.current_shares,
                players=self._players,
                rounds=self._rounds,
                top_cut=min(8, self._players // 8),
                simulations=self._simulations,
            )
            self.finished_ok.emit(sim_result)

        except Exception as e:
            import traceback
            self.error.emit(f"{e}\n{traceback.format_exc()[-300:]}")
