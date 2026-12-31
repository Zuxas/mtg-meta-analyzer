"""
Event Optimizer sub-tab — equity analysis for a given expected field.

Split from tournament_prep.py for maintainability.
"""
import functools
import re

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QSplitter, QTextEdit, QComboBox, QSpinBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QFrame,
    QCheckBox, QGroupBox, QScrollArea,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont

from gui.worker_threads import DataLoadWorker
from analysis.match_math import PLAN_SHIFT
import gui.theme as theme


def history_recs(recs, stale: bool) -> list:
    """The sideboard bullets, reworded when the numbers behind them are mostly
    pre-ban: "already favored at 54%" under "Not graded" read as current knowledge."""
    if not stale:
        return list(recs or [])
    out = []
    for rec in recs or []:
        rec = rec.replace("already favored at", "favored in pre-ban results at")
        if rec.startswith("Sideboard heavily for"):
            rec += " in pre-ban results"
        out.append(rec)
    return out


def field_lines(standings, players: int) -> str:
    """"Boros Energy x5" lines: each deck's share of the listed decks' lists, as a
    head count out of `players` (at least one each)."""
    total = max(1, sum(x.get("appearances", 1) for x in standings or []))
    return "\n".join(f"{s['archetype']} x{max(1, round(s.get('appearances', 1) / total * players))}"
                     for s in standings or [])


def pre_ban_headline(ban, since: int, total: int) -> str:
    """"7 of 7,612 matches are since the 2026-11-30 ban" when under half of the
    matches behind an analysis were played after the format's newest ban, else "".
    While it is non-empty the letter grade and the top-cut percentage are not shown:
    a forecast built on the old format misleads whatever is written beside it."""
    if not ban or not total or since >= total / 2:
        return ""
    return f"{since:,} of {total:,} matches are since the {ban['date']} ban"


def _skip_if_widgets_deleted(fn):
    """Drop a worker result that arrives after its widgets are gone.

    Every _done callback below runs when a DataLoadWorker finishes, which can
    be after the tab was torn down (fast tab-switching, app exit, a test that
    calls cleanup() while a load is in flight). Touching a widget whose C++
    side is already destroyed raises
    "RuntimeError: wrapped C/C++ object of type Q... has been deleted" out of
    the Qt callback, where nothing catches it -- observed crashing a probe
    harness at _refresh_deck_combo's self._deck_combo.blockSignals(True).

    Same shape as the existing guards in deck_analyzer.py / heatmap_tab.py,
    and deliberately narrow: ONLY the "has been deleted" RuntimeError is
    dropped, so genuine RuntimeErrors from the callback body still surface.
    """
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except RuntimeError as exc:
            if "has been deleted" in str(exc):
                return None
            raise
    return wrapper


# ---------------------------------------------------------------------------
# Event Optimizer sub-tab
# ---------------------------------------------------------------------------

class EventWidget(QWidget):
    open_checklist = pyqtSignal(str, str)   # (archetype, format): show it in the Prep Checklist
    def __init__(self, parent=None):
        super().__init__(parent)
        self._workers = []
        self._saved_decks = []
        self._loaded_deck = None
        self._build_ui()
        # Load saved decks for the initial format after UI is built
        from PyQt6.QtCore import QTimer
        QTimer.singleShot(300, self._refresh_deck_combo)

    def cleanup(self):
        from gui.worker_utils import stop_worker
        for w in self._workers:
            stop_worker(w)
        self._workers.clear()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # One-line subtitle disambiguating this surface (spec item 2)
        subtitle = QLabel("Build an expected field, get your equity")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 11px; "
            "padding: 4px 8px 0 8px; background: transparent; border: none;"
        )
        root.addWidget(subtitle)

        outer = QHBoxLayout()
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        root.addLayout(outer, 1)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        outer.addWidget(splitter)

        # ── Left: inputs (scrollable -- content stack is taller than the
        # panel's fixed width and must not force the whole app's minimum
        # window height, see harness/handoffs/mta-gui-polish-2026-07-10.md
        # min-height diagnosis) ─────────────────────────────────────────
        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        left_scroll.setMinimumWidth(270)
        left_scroll.setMaximumWidth(340)

        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD, theme.SPACE_MD, theme.SPACE_MD)
        lv.setSpacing(theme.SPACE_SM)

        # ── Event group ───────────────────────────────────────────────
        event_box = QGroupBox("Event")
        event_lv = QVBoxLayout(event_box)
        event_lv.setSpacing(theme.SPACE_XS)

        event_lv.addWidget(QLabel("Event type:"))
        self._event_type = QComboBox()
        self._event_type.addItems([
            "RCQ", "Regional Championship", "Pro Tour Qualifier / Open", "Custom"
        ])
        self._event_type.currentTextChanged.connect(self._on_event_type_changed)
        event_lv.addWidget(self._event_type)

        event_lv.addWidget(QLabel("Format:"))
        self._fmt = QComboBox()
        self._fmt.addItems(["standard", "pioneer", "modern", "legacy"])
        event_lv.addWidget(self._fmt)
        self._fmt.currentTextChanged.connect(self._on_fmt_changed)

        event_lv.addWidget(QLabel("Player count:"))
        self._players = QSpinBox()
        self._players.setRange(4, 5000)
        self._players.setValue(48)
        self._players.setSuffix(" players")
        event_lv.addWidget(self._players)

        self._struct_lbl = QLabel("")
        self._struct_lbl.setStyleSheet(f"color: {theme.ACCENT}; font-size: 11px;")
        self._struct_lbl.setWordWrap(True)
        event_lv.addWidget(self._struct_lbl)
        self._players.valueChanged.connect(self._update_struct_lbl)
        self._update_struct_lbl(48)

        lv.addWidget(event_box)

        # ── Deck group ────────────────────────────────────────────────
        deck_box = QGroupBox("Your Deck")
        deck_lv = QVBoxLayout(deck_box)
        deck_lv.setSpacing(theme.SPACE_XS)

        deck_lv.addWidget(QLabel("Timeframe:"))
        self._tf = QComboBox()
        for label, _ in theme.TIMEFRAME_OPTIONS:
            self._tf.addItem(label)
        self._tf.setCurrentText(theme.TIMEFRAME_DEFAULT)
        self._tf.currentIndexChanged.connect(
            lambda _: self._populate_arch_combo(self._fmt.currentText())
        )
        deck_lv.addWidget(self._tf)

        deck_lv.addWidget(QLabel("Load saved deck:"))
        self._deck_combo = QComboBox()
        self._deck_combo.addItem("— none —")
        self._deck_combo.currentIndexChanged.connect(self._on_deck_selected)
        deck_lv.addWidget(self._deck_combo)
        self._loaded_deck = None

        deck_lv.addWidget(QLabel("My archetype:"))
        self._my_arch = QComboBox()
        self._my_arch.setEditable(True)
        self._my_arch.lineEdit().setPlaceholderText("e.g. Boros Energy")
        deck_lv.addWidget(self._my_arch)

        lv.addWidget(deck_box)

        # ── Field group ───────────────────────────────────────────────
        field_box = QGroupBox("Expected Field")
        field_lv = QVBoxLayout(field_box)
        field_lv.setSpacing(theme.SPACE_XS)

        help_lbl = QLabel("One per line: 'Deck Name x4' or 'Deck Name 4'")
        help_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        help_lbl.setWordWrap(True)
        field_lv.addWidget(help_lbl)

        self._field_input = QTextEdit()
        self._field_input.setPlaceholderText(
            "Boros Energy x8\nAzorius Blink x5\nDimir Midrange x4\nMono Red Aggro x3"
        )
        self._field_input.setMinimumHeight(130)
        self._field_input.setMaximumHeight(220)
        field_lv.addWidget(self._field_input)

        from gui.icons_util import btn_icon
        self._meta_btn = QPushButton(btn_icon("refresh"), "Use Meta Distribution")
        self._meta_btn.setStyleSheet(theme.btn_secondary())
        self._meta_btn.setToolTip("Auto-fill field from current top meta archetypes by share %")
        self._meta_btn.clicked.connect(self._auto_populate_field)
        field_lv.addWidget(self._meta_btn)
        self._large_btn = QPushButton("Events with 8+ posted lists")
        self._large_btn.setStyleSheet(theme.btn_secondary())
        self._large_btn.setToolTip(
            "Fill the field from recent paper events (since the newest ban, or the last\n"
            "28 days when that ban is old) that posted 8 or more lists. That stands in for larger events (attendance is not on file; it can\n"
            "also mean fuller reporting). An RC is a large event; the usual field is\n"
            "mostly store-level ones. Needs 100+ such lists.")
        self._large_btn.clicked.connect(self._populate_large_field)
        field_lv.addWidget(self._large_btn)

        lv.addWidget(field_box)

        # Pinned under the scrolling inputs (visual pass 2026-12-31): always on screen.
        foot = QWidget()
        fv = QVBoxLayout(foot)
        fv.setContentsMargins(theme.SPACE_MD, theme.SPACE_SM, theme.SPACE_MD, theme.SPACE_SM)
        fv.setSpacing(theme.SPACE_XS)
        self._analyze_btn = QPushButton(btn_icon("analyze", color=theme.BTN_FG), "Analyze Field")
        self._analyze_btn.setStyleSheet(theme.btn_primary())
        self._analyze_btn.clicked.connect(self._run)
        fv.addWidget(self._analyze_btn)

        self._prep_btn = QPushButton(btn_icon("tournament"), "Generate Prep Package")
        self._prep_btn.setStyleSheet(theme.btn_secondary())
        self._prep_btn.setToolTip("Printable HTML: your 75 + field analysis + SB plans + gap warnings")
        self._prep_btn.clicked.connect(self._generate_prep_package)
        fv.addWidget(self._prep_btn)

        self._checklist_btn = QPushButton("Open in Prep Checklist")
        self._checklist_btn.setStyleSheet(theme.btn_secondary())
        self._checklist_btn.setToolTip("Show this archetype in the Prep Checklist: your saved deck of it if there is\n"
                                       "one, else the archetype without a saved deck (no plans).")
        self._checklist_btn.clicked.connect(self._emit_open_checklist)
        fv.addWidget(self._checklist_btn)

        self._gauntlet_btn = QPushButton(btn_icon("export"), "Export Gauntlet CSV")
        self._gauntlet_btn.setStyleSheet(theme.btn_secondary())
        self._gauntlet_btn.setToolTip("Export top meta decks as CSV for Team Resolve gauntlet pipeline")
        self._gauntlet_btn.clicked.connect(self._export_gauntlet)
        fv.addWidget(self._gauntlet_btn)

        from gui.widgets.status_row import StatusRow
        self._status_row = StatusRow()
        self._status = self._status_row.label()        # back-compat alias
        self._progress = self._status_row.progress()   # back-compat alias
        fv.addWidget(self._status_row)

        lv.addStretch()

        left_scroll.setWidget(left)
        left_col = QWidget()
        lcv = QVBoxLayout(left_col)
        lcv.setContentsMargins(0, 0, 0, 0)
        lcv.setSpacing(0)
        lcv.addWidget(left_scroll, 1)
        lcv.addWidget(foot)
        left_col.setMinimumWidth(270)
        left_col.setMaximumWidth(340)
        splitter.addWidget(left_col)

        # ── Right: results ─────────────────────────────────────────────
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD, theme.SPACE_MD, theme.SPACE_MD)
        rv.setSpacing(theme.SPACE_SM)

        # Header: grade + equity score
        hdr = QHBoxLayout()
        self._grade_lbl = QLabel("—")
        self._grade_lbl.setFont(QFont("Arial", 36, QFont.Weight.Bold))
        self._grade_lbl.setFixedWidth(70)
        self._grade_lbl.setToolTip(
            "Letter from the weighted win rate vs this field:\n"
            "A+ 57%+   A 54%+   B 52%+   C 50%+   D 47%+   F below 47%.\n"
            "Shown dim when the range around that number includes 50%:\n"
            "then the letter is not telling you much.")
        self._grade_lbl.setVisible(False)       # shown only when there is a letter
        hdr.addWidget(self._grade_lbl)

        info_col = QVBoxLayout()
        self._equity_lbl = QLabel("Run an analysis to see field positioning")
        self._equity_lbl.setFont(QFont("Arial", 13))
        self._wwr_lbl = QLabel("")
        self._wwr_lbl.setStyleSheet(f"color: {theme.TEXT_DIM};")
        self._top8_lbl = QLabel("")
        self._top8_lbl.setStyleSheet(f"color: {theme.ACCENT};")
        info_col.addWidget(self._equity_lbl)
        info_col.addWidget(self._wwr_lbl)
        info_col.addWidget(self._top8_lbl)
        hdr.addLayout(info_col)
        hdr.addStretch()
        rv.addLayout(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background: {theme.BORDER};")
        rv.addWidget(sep)

        # Matchup breakdown table
        rv.addWidget(QLabel("Matchup breakdown:"))
        from gui.widgets.table_helpers import keep_colors
        self._table = keep_colors(QTableWidget(0, 9))
        self._table.setHorizontalHeaderLabels(
            ["Archetype", "Count", "Encounter %", "Match WR", "Games 2-3 (est.)", "Exp. Rds", "Guides", "Verdict", "Plan"]
        )
        self._table.horizontalHeaderItem(8).setToolTip(
            "Whether the saved deck loaded above has a sideboard plan for this matchup:\n"
            "yes / draft (unfinished) / no. A dash = no saved deck of this archetype and\n"
            "format is loaded.")
        self._table.horizontalHeaderItem(2).setToolTip(
            "Chance of meeting this deck at least once, IF the field is the one entered\n"
            "above and every round's opponent is drawn from it at random. Published lists\n"
            "are top finishers, not everyone who entered, and Swiss rounds pair by record:\n"
            "read it as an estimate under those assumptions.")
        self._table.horizontalHeaderItem(6).setToolTip(
            "Guides (articles, primers, sideboard write-ups) on file: up-arrow = for\n"
            "your deck, down-arrow = for the opponent's deck. They are links to read --\n"
            "click the row. A guide changes a number here only if it lists cards to\n"
            "bring in; most do not.")
        self._table.horizontalHeaderItem(3).setToolTip(
            "Win rate in recorded tournament MATCHES (best of three) between the two\n"
            "decks, with the match count. ~ = an estimate, no matches on file.")
        self._table.horizontalHeaderItem(4).setToolTip(
            "Shown only where the loaded saved deck has a complete sideboard plan.\n"
            "An estimate: Match WR turned into a per-game rate, then moved by the\n"
            "difficulty YOU set on the plan (Easy +5 points, Hard -5, Medium 0).\n"
            "It does not know what the opponent brings in.")
        self._table.horizontalHeaderItem(7).setToolTip(
            "Favored / Unfavored: the range around the match win rate is wholly\n"
            "above / below 50%.\n"
            "Close: enough matches to say it is near even (range inside 44-56%).\n"
            "No clear edge / No clear disadvantage: the range includes 50% and leans that way --\n"
            "it may be even, it is not shown to be the other side.\n"
            "Too few matches: under 20. Unclear: a wide range around 50%.\n"
            "No data: an estimate.")
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(1, 9):
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.itemSelectionChanged.connect(self._on_matchup_selected)
        rv.addWidget(self._table, 2)   # all 12 rows visible; it used to stop at 5
        self._dates_note = QLabel("")
        self._dates_note.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        self._dates_note.setVisible(False)
        rv.addWidget(self._dates_note)

        # Recommendations / guide detail panel
        guide_hdr = QHBoxLayout()
        guide_hdr.addWidget(QLabel("Sideboard recommendations & guide analysis:"))
        self._guide_arch_lbl = QLabel("")
        self._guide_arch_lbl.setStyleSheet(f"color: {theme.ACCENT}; font-size: 11px;")
        guide_hdr.addWidget(self._guide_arch_lbl)
        guide_hdr.addStretch()
        rv.addLayout(guide_hdr)

        self._recs = QTextEdit()
        self._recs.setReadOnly(True)
        self._recs.setFont(QFont("Consolas", 10))
        self._recs.setStyleSheet(
            f"background: {theme.PANEL}; border: 1px solid {theme.BORDER}; "
            "border-radius: 3px; padding: 4px;"
        )
        self._recs.setHtml(
            f"<div style='color:{theme.TEXT_DIM}; padding:12px; line-height:1.5;'>"
            f"<b style='color:{theme.TEXT};'>No analysis yet.</b><br>"
            f"Pick your archetype, build an expected field (or press "
            f"<b>Use Meta Distribution</b>), then <b>Analyze Field</b> for your "
            f"equity grade, matchup breakdown and sideboard recommendations."
            f"</div>"
        )
        rv.addWidget(self._recs, 1)

        self._last_result = None

        splitter.addWidget(right)
        splitter.setSizes([300, 700])

        self._populate_arch_combo("standard")

    # ------------------------------------------------------------------
    def _update_struct_lbl(self, n=None):
        if n is None:
            n = self._players.value()
        from analysis.tournament import tournament_structure, RCQ_MIN_PLAYERS, x_loss_cutoff
        s = tournament_structure(n)
        if n < RCQ_MIN_PLAYERS:
            self._struct_lbl.setText(
                f"\u26a0  {n} players \u2014 below minimum ({RCQ_MIN_PLAYERS} required)")
            self._struct_lbl.setStyleSheet(f"color: {theme.LOSS}; font-size: 11px;")
        elif s["single_elim"]:
            self._struct_lbl.setText(
                f"3 rounds, single elimination  \u2022  All {n} in bracket")
            self._struct_lbl.setStyleSheet(f"color: {theme.ACCENT}; font-size: 11px;")
        else:
            max_l = x_loss_cutoff(n, s["rounds"], s["top_cut"])
            min_w = s["rounds"] - max_l
            self._struct_lbl.setText(
                f"{s['rounds']} rounds  \u2022  Top {s['top_cut']}  \u2022  "
                f"{s['threshold']} pts  \u2022  Need {min_w}-{max_l} or better")
            self._struct_lbl.setStyleSheet(f"color: {theme.ACCENT}; font-size: 11px;")

    def _on_event_type_changed(self, event_type: str):
        from analysis.tournament import EVENT_PRESETS
        preset = EVENT_PRESETS.get(event_type, EVENT_PRESETS["Custom"])
        lo, hi = preset["players_range"]
        self._players.setRange(lo, hi)
        self._players.setValue(preset["default_players"])

    def showEvent(self, event):
        """First open: load the user's deck, take the field from the meta and
        analyze, instead of an empty form that needs four steps."""
        super().showEvent(event)
        if getattr(self, "_opened", False):
            return
        self._opened = True
        if self._my_arch.currentText().strip() or self._field_input.toPlainText().strip():
            return
        try:
            from db.saved_decks import get_decks
            from gui.tabs.prep_checklist import default_deck
            decks = get_decks()
            deck = default_deck(decks)
            # Same deck the Prep Checklist settles on: best vs the field in that format.
            from analysis.deck_ev import compute_deck_ev
            best = (0.0, deck)
            for d in decks:
                if deck and (d.get("format") or "").lower() == (deck.get("format") or "").lower():
                    r = compute_deck_ev(d["id"], format_name=d["format"].lower())
                    if not r.get("error") and r["observed_share"] >= 0.50 and r["field_weighted_wr"] > best[0]:
                        best = (r["field_weighted_wr"], d)
            deck = best[1]
        except Exception:
            deck = None
        if deck and (deck.get("archetype") or "").strip():
            self.load_deck(deck)
            self._autorun = True
            self._auto_populate_field()

    def _on_fmt_changed(self, fmt):
        self._populate_arch_combo(fmt)
        self._refresh_deck_combo()

    def _refresh_deck_combo(self):
        """Populate the saved deck dropdown for the current format."""
        fmt = self._fmt.currentText()

        def _do():
            from db.saved_decks import get_decks
            return get_decks(fmt)

        @_skip_if_widgets_deleted
        def _done(decks):
            self._deck_combo.blockSignals(True)
            self._deck_combo.clear()
            self._deck_combo.addItem("— none —")
            self._saved_decks = decks
            for d in decks:
                label = f"{d['name']} ({sum(d.get('mainboard', {}).values())} cards)"
                self._deck_combo.addItem(label)
            want = (getattr(self, "_loaded_deck", None) or {}).get("id")
            self._deck_combo.setCurrentIndex(
                next((i + 1 for i, d in enumerate(decks) if d.get("id") == want), 0))
            self._deck_combo.blockSignals(False)
            if self._deck_combo.currentIndex() == 0:
                # the loaded deck is not one of this format's: the box now reads "none",
                # so nothing may go on using it (signals are blocked above)
                self._loaded_deck = None

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _on_deck_selected(self, idx):
        if idx <= 0:
            self._loaded_deck = None
            return
        decks = getattr(self, "_saved_decks", [])
        if idx - 1 >= len(decks):
            return
        deck = decks[idx - 1]
        self._loaded_deck = deck
        # Set archetype and format from the saved deck
        arch = deck.get("archetype", "")
        if arch:
            self._my_arch.setCurrentText(arch)
        fmt = deck.get("format", "")
        if fmt:
            self._fmt.setCurrentText(fmt)

    def load_deck(self, deck: dict):
        """Called externally (from My Decks tab) to load a specific deck."""
        fmt = deck.get("format", "")
        if fmt:
            self._fmt.setCurrentText(fmt)
        arch = deck.get("archetype", "") or deck.get("name", "")
        if arch:
            # Set the text directly in the editable combo (works even if not in dropdown)
            self._my_arch.setEditText(arch)
        self._loaded_deck = deck
        self._refresh_deck_combo()
        self._status.setText(f"Loaded: {deck.get('name', arch)}")

    def _since_dt(self):
        from datetime import datetime, timedelta
        weeks = theme.TIMEFRAME_OPTIONS[self._tf.currentIndex()][1]
        return (datetime.now() - timedelta(weeks=weeks)) if weeks is not None else None

    def _populate_arch_combo(self, fmt):
        current  = self._my_arch.currentText()
        since    = self._since_dt()

        def _do():
            from analysis.win_rates import get_meta_standings
            rows = get_meta_standings(fmt, top=30, since=since)
            return [r["archetype"] for r in rows]

        @_skip_if_widgets_deleted
        def _done(archs):
            self._my_arch.blockSignals(True)
            now = self._my_arch.currentText()      # may have been set while this loaded
            self._my_arch.clear()
            self._my_arch.addItems(archs or [])
            self._my_arch.setCurrentText(now or current)
            self._my_arch.blockSignals(False)

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda _: None)
        w.start()
        self._workers.append(w)

    def _parse_field(self) -> dict | None:
        field = {}
        for line in self._field_input.toPlainText().splitlines():
            line = line.strip()
            if not line:
                continue
            m = re.match(r'^(.+?)\s+x\s*(\d+)$', line, re.IGNORECASE)
            if m:
                field[m.group(1).strip()] = int(m.group(2))
                continue
            m = re.match(r'^(.+?)\s+(\d+)$', line)
            if m:
                field[m.group(1).strip()] = int(m.group(2))
                continue
            field[line] = 1
        return field if field else None

    def _populate_large_field(self):
        self._large_once = True
        self._auto_populate_field()

    def _auto_populate_field(self):
        """Fill the field textarea from current meta standings."""
        large, self._large_once = getattr(self, "_large_once", False), False
        fmt   = self._fmt.currentText()
        since = self._since_dt()
        player_ct = self._players.value()
        self._analyze_btn.setEnabled(False)
        self._status.setText("Loading meta distribution\u2026")
        self._progress.setVisible(True)

        def _auto():
            from analysis.win_rates import get_meta_standings, get_event_scope
            # An RC or RCQ is a paper event: with the app on "All events" and enough
            # paper lists since the ban, the expected field is the paper field.
            paper, venue = False, {}
            try:
                from analysis.tournament import ban_venue_shares, lead_with_paper, venue_window
                venue = ban_venue_shares(fmt)
                paper = lead_with_paper(get_event_scope(), venue)
            except Exception:
                pass
            if paper:
                # every paper list since the ban, not the chosen timeframe: two weeks of
                # paper is about 60 lists and gave a field of "Dimir x5, Izzet x3, ..."
                from analysis.win_rates import recent_meta_standings
                standings = recent_meta_standings(fmt, top=12, event_type="paper")
            else:
                standings = get_meta_standings(fmt, top=12, since=since)
            self._cover_pending = min(1.0, sum(x.get("meta_share") or 0 for x in standings)) or 1.0
            self._field_note = (
                f"Field loaded: PAPER events {venue_window(venue)}, {venue['paper_lists']:,} lists "
                "(an RC is paper; the timeframe is not used for it: a few weeks of paper lists are too "
                "few). Shares are of decks that placed: posted lists are top finishers. "
                "The Dashboard switch changes the field." if paper else "")
            scope = get_event_scope()
            if scope and not paper and standings:
                # the Dashboard switch chose the venue: say so, and how many lists that is
                n = standings[0].get("total_field")
                self._field_note = (
                    f"Field loaded from {scope.upper()} events only (the Dashboard switch), {tf_label}"
                    + (f": {n:,} decklists" if n else "")
                    + (". A small sample: treat the counts as rough." if n and n < 200 else "."))
            if not paper and venue and not get_event_scope():
                # all events pooled, because there are too few paper lists to lead with:
                # say how paper differs, so an online-heavy deck is not prepared for blindly
                note = pooled_vs_paper_note(standings, venue)
                if note:
                    self._field_note = note
            if large:       # the player's explicit choice, never the default
                from analysis.tournament import larger_event_standings
                big = larger_event_standings(fmt)
                if big:
                    standings = big["rows"][:12]
                    self._cover_pending = min(1.0, sum(x["meta_share"] for x in standings)) or 1.0
                    self._field_note = (
                        f"Field loaded: the {big['events']} paper events {big.get('window') or 'since the ban'} with "
                        f"{big['cut']}+ posted lists, {big['lists']} lists -- your choice, not the default."
                        + (" A small sample: treat the counts as rough." if big["lists"] < 400 else ""))
                    return field_lines(standings, player_ct)
                self._field_note = ("Events with 8+ posted lists: under 100 such lists since "
                                    "the ban, so the usual field was loaded instead. " + self._field_note)
            if paper:       # the counts are the pooled paper share; an RC is a large event
                try:
                    from analysis.tournament import event_size_text
                    size = event_size_text(fmt)
                    self._field_note += ("\n" + size) if size else ""
                except Exception:
                    pass
            if any(x.get("_source") == "matches" for x in standings):
                from analysis.tournament import SEATS_NOTE   # matches-table fallback
                self._field_note = SEATS_NOTE.replace("Field:", "Field loaded:", 1)
            return field_lines(standings, player_ct)

        tf_label = theme.TIMEFRAME_OPTIONS[self._tf.currentIndex()][0]

        @_skip_if_widgets_deleted
        def _done(text):
            self._field_input.setPlainText(text)
            # valid only while the box still holds this auto-filled list
            self._cover = (text, getattr(self, "_cover_pending", 1.0))
            self._status.setText(getattr(self, "_field_note", "")
                                 or f"Field loaded from {tf_label} meta standings.")
            self._meta_btn.setToolTip(f"Data from {tf_label} meta share for {fmt.capitalize()}")
            self._analyze_btn.setEnabled(True)
            self._progress.setVisible(False)
            if getattr(self, "_autorun", False):
                self._autorun = False
                if text.strip():
                    self._run()

        w = DataLoadWorker(_auto)
        w.result.connect(_done)
        w.error.connect(lambda e: (
            self._status.setText(f"Could not load meta: {theme.friendly_error(e)}"),
            self._analyze_btn.setEnabled(True),
            self._progress.setVisible(False),
        ))
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _export_gauntlet(self):
        """Export top N meta decks as CSV for Team Resolve gauntlet pipeline."""
        fmt = self._fmt.currentText()
        since = self._since_dt()
        tf_label = theme.TIMEFRAME_OPTIONS[self._tf.currentIndex()][0]
        self._gauntlet_btn.setEnabled(False)
        self._status.setText("Building gauntlet CSV\u2026")

        def _do():
            from analysis.win_rates import get_meta_standings
            from analysis.deck_analysis import get_average_deck
            standings = get_meta_standings(fmt, top=12, since=since)

            rows = []
            letters = "ABCDEFGHIJKL"
            for i, s in enumerate(standings[:12]):
                arch = s["archetype"]
                deck_id = letters[i] if i < 12 else str(i + 1)

                # Get average decklist
                try:
                    avg = get_average_deck(arch, format_name=fmt, min_inclusion=0.25)
                except Exception:
                    avg = None

                main_parts = []
                side_parts = []
                if avg:
                    for c in avg.get("mainboard", []):
                        qty = max(1, round(c["avg_qty"] * c.get("inclusion_rate", 1.0)))
                        if qty > 0:
                            main_parts.append(f"{qty} {c['name']}")
                    for c in avg.get("sideboard", []):
                        qty = max(1, round(c["avg_qty"] * c.get("inclusion_rate", 1.0)))
                        if qty > 0:
                            side_parts.append(f"{qty} {c['name']}")

                rows.append({
                    "Deck_ID (A-L)": deck_id,
                    "Deck_Name": arch,
                    "Archetype (optional)": "",
                    "Source_Link (Moxfield/Goldfish/URL)": "",
                    "Mainboard (format: '4 Card Name; 3 Card Name; ...')": "; ".join(main_parts),
                    "Sideboard (format: '2 Card Name; 1 Card Name; ...')": "; ".join(side_parts),
                    "Notes (optional)": f"apps={s['appearances']} wr={s.get('est_match_winpct',0)*100:.0f}%",
                })
            return rows

        @_skip_if_widgets_deleted
        def _done(rows):
            import csv, os
            from datetime import datetime
            from PyQt6.QtGui import QDesktopServices
            from PyQt6.QtCore import QUrl

            root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            exports = os.path.join(root, "exports")
            os.makedirs(exports, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(exports, f"gauntlet_{fmt}_{ts}.csv")

            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                writer.writeheader()
                writer.writerows(rows)

            self._gauntlet_btn.setEnabled(True)
            self._status.setText(f"Gauntlet CSV saved: {os.path.basename(path)} ({len(rows)} decks)")
            QDesktopServices.openUrl(QUrl.fromLocalFile(exports))

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda e: (
            self._status.setText(theme.friendly_error(e)),
            self._gauntlet_btn.setEnabled(True),
        ))
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _emit_open_checklist(self):
        archetype = self._my_arch.currentText().strip()
        if not archetype:
            self._status.setText("Enter your archetype first.")
            return
        self.open_checklist.emit(archetype, self._fmt.currentText())

    def _generate_prep_package(self):
        """Generate a full printable prep package HTML."""
        archetype = self._my_arch.currentText().strip()
        field = self._parse_field()
        if not archetype:
            self._status.setText("Enter your archetype first.")
            return
        if not field:
            self._status.setText("Populate the field first (Use Meta Distribution or enter manually).")
            return

        fmt = self._fmt.currentText()
        since = self._since_dt()
        if since is not None:       # as _run: the field is the timeframe, win rates need 8 weeks
            from datetime import datetime, timedelta
            since = min(since, datetime.now() - timedelta(weeks=8))
        tf_label = theme.TIMEFRAME_OPTIONS[self._tf.currentIndex()][0]
        other = self._loaded_deck if self._loaded_deck and not deck_matches(self._loaded_deck, archetype, fmt) else None
        loaded_deck = None if other else self._loaded_deck
        self._prep_btn.setEnabled(False)
        self._status.setText("Generating prep package\u2026")

        def _do():
            from analysis.tournament import rcq_equity
            result = rcq_equity(archetype, field, fmt, since=since)

            # Get saved SB plans if a deck is loaded
            sb_plans = []
            if loaded_deck and loaded_deck.get("id"):
                from db.saved_decks import get_sb_plans
                sb_plans = get_sb_plans(loaded_deck["id"])

            # Get personal match stats
            from db.match_log import get_matchup_stats
            personal = get_matchup_stats(archetype, format_name=fmt)

            return {
                "result": result, "sb_plans": sb_plans, "personal": personal,
                "deck": loaded_deck, "fmt": fmt, "tf_label": tf_label,
                "other_deck": other,
                "current_list_html": _current_list_html(fmt, archetype) if not loaded_deck else "",
            }

        @_skip_if_widgets_deleted
        def _done(pkg):
            self._prep_btn.setEnabled(True)
            if "error" in pkg["result"]:
                self._status.setText(f"Error: {pkg['result']['error']}")
                return
            html = _build_prep_html(pkg)
            # Save and open
            import os
            from datetime import datetime
            from PyQt6.QtGui import QDesktopServices
            from PyQt6.QtCore import QUrl
            root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            exports = os.path.join(root, "exports")
            os.makedirs(exports, exist_ok=True)
            safe = archetype.replace("/", "_").replace(":", "_")
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = os.path.join(exports, f"prep_{safe}_{ts}.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write(html)
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            self._status.setText(f"Prep package saved to exports/")

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda e: (
            self._status.setText(theme.friendly_error(e)),
            self._prep_btn.setEnabled(True),
        ))
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _run(self):
        archetype = self._my_arch.currentText().strip()
        field = self._parse_field()
        if not archetype:
            self._status.setText("Enter your archetype.")
            return
        if not field:
            self._auto_populate_field()
            return

        fmt   = self._fmt.currentText()
        since = self._since_dt()
        # The field is the chosen timeframe (the text box); win rates need depth:
        # two weeks of head-to-head results is almost nothing, so look back 8 weeks.
        if since is not None:
            from datetime import datetime, timedelta
            since = min(since, datetime.now() - timedelta(weeks=8))
        self._analyze_btn.setEnabled(False)
        self._status.setText("Analyzing…")

        ctext, cval = getattr(self, "_cover", ("", 1.0))
        cover = cval if self._field_input.toPlainText() == ctext else 1.0

        loaded = self._loaded_deck

        def _do():
            from analysis.tournament import rcq_equity
            out = rcq_equity(archetype, field, fmt, since=since, field_cover=cover)
            try:
                out["plans"] = plans_by_key(loaded, archetype, fmt)
                out["plan_labels"] = plan_labels(loaded, archetype, fmt)
            except Exception:
                out["plans"] = None
            return out

        @_skip_if_widgets_deleted
        def _done(result):
            self._analyze_btn.setEnabled(True)
            if "error" in result:
                self._status.setText(f"Error: {result['error']}")
                return
            self._status.setText("")
            self._show_results(result)

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda e: (
            self._status.setText(theme.friendly_error(e)),
            self._analyze_btn.setEnabled(True),
        ))
        w.start()
        self._workers.append(w)

    def _show_results(self, r):
        grade  = r["grade"]
        wwr    = r["weighted_wr"]
        top    = r["top_prob"]
        struct = r["struct"]

        grade_colors = {
            "A+": theme.WIN, "A": theme.WIN, "B": theme.ACCENT,
            "C": theme.HILITE, "D": theme.WARN, "F": theme.LOSS,
        }
        gc = grade_colors.get(grade, theme.TEXT)

        # no letter when the range includes 50%: a "B" beside "No clear edge"
        # claims a confidence the numbers do not have
        self._grade_lbl.setText(grade if r.get("edge_clear", True) else "\u2013")
        self._grade_lbl.setStyleSheet(
            f"color: {gc}; font-size: 36px; font-weight: bold;"
        )
        half = r.get("wwr_half", 0.0)
        clear = r.get("edge_clear", True)
        label = r["grade_label"] if clear else "No clear edge (the range includes 50%)"
        if not clear:
            # the letter is a cut-off on the middle number; dim it when the range
            # straddles 50% so an F by a hair does not read as a verdict
            self._grade_lbl.setStyleSheet(
                f"color: {theme.TEXT_DIM}; font-size: 36px; font-weight: bold;")
        self._equity_lbl.setText(f"{label}  -  {r['my_archetype']}")
        self._wwr_lbl.setText(
            f"Weighted win rate vs field: {wwr*100:.1f}% +/-{half*100:.0f}   "
            f"(deck strength: {r['my_wr']*100:.1f}% est. MWP)"
        )
        n_all = sum(1 for m in r["matchups"] if m.get("wr_source") == "real_all")
        note = []
        if n_all:
            note.append(
                f"{n_all} of {len(r['matchups'])} matchup numbers use results from all dates on file: "
                "too few matches in the chosen window. (n) = matches; ~ = estimate, no matches.")
        ban = r.get("ban")
        tot = new = 0
        if ban:
            tot = sum(m.get("wr_n") or 0 for m in r["matchups"])
            new = sum(m.get("n_since_ban") or 0 for m in r["matchups"])
            note.append(
                f"Newest ban for this format: {ban['date']} ({ban['name']}). "
                f"{new:,} of the {tot:,} matches behind these numbers were played since then"
                + (": this is mostly the format as it was before the ban." if tot and new < tot / 2 else "."))
        try:
            since = self._since_dt()
            if ban and since is not None and since.strftime("%Y-%m-%d") < ban["date"]:
                note.append("The field window starts before that ban: decks it removed may still be listed.")
        except Exception:
            pass
        # amber, not dim, when the evidence is mostly pre-ban: it changes how
        # far every number above can be trusted
        _pre = pre_ban_headline(ban, new, tot)
        _stale = bool(_pre)
        if _stale:      # no letter, no label: the estimate is not made
            self._grade_lbl.setText("\u2013")
            self._grade_lbl.setStyleSheet(
                f"color: {theme.TEXT_DIM}; font-size: 36px; font-weight: bold;")
            self._equity_lbl.setText(f"Not graded: {_pre}  -  {r['my_archetype']}")
            # "Weighted win rate vs field: 52.7%" under "Not graded" read as a forecast
            self._wwr_lbl.setText(
                f"Historical matchup benchmark: {wwr*100:.0f}% +/-{half*100:.0f} points - "
                f"not a current forecast   (deck strength: {r['my_wr']*100:.1f}% est. MWP)")
        self._grade_lbl.setVisible(self._grade_lbl.text() not in ("\u2013", "\u2014", ""))
        # a post-board estimate on top of pre-ban numbers is two guesses deep
        self._table.setColumnHidden(4, _stale)
        self._dates_note.setStyleSheet(
            f"color: {theme.WARN if _stale else theme.TEXT_DIM}; font-size: 11px;")
        self._top8_lbl.setStyleSheet(f"color: {theme.TEXT_DIM if _stale else theme.ACCENT};")
        if _stale:
            note.append("The win rate above is built on those results: history, not a forecast "
                        "for this event. No grade or top-cut chance is given until the "
                        "post-ban results outnumber the old ones.")
        nd = no_deck_note(r.get("plans"), r["my_archetype"], self._fmt.currentText())
        if nd:
            note.append(nd)
        self._dates_note.setText("\n".join(note))
        self._dates_note.setWordWrap(True)
        self._dates_note.setVisible(bool(note))
        self._wwr_lbl.setToolTip(
            "Deck strength (est. MWP) is the deck's overall tournament win rate against\n"
            "everyone, estimated from its placings: not against this field.\n\n"
            "Each pairing's win rate weighted by how much of the field it is.\n"
            "+/- is a rough 95% range from the match counts behind each pairing;\n"
            "pairings with no matches (shown with ~) count as +/-20, and so does\n"
            f"the part of the real field this list leaves out ({(1 - r.get('field_cover', 1.0)) * 100:.0f}% here).")
        from analysis.tournament import x_loss_cutoff, day2_conversion_probability
        rounds = struct["rounds"]
        top8_text = (
            f"Estimated top-{struct['top_cut']} probability: {top*100:.0f}% "
            f"(range {r.get('top_prob_lo', top)*100:.0f}-{r.get('top_prob_hi', top)*100:.0f}%)   "
            f"({rounds}-round Swiss, {r['players']} players)"
        )
        if _stale:
            top8_text = (f"Top-{struct['top_cut']} chance not estimated: {_pre}.   "
                         f"({rounds}-round Swiss, {r['players']} players)")
        max_losses = x_loss_cutoff(r["players"], rounds, struct["top_cut"])
        min_wins   = rounds - max_losses
        top8_text += (f"\nRecord that usually makes the cut: {min_wins}-{max_losses} "
                      "(standings and tiebreakers decide at the edge)")
        # For large events (likely 2-day), show day-2 conversion info
        if rounds >= 9 and r["players"] >= 200 and not _stale:
            day1_rds   = min(8, rounds)
            day2_cut   = day1_rds - 2  # typically 6-2 or better for day 2
            d2_prob    = day2_conversion_probability(wwr, day1_rds, day2_cut)
            top8_text += (
                f"  |  Day-2 conversion ({day2_cut}-{day1_rds - day2_cut} or better "
                f"after {day1_rds} rounds): {d2_prob*100:.1f}%"
            )
        self._top8_lbl.setText(top8_text)
        self._top8_lbl.setToolTip(
            "Chance of reaching the needed record if every round were an independent\n"
            "match at the weighted win rate. No intentional draws, no tiebreakers, no\n"
            "pairing by record (later rounds are against stronger records).\n"
            "The range is the same sum at the low and high end of the win rate.")

        def _item(txt, color=None, align=Qt.AlignmentFlag.AlignCenter):
            it = QTableWidgetItem(str(txt))
            it.setTextAlignment(align)
            if color:
                it.setForeground(QColor(color))
            return it

        # Matchup table — 7 columns: Archetype|Count|Exp.Rds|G1 WR%|G2/G3 WR%|Guides|Verdict
        self._table.setRowCount(0)
        self._table.setRowCount(len(r["matchups"]))
        for row, m in enumerate(r["matchups"]):

            flip      = m.get("flip", {})
            has_data  = flip.get("has_data", False)
            g1_wr     = m.get("g1_wr", m["matchup_wr"])
            g23_wr    = m.get("g23_wr", g1_wr)
            delta     = flip.get("delta", 0.0)
            flipped   = flip.get("flipped", False)

            # colour and verdict follow the range, not the middle number:
            # 52% from 1,157 matches still reaches 50%
            edge      = m.get("edge", "")
            g1_color  = theme.WIN if edge == "ahead" else (theme.LOSS if edge == "behind" else None)

            if not has_data:
                g23_txt   = "—"
                g23_color = theme.TEXT_DIM
            else:
                g23_txt   = f"{g23_wr*100:.0f}%"
                if round(g23_wr * 100) == round(g1_wr * 100):
                    g23_txt = "no change"       # a second copy of the Match WR number says nothing
                if flipped and delta < 0:
                    g23_color = theme.LOSS
                elif flipped and delta > 0:
                    g23_color = theme.WIN
                elif delta <= -0.05:
                    g23_color = theme.WARN
                elif delta >= 0.05:
                    g23_color = theme.WIN
                else:
                    g23_color = g1_color

            gd = m.get("guide_data", {})
            my_cnt  = gd.get("my_count",  0)
            opp_cnt = gd.get("opp_count", 0)
            if my_cnt + opp_cnt == 0:
                guide_txt   = "none"
                guide_color = theme.TEXT_DIM
            else:
                guide_txt   = f"↑{my_cnt} ↓{opp_cnt}"
                guide_color = theme.ACCENT

            if flipped and delta < 0:
                verdict, vc = "⚠ FLIP", theme.LOSS
            elif flipped and delta > 0:
                verdict, vc = "↑ Flip+", theme.WIN
            elif edge == "ahead":
                verdict, vc = "Favored", theme.WIN
            elif edge == "behind":
                verdict, vc = "Unfavored", theme.LOSS
            elif str(m["archetype"]).strip().lower() == str(r["my_archetype"]).strip().lower():
                verdict, vc = "Mirror", theme.TEXT_DIM
            else:
                from analysis.tournament import matchup_verdict
                verdict = matchup_verdict(m["matchup_wr"], m.get("wr_n") or 0)
                vc = None if verdict == "Close" else theme.TEXT_DIM

            # Encounter probability
            enc = m.get("encounter", {})
            p1_plus = enc.get("p_at_least_1", 0)
            enc_text = f"{p1_plus*100:.0f}%"
            # Build tooltip with full distribution
            enc_probs = enc.get("probs", [])
            tip_lines = [f"P(face {m['archetype']} exactly k times):"]
            for k, p in enumerate(enc_probs):
                if p >= 0.005:
                    bar = "\u2588" * int(p * 20)
                    tip_lines.append(f"  {k}x: {p*100:5.1f}%  {bar}")
            tip_lines.append(f"\nExpected: {enc.get('expected', 0):.1f} rounds")
            tip_lines.append(f"P(never face): {enc.get('p_zero', 0)*100:.0f}%")
            tip_lines.append(f"P(face 2+): {enc.get('p_at_least_2', 0)*100:.0f}%")
            enc_tooltip = "\n".join(tip_lines)

            # Color: red if high encounter + unfavored, green if high + favored
            enc_color = None
            if p1_plus >= 0.6 and m["unfavored"]:
                enc_color = theme.LOSS
            elif p1_plus >= 0.6 and m["favored"]:
                enc_color = theme.WIN

            if _stale:      # pre-ban history: no green / red, it is not a forecast
                enc_color = g1_color = g23_color = None
            self._table.setItem(row, 0, _item(m["archetype"], align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter))
            self._table.setItem(row, 1, _item(m["count"]))

            enc_item = _item(enc_text, enc_color)
            enc_item.setToolTip(enc_tooltip)
            self._table.setItem(row, 2, enc_item)

            # Say where the number comes from (#74): real head-to-head
            # matches, or the strength-ratio estimate (marked with ~).
            src = m.get("wr_source")
            real = src in ("real", "real_all")
            from gui.tabs.prep_checklist import SMALL_SAMPLE
            n_wr = m.get("wr_n") or 0
            mirror = arch_key(m["archetype"]) == arch_key(r["my_archetype"])
            g1_item = _item(f"{g1_wr*100:.0f}% ({n_wr}" + (": too few" if n_wr < SMALL_SAMPLE else "") + ")"
                            if real else "50% mirror" if mirror else f"~{g1_wr*100:.0f}%", g1_color)
            if real and n_wr < SMALL_SAMPLE:
                g1_item.setForeground(QColor(theme.TEXT_DIM))
            g1_item.setToolTip(
                "Mirror match: 50% by definition." if mirror and not real else
                (f"From {m.get('wr_n', 0)} real matches between these decks, shrunk toward 50%."
                 + (f" {m.get('n_since_ban') or 0} of them were played since the newest ban."
                    if r.get("ban") else "")
                 + (" None fall inside the chosen window, so this uses all dates on file."
                    if src == "real_all" else ""))
                if real else
                "Estimate: no real matches between these decks in this window, "
                "so this is the ratio of each deck's overall strength.")
            self._table.setItem(row, 3, g1_item)
            g23_item = _item(g23_txt, g23_color)
            label = (r.get("plan_labels") or {}).get(arch_key(m["archetype"]))
            if label is not None:           # his own complete plan beats a guide's card count
                from analysis.match_math import plan_games_23, required_q
                est = plan_games_23(m["matchup_wr"], label)
                need = required_q(est - PLAN_SHIFT.get(label, 0.0), 0.5)
                g23_item = _item(f"{est*100:.0f}%")
                g23_item.setToolTip(
                    f"Estimate from your saved plan (marked {label or 'without a difficulty'}).\n"
                    f"{'Recorded' if real else 'Estimated'} match win rate {m['matchup_wr']*100:.0f}% is about "
                    f"{(est - PLAN_SHIFT.get(label, 0.0))*100:.0f}% per game"
                    + (f", {PLAN_SHIFT[label]*100:+.0f} for the label." if PLAN_SHIFT.get(label) else ".")
                    + (f"\nTo make this an even match you need {need*100:.0f}% of games 2-3." if need else ""))
            self._table.setItem(row, 4, g23_item)
            self._table.setItem(row, 5, _item(f"{m['exp_rounds']:.1f}"))
            self._table.setItem(row, 6, _item(guide_txt, guide_color))
            from analysis.tournament import HISTORY_VERDICTS
            if _stale and verdict in HISTORY_VERDICTS:
                verdict = "Historically " + verdict.lower()
                vc = theme.TEXT_DIM
            self._table.setItem(row, 7, _item(verdict, vc))
            p_txt, p_tip = plan_cell(r.get("plans"), m["archetype"], r["my_archetype"])
            p_item = _item(p_txt, {"yes": theme.OK, "draft": theme.WARN, "no": theme.TEXT_OFF}.get(p_txt))
            p_item.setToolTip(p_tip)
            self._table.setItem(row, 8, p_item)

        # "Games 2-3 (est.)" with nothing to say in any row is dead width
        self._table.setColumnHidden(4, self._table.rowCount() > 0 and all(
            (self._table.item(i, 4).text() if self._table.item(i, 4) else "") in ("no change", "\u2014")
            for i in range(self._table.rowCount())))

        # Store result and render the full recommendations panel
        self._last_result = r
        self._guide_arch_lbl.setText("(click a matchup row for its guides)")
        self._render_recs_html(r, selected_matchup=None)

    def _on_matchup_selected(self):
        if not self._last_result:
            return
        rows = self._table.selectedItems()
        if not rows:
            self._render_recs_html(self._last_result, selected_matchup=None)
            return
        row_idx = self._table.currentRow()
        matchups = self._last_result.get("matchups", [])
        if 0 <= row_idx < len(matchups):
            m = matchups[row_idx]
            self._guide_arch_lbl.setText(
                f"— {m['archetype']} detail"
            )
            self._render_recs_html(self._last_result, selected_matchup=m)
        else:
            self._render_recs_html(self._last_result, selected_matchup=None)

    def _render_recs_html(self, r, selected_matchup):
        from analysis.sideboard_guides import render_guide_html

        my_arch = r["my_archetype"]
        parts   = []

        BASE = f"font-family: Consolas, monospace; font-size: 11px; color: {theme.TEXT}; line-height: 1.45;"

        if selected_matchup:
            # ── Per-matchup detail view ─────────────────────────────────
            m    = selected_matchup
            flip = m.get("flip", {})
            gd   = m.get("guide_data", {})
            g1   = m.get("g1_wr", m["matchup_wr"])
            g23  = m.get("g23_wr", g1)
            has_data = flip.get("has_data", False)

            # Flip verdict block
            fc = flip.get("color", theme.TEXT_DIM)
            verdict_txt = flip.get("verdict", "")
            parts.append(
                f'<div style="background:{theme.INFO_BG}; border-left:4px solid {fc}; '
                f'padding:8px 12px; border-radius:3px; margin-bottom:8px;">'
                f'<b style="color:{fc};">{verdict_txt}</b>'
                f'</div>'
            )

            # G1 vs G2/G3 breakdown
            parts.append(
                f'<table style="border-collapse:collapse; margin-bottom:8px;">'
                f'<tr style="color:{theme.TEXT_DIM};">'
                f'<th style="text-align:left; padding-right:20px;">Game</th>'
                f'<th style="padding-right:20px;">Win Rate</th>'
                f'<th>Assessment</th></tr>'
            )
            _edge  = m.get("edge", "")
            from analysis.tournament import matchup_verdict
            g1_ass = matchup_verdict(g1, m.get("wr_n") or 0)
            g1_c   = theme.WIN if _edge == "ahead" else (theme.LOSS if _edge == "behind" else theme.HILITE)
            parts.append(
                f'<tr>'
                f'<td style="padding-right:20px; color:{theme.TEXT};">Recorded matches</td>'
                f'<td style="color:{g1_c}; padding-right:20px; font-weight:bold;">{g1*100:.0f}%</td>'
                f'<td style="color:{g1_c};">{g1_ass}</td>'
                f'</tr>'
            )
            if has_data:
                g23_ass = ("Favored" if g23 >= 0.52 else ("Unfavored" if g23 <= 0.48 else "Even"))
                g23_c   = theme.WIN if g23 >= 0.52 else (theme.LOSS if g23 <= 0.48 else theme.HILITE)
                delta_s = f"({flip['delta']*100:+.0f}%)"
                opp_in  = gd.get("opp_sb_plan", {}).get("total_in", 0)
                my_in   = gd.get("my_sb_plan",  {}).get("total_in", 0)
                parts.append(
                    f'<tr>'
                    f'<td style="padding-right:20px; color:{theme.TEXT};">Games 2–3</td>'
                    f'<td style="color:{g23_c}; padding-right:20px; font-weight:bold;">'
                    f'{g23*100:.0f}% <span style="color:{theme.TEXT_DIM}; font-size:10px;">{delta_s}</span>'
                    f'</td>'
                    f'<td style="color:{g23_c};">{g23_ass}</td>'
                    f'</tr>'
                )
                parts.append(
                    f'<tr style="color:{theme.TEXT_DIM}; font-size:10px;">'
                    f'<td colspan="3" style="padding-top:4px;">'
                    f'Based on: your guides bring in {my_in} cards / '
                    f'opponent brings in {opp_in} cards vs you'
                    f'</td></tr>'
                )
            else:
                parts.append(
                    f'<tr><td colspan="3" style="color:{theme.TEXT_DIM}; font-style:italic; padding-top:4px;">'
                    f'Games 2–3: no guide data — add sideboard guides to the Knowledge Base '
                    f'to unlock post-board win rate estimates.'
                    f'</td></tr>'
                )
            parts.append('</table>')

            # Guide detail
            parts.append(
                f'<div style="border-top:1px solid {theme.BORDER}; margin:8px 0; padding-top:8px;">'
            )
            parts.append(render_guide_html(gd, my_arch, m["archetype"]))
            parts.append('</div>')

            # Source links if any guides have URLs
            all_guides = gd.get("my_guides", []) + gd.get("opp_guides", [])
            urls = [(g.get("source") or g.get("url", ""), g.get("archetype", ""))
                    for g in all_guides if g.get("url")]
            if urls:
                parts.append('<p style="color:{theme.TEXT_DIM}; margin-top:6px;"><b>Sources:</b></p>')
                for url, arch in urls[:4]:
                    parts.append(
                        f'<p style="margin:1px 0; font-size:10px; color:{theme.ACCENT_DK};">'
                        f'{arch} — {url}</p>'
                    )

        else:
            # ── Overview / summary view ─────────────────────────────────
            # Flip warnings first
            flipped_matchups = [
                m for m in r.get("matchups", [])
                if m.get("flip", {}).get("flipped") and m.get("flip", {}).get("delta", 0) < 0
            ]
            if flipped_matchups:
                parts.append(
                    f'<div style="background:{theme.ERR_BG}; border-left:4px solid {theme.LOSS}; '
                    f'padding:8px 12px; border-radius:3px; margin-bottom:10px;">'
                    f'<b style="color:{theme.LOSS};">⚠ MATCHUP FLIP WARNINGS</b><br>'
                )
                for m in flipped_matchups:
                    flip = m["flip"]
                    gd   = m.get("guide_data", {})
                    opp_in = gd.get("opp_sb_plan", {}).get("total_in", 0)
                    parts.append(
                        f'<span style="color:{theme.HILITE};"><b>{m["archetype"]}</b></span>: '
                        f'Favored G1 ({m["g1_wr"]*100:.0f}%) but this matchup flips '
                        f'games 2 and 3 ({m["g23_wr"]*100:.0f}%) — opponent has '
                        f'<b>{opp_in}</b> dedicated sideboard cards against you.<br>'
                    )
                parts.append('</div>')

            # Significantly worse post-board (not full flip)
            sig_worse = [
                m for m in r.get("matchups", [])
                if m.get("flip", {}).get("significantly_worse")
                and not m.get("flip", {}).get("flipped")
                and m.get("guide_data", {}).get("opp_count", 0) > 0
            ]
            if sig_worse:
                parts.append(
                    f'<div style="background:{theme.WARN_BG}; border-left:4px solid {theme.WARN}; '
                    f'padding:8px 12px; border-radius:3px; margin-bottom:10px;">'
                    f'<b style="color:{theme.WARN};">Post-Board Danger Matchups</b><br>'
                )
                for m in sig_worse:
                    gd     = m.get("guide_data", {})
                    opp_in = gd.get("opp_sb_plan", {}).get("total_in", 0)
                    parts.append(
                        f'<span style="color:{theme.HILITE};"><b>{m["archetype"]}</b></span>: '
                        f'{m["g1_wr"]*100:.0f}% G1 → {m["g23_wr"]*100:.0f}% G2/G3 '
                        f'({m["flip"]["delta"]*100:+.0f}%). Opponent brings {opp_in} cards vs you.<br>'
                    )
                parts.append('</div>')

            # Standard rec bullets
            _stale = bool(pre_ban_headline(
                r.get("ban"), sum(m.get("n_since_ban") or 0 for m in r.get("matchups", [])),
                sum(m.get("wr_n") or 0 for m in r.get("matchups", []))))
            recs_html = "".join(
                f'<p style="margin: 3px 0;">{rec_}</p>' for rec_ in history_recs(r.get("recs", []), _stale)
            )
            parts.append(recs_html)

            # Guide coverage summary
            guide_matchups = [
                m for m in r.get("matchups", [])
                if m.get("guide_data", {}).get("my_count", 0) > 0
                or m.get("guide_data", {}).get("opp_count", 0) > 0
            ]
            if guide_matchups:
                parts.append(
                    f'<p style="margin-top:10px; color:{theme.TEXT_DIM}; font-size:10px;">'
                    f'Guides to read are on file for {len(guide_matchups)} of '
                    f'{len(r["matchups"])} matchups. '
                    f'Click a matchup row to see them.</p>'
                )
            else:
                parts.append(
                    f'<p style="margin-top:10px; color:{theme.TEXT_DIM}; font-size:10px; font-style:italic;">'
                    f'No sideboard guides found for these archetypes. Add guides via the '
                    f'Knowledge Base tab to enable G2/G3 win rate analysis.</p>'
                )

        self._recs.setHtml(
            f'<div style="{BASE}">' + "".join(parts) + '</div>'
        )


# ---------------------------------------------------------------------------
# Prep package HTML generator
# ---------------------------------------------------------------------------

def pooled_vs_paper_note(standings, venue: dict, min_diff: float = 3.0, top: int = 3) -> str:
    """For a field filled from ALL events: the decks whose paper share differs from
    the share used by `min_diff`+ points ("Azorius Momo 3.6% paper vs 11.3% here").
    "" when nothing differs that much. `venue` = ban_venue_shares()."""
    paper = (venue or {}).get("paper") or {}
    diffs = []
    for s in standings or []:
        here = (s.get("meta_share") or 0) * 100
        p = paper.get((s.get("archetype") or "").strip().lower(), 0.0) * 100
        if abs(here - p) >= min_diff:
            diffs.append((abs(here - p), f"{s['archetype']} {p:.1f}% paper vs {here:.1f}% here"))
    if not diffs:
        return ""
    diffs.sort(key=lambda d: -d[0])
    return ("Field loaded from all events (paper + online): too few paper lists to lead with "
            f"({venue.get('paper_lists', 0):,}). Paper differs: " + ", ".join(t for _d, t in diffs[:top])
            + ". An RC or RCQ is paper; the Dashboard switch (Paper) uses paper lists only.")


def arch_key(name) -> str:
    """The key a field archetype, a saved plan's opponent and a match-log label are
    joined on: normalised name, lower case ("Affinity" and "Izzet Affinity" are one)."""
    from analysis.archetypes import normalize
    return (normalize(name or "") or "").strip().lower()


def plans_by_key(deck, archetype: str, fmt: str, plans=None):
    """{arch_key(opponent): plan is complete} for the saved deck loaded in the optimizer,
    or None when no deck of this archetype and format is loaded (see deck_matches).
    `plans` = its saved sideboard plans; read from the database when not given."""
    if not deck_matches(deck, archetype, fmt):
        return None
    from gui.tabs.prep_checklist import _plan_complete
    if plans is None:
        from db.saved_decks import get_sb_plans
        plans = get_sb_plans(deck["id"]) if deck.get("id") else []
    return {arch_key(p.get("opponent_archetype")): _plan_complete(p) for p in plans}


def plan_labels(deck, archetype: str, fmt: str, plans=None) -> dict:
    """{arch_key(opponent): difficulty} of the loaded deck's COMPLETE sideboard plans."""
    if not deck_matches(deck, archetype, fmt):
        return {}
    from gui.tabs.prep_checklist import _plan_complete
    if plans is None:
        from db.saved_decks import get_sb_plans
        plans = get_sb_plans(deck["id"]) if deck.get("id") else []
    return {arch_key(p.get("opponent_archetype")): (p.get("difficulty") or "") for p in plans if _plan_complete(p)}


def plan_cell(plans, opponent: str, mine: str = "") -> tuple:
    """(text, tooltip) of the Plan column for one opponent."""
    if plans is None:
        return "\u2014", ("No saved deck of this archetype and format is loaded: pick one under "
                          "'Load saved deck' to see which matchups have a sideboard plan.")
    k = arch_key(opponent)
    if k not in plans and k == arch_key(mine) and (k + " mirror") in plans:
        k += " mirror"                      # a plan saved as "<deck> Mirror"
    if k not in plans:
        return "no", "No sideboard plan saved for this matchup (My Decks > Sideboard Plans)."
    if not plans[k]:
        return "draft", "A plan is started but unfinished: cards in and cards out are not the same number."
    return "yes", "A complete sideboard plan is saved. The prep package prints it."


def _current_list_html(fmt: str, archetype: str) -> str:
    """The practice card's lists for an archetype (read-only); "" on any failure."""
    try:
        from gui.tabs.prep_checklist import _opp_list_html
        return _opp_list_html(fmt, archetype)
    except Exception:
        return ""


def current_list_section(archetype: str, fmt: str, html: str) -> str:
    """Prep-package section shown when no saved deck of this archetype is loaded: a
    current list of the archetype from published results, so the page is usable
    before the player has saved a 75. `html` = what the Prep Checklist's practice
    card shows for that archetype (builds since the ban, or one recent list)."""
    if not (html or "").strip():
        return ""
    return (f'<h2>A current {archetype} list (not yours)</h2>'
            f'<p class="notes">From published {fmt.capitalize()} results, so this page is usable before you have '
            'saved your own 75. To make it yours: My Decks &gt; Add Deck (or Import), then add sideboard plans '
            'and generate this page again.</p>' + html)


def no_deck_note(plans, archetype: str, fmt: str) -> str:
    """One line for under the table when the Plan column is all dashes; "" with a deck."""
    if plans is not None:
        return ""
    return (f"Plan column: no saved {fmt.capitalize()} {archetype} deck is loaded, so there are no sideboard "
            "plans to show. Save the 75 in My Decks and pick it under 'Load saved deck'; "
            "'Generate Prep Package' prints a current list of the archetype meanwhile.")


def deck_matches(deck, archetype: str, fmt: str) -> bool:
    """True when the saved deck loaded in the optimizer is the archetype and format
    the package is for. The combo keeps its last pick when the format or archetype
    box changes: a Modern Boros Energy 75 was printed under "Mono Green Landfall,
    Standard" with every matchup marked NO PLAN (2026-12-30)."""
    if not deck:
        return False
    try:
        from analysis.archetypes import normalize
    except Exception:
        normalize = lambda s: s
    low = lambda s: (normalize(s or "") or s or "").strip().lower()
    return ((deck.get("format") or "").strip().lower() == (fmt or "").strip().lower()
            and low(deck.get("archetype")) == low(archetype))


def _build_prep_html(pkg: dict) -> str:
    r = pkg["result"]
    sb_plans = pkg["sb_plans"]
    personal = pkg["personal"]
    deck = pkg["deck"]
    fmt = pkg["fmt"]
    tf = pkg["tf_label"]
    my_arch = r["my_archetype"]
    struct = r["struct"]

    # Build SB plan lookup
    from analysis.archetypes import normalize as _norm_arch
    from gui.tabs.prep_checklist import _parse_card, SMALL_SAMPLE

    _key = arch_key
    sb_lookup = {_key(p.get("opponent_archetype")): p for p in sb_plans}
    from analysis.tournament import stats_by_archetype
    personal_by = stats_by_archetype(personal)      # the match log holds labels as typed

    def _cards(entries, sign):      # plans are stored one entry per copy: print "+2 Wrath of the Skies"
        tot = {}
        for name, q in (_parse_card(e) for e in entries or []):
            tot[name] = tot.get(name, 0) + q
        return ", ".join(f"{sign}{q} {name}" for name, q in tot.items())

    parts = [f"""<!DOCTYPE html>
<html><head><meta charset="utf-8">
<title>{my_arch} — Event Prep</title>
<style>
  body {{ font-family: 'Segoe UI', Arial, sans-serif; max-width: 900px; margin: 16px auto; color: #222; font-size: 12px; }}
  h1 {{ font-size: 18px; border-bottom: 2px solid #333; padding-bottom: 4px; margin-bottom: 8px; }}
  h2 {{ font-size: 14px; margin: 14px 0 6px 0; color: #333; }}
  .meta {{ color: #666; font-size: 11px; margin-bottom: 12px; }}
  .grade {{ font-size: 28px; font-weight: bold; display: inline-block; margin-right: 12px; }}
  .summary {{ margin-bottom: 12px; }}
  table {{ border-collapse: collapse; width: 100%; margin-bottom: 12px; }}
  th {{ background: #eee; text-align: left; padding: 4px 8px; font-size: 11px; border: 1px solid #ccc; }}
  td {{ padding: 4px 8px; border: 1px solid #ddd; font-size: 11px; }}
  .win {{ color: #2a7a2a; font-weight: bold; }}
  .loss {{ color: #c22; font-weight: bold; }}
  .even {{ color: #666; }}
  .flip {{ background: #fee; }}
  .gap {{ background: #fff3cd; }}
  .sb {{ font-size: 10px; }}
  .in {{ color: #2a7a2a; }} .out {{ color: #c22; }}
  .notes {{ color: #666; font-style: italic; }}
  .decklist {{ background: #f5f5f5; padding: 8px; border-radius: 4px; font-family: Consolas, monospace; font-size: 11px; white-space: pre-wrap; column-count: 2; }}
  @media print {{ body {{ margin: 0; font-size: 11px; }} .decklist {{ column-count: 2; }} }}
</style>
</head><body>
<h1>{my_arch} — Event Prep Package</h1>
<div class="meta">{fmt.capitalize()} &bull; {tf} data &bull; {struct['rounds']} rounds &bull; {r['players']} players &bull; Top {struct['top_cut']}</div>
"""]

    n_all = sum(1 for m in r["matchups"] if m.get("wr_source") == "real_all")
    n_est = sum(1 for m in r["matchups"] if m.get("wr_source") == "estimate")
    if n_all or n_est:      # the header says "<timeframe> data": say where the numbers really come from
        bits = []
        if n_all:
            bits.append(f'{n_all} of {len(r["matchups"])} matchup numbers use results from all dates on '
                        'file (too few matches in the chosen window)')
        if n_est:
            bits.append((f'{n_est} are estimates' if n_est != 1 else '1 is an estimate')
                        + ' from overall deck strength (no matches between the two decks)')
        parts.append(f'<div class="meta">{"; ".join(bits)}.</div>')

    # Grade + summary
    parts.append(f'<div class="summary">')
    _pre = pre_ban_headline(r.get("ban"),
                            sum(m.get("n_since_ban") or 0 for m in r["matchups"]),
                            sum(m.get("wr_n") or 0 for m in r["matchups"]))
    if _pre:
        parts.append(f'Not graded: {_pre}.<br>')
        parts.append(f'Weighted WR vs field (history, not a forecast): '
                     f'<b>{r["weighted_wr"]*100:.1f}%</b>')
    else:
        parts.append(f'<span class="grade">{r["grade"]}</span> {r["grade_label"]}<br>')
        parts.append(f'Weighted WR vs field: <b>{r["weighted_wr"]*100:.1f}%</b> &bull; '
                     f'Top-{struct["top_cut"]} probability: <b>{r["top_prob"]*100:.1f}%</b>')
    parts.append(f'</div>')

    has_deck = bool(deck and deck.get("mainboard"))
    if not has_deck:
        other = pkg.get("other_deck") or {}
        why = (f'The deck loaded in the optimizer is "{other.get("name") or other.get("archetype")}" '
               f'({other.get("format") or "?"} {other.get("archetype") or ""}), not a {fmt.capitalize()} '
               f'{my_arch} list, so it is left out. ' if other else '')
        parts.append(f'<p class="notes">{why}No saved {fmt.capitalize()} {my_arch} deck is selected: this page has '
                     'no decklist and no sideboard plans. Save the 75 in My Decks, pick it under '
                     '"Load saved deck" and generate again.</p>')
        parts.append(current_list_section(my_arch, fmt, pkg.get("current_list_html") or ""))

    # Decklist (if loaded)
    if deck and deck.get("mainboard"):
        main = deck["mainboard"]
        side = deck.get("sideboard", {})
        parts.append('<h2>Decklist</h2>')
        try:        # a printout to register from must not carry a banned card in silence
            from analysis.legality import check_list
            from db.database import get_combined_connection
            con = get_combined_connection()
            try:
                bad = check_list(main, side, fmt.lower(), con)["issues"]
            finally:
                con.close()
            if bad:
                parts.append('<p style="color:#c22;"><b>Not legal to register as saved:</b> '
                             + "; ".join(f"{x['card']} ({x['issue']})" for x in bad[:12]) + '.</p>')
        except Exception:
            pass
        parts.append('<div class="decklist">')
        for card, qty in sorted(main.items()):
            parts.append(f'{qty} {card}\n')
        if side:
            parts.append('\nSideboard\n')
            for card, qty in sorted(side.items()):
                parts.append(f'{qty} {card}\n')
        parts.append('</div>')

    # Matchup table
    parts.append('<h2>Expected Field Matchups</h2>')
    # the games-2-3 column exists only when some guide really lists cards: it used to
    # print the match number a second time under "with plan"
    _show_g23 = any((m.get("flip") or {}).get("has_data") for m in r["matchups"])
    parts.append('<table><tr><th>Opponent</th><th>Count</th><th>Exp Rds</th>'
                 f'<th>{"Match WR (history)" if _pre else "G1 WR"}</th>'
                 + ('<th>G2/G3 (guide estimate)</th>' if _show_g23 else '') +
                 '<th>Your Record</th><th>SB Plan</th></tr>')

    gaps = []
    for m in r["matchups"]:
        opp = m["archetype"]
        g1 = m["g1_wr"]
        g23 = m.get("g23_wr", g1)
        flip = m.get("flip", {})
        has_sb = _key(opp) in sb_lookup
        pers = personal_by.get(_key(opp))
        # the number's footing, as on screen: matches behind it, "too few", or an estimate
        n_wr = m.get("wr_n") or 0
        if m.get("wr_source") == "estimate":
            foot = (' <span class="notes">mirror</span>' if _key(opp) == _key(my_arch)
                    else ' <span class="notes">estimate</span>')
        elif n_wr:
            # under SMALL_SAMPLE the number here is pulled well toward 50% (REAL_PRIOR), so it
            # will not equal the raw rate the Prep Checklist prints for the same matches
            foot = (f' <span class="notes">({n_wr:,}'
                    + (": too few, pulled toward 50%" if n_wr < SMALL_SAMPLE else "") + ')</span>')
        else:
            foot = ""

        # Color
        cls = "even" if _pre else ("win" if g1 >= 0.52 else ("loss" if g1 <= 0.48 else "even"))
        row_cls = ' class="flip"' if flip.get("flipped") and flip.get("delta", 0) < 0 else ""
        row_cls = ' class="gap"' if not has_sb else row_cls

        # Personal record
        if pers:
            rec_text = f'{pers["wins"]}-{pers["losses"]}-{pers["draws"]} ({pers["wr"]*100:.0f}%)'
        else:
            rec_text = '<span class="notes">no data</span>'

        # SB plan summary
        if has_sb:
            sp = sb_lookup[_key(opp)]
            play_in = sp.get("play_in", [])
            play_out = sp.get("play_out", [])
            sb_text = ""
            if play_in:         # the whole plan: three cards of nine is not a plan to play from
                sb_text += f'<span class="in">{_cards(play_in, "+")}</span><br>'
            if play_out:
                sb_text += f'<span class="out">{_cards(play_out, "-")}</span>'
            try:        # "5 in, 2 out" was printed like a plan you can play from
                from gui.tabs.prep_checklist import plan_issues
                wrong = plan_issues(sp, (deck or {}).get("mainboard") or {}, (deck or {}).get("sideboard") or {})
            except Exception:
                wrong = []
            if wrong:
                sb_text = f'<b style="color:#c22;">Unfinished: {"; ".join(wrong)}</b><br>' + sb_text
                gaps.append(opp)
            d_in, d_out = sp.get("draw_in") or [], sp.get("draw_out") or []
            if (d_in or d_out) and (d_in, d_out) != (play_in, play_out):
                sb_text += (f'<br><span class="notes">on the draw:</span> <span class="in">{_cards(d_in, "+")}</span> '
                            f'<span class="out">{_cards(d_out, "-")}</span>')
            if not sb_text:
                sb_text = '<span class="notes">plan saved (no cards)</span>'
            if sp.get("opp_build"):
                from html import escape
                sb_text = f'<span class="notes">for: {escape(sp["opp_build"])}</span><br>' + sb_text
        elif not has_deck:
            sb_text = '<span class="notes">no deck selected</span>'
            row_cls = ""
        else:
            sb_text = '<b style="color:#c22;">NO PLAN</b>'
            gaps.append(opp)

        parts.append(
            f'<tr{row_cls}><td>{opp}</td><td>{m["count"]}</td>'
            f'<td>{m["exp_rounds"]:.1f}</td>'
            f'<td class="{cls}">{g1*100:.0f}%{foot}</td>'
            + (f'<td>{f"{g23*100:.0f}%" if (m.get("flip") or {}).get("has_data") else "&mdash;"}</td>'
               if _show_g23 else '') +
            f'<td>{rec_text}</td>'
            f'<td class="sb">{sb_text}</td></tr>')

    parts.append('</table>')

    # Gap warnings
    if gaps:
        parts.append('<h2 style="color:#c22;">Missing or unfinished SB plans</h2>')
        parts.append('<p>No sideboard plan you can play from for these matchups:</p><ul>')
        for opp in gaps:
            m = next((x for x in r["matchups"] if x["archetype"] == opp), None)
            # of the decks typed into the field box, which leaves out everything outside the top 12
            pct = f" ({m['count']} of the {r['players'] - 1} opponents entered)" if m else ""
            parts.append(f'<li><b>{opp}</b>{pct}</li>')
        parts.append('</ul>')

    # Recommendations
    parts.append('<h2>Sideboard Recommendations</h2>' if not _pre else
                 '<h2>Sideboard notes from pre-ban results (history, not a forecast)</h2>')
    for rec in r.get("recs", []):
        parts.append(f'<p>{rec}</p>')

    parts.append('</body></html>')
    return "".join(parts)

