"""
Tab — Charts
Interactive chart controls on the left, live embedded matplotlib canvas on the right.

Supports: Meta Share | Archetype Trend | Matchup Heatmap
All charts are rendered live inside the GUI. Save PNG writes the current
canvas figure to data/charts/ without re-generating.
"""
import os
from datetime import datetime, timedelta

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel, QPushButton,
    QComboBox, QGroupBox, QCheckBox, QListWidget, QListWidgetItem,
    QSizePolicy, QDateEdit, QSpinBox,
)
from PyQt6.QtCore import QDate, Qt

from gui.widgets.chart_canvas import ChartCanvas
from gui.worker_threads import DataLoadWorker
import gui.theme as theme
from gui.icons_util import btn_icon
from gui.state import UIState
from gui.state_keys import (
    CHARTS_TIMEFRAME, CHARTS_CHART_TYPE, CHARTS_FORMAT,
    CHARTS_TOP_N, CHARTS_COMPARE_ARCHETYPES,
)

_project_root = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


class ChartsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._hydrated_state = False
        self._workers = []
        self._build_ui()
        self._refresh_archetypes()

    def cleanup(self):
        """Stop all running workers. Called by MainWindow on app exit."""
        from gui.worker_utils import stop_worker
        for w in self._workers:
            stop_worker(w)
        self._workers.clear()
        if hasattr(self, "_canvas") and hasattr(self._canvas, "_worker"):
            stop_worker(getattr(self._canvas, "_worker", None))

    # ------------------------------------------------------------------
    # Sticky state
    # ------------------------------------------------------------------

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_hydrated_state", False):
            return
        self._hydrate_from_state()
        self._hydrated_state = True
        # GR-4: don't leave the tab an empty void until Generate is clicked --
        # auto-fire the (now-hydrated) last-used chart type on first show.
        # Guarded by the same one-shot flag as hydration above, so switching
        # back to this tab later never re-triggers a second auto-generate.
        self._auto_generate_on_first_show()

    def _current_type_is_ready(self) -> bool:
        """True if generate() will actually plot something for the current
        chart type given the current control values. Trend/Compare/Untapped
        modes need an archetype (or a >=2-item compare list) that may not be
        populated yet on a fresh launch -- in that case we fall back to the
        always-safe Meta Share default rather than auto-firing into
        "Enter an archetype name." with nothing plotted."""
        chart_type = self._type.currentText()
        if chart_type in ("Archetype Trend", "Untapped Ladder Trend"):
            return bool(self._arch.currentText().strip())
        if chart_type == "Compare Trends":
            return self._compare_list.count() >= 2
        return True  # Meta Share / Meta Positioning / Matchup Heatmap need no extra input

    def _auto_generate_on_first_show(self) -> None:
        """GR-4: auto-generate the last-used chart type (sticky state) --
        or the default Meta Share if that type isn't safely generatable yet
        -- through the same async Generate path (generate() -> ChartCanvas.
        plot_*() -> background QThread loader), so the UI thread is never
        blocked."""
        if not self._current_type_is_ready():
            self._type.blockSignals(True)
            self._type.setCurrentText("Meta Share")
            self._type.blockSignals(False)
            self._on_type_changed("Meta Share")
        self.generate()

    def _hydrate_from_state(self) -> None:
        state = UIState.instance()

        # Chart type (QComboBox) — actual attr: self._type
        chart_type = state.get(CHARTS_CHART_TYPE)
        if chart_type and hasattr(self, "_type"):
            self._type.blockSignals(True)
            idx = self._type.findText(chart_type)
            if idx >= 0:
                self._type.setCurrentIndex(idx)
            self._type.blockSignals(False)

        # Timeframe (QComboBox) — actual attr: self._weeks
        tf = state.get(CHARTS_TIMEFRAME)
        if tf and hasattr(self, "_weeks"):
            self._weeks.blockSignals(True)
            idx = self._weeks.findText(tf)
            if idx >= 0:
                self._weeks.setCurrentIndex(idx)
            self._weeks.blockSignals(False)

        # Format (QComboBox) — actual attr: self._fmt
        fmt = state.get(CHARTS_FORMAT)
        if fmt and hasattr(self, "_fmt"):
            self._fmt.blockSignals(True)
            idx = self._fmt.findText(fmt)
            if idx >= 0:
                self._fmt.setCurrentIndex(idx)
            self._fmt.blockSignals(False)

        # Top N (QSpinBox)
        top_n = state.get(CHARTS_TOP_N)
        if top_n is not None and hasattr(self, "_top_n"):
            self._top_n.blockSignals(True)
            self._top_n.setValue(int(top_n))
            self._top_n.blockSignals(False)

        # Compare list (QListWidget with plain text items, add/remove via buttons)
        # NOTE: self._compare_list items are NOT checkable; they use add/remove
        # buttons, so itemChanged won't fire. Restore the saved list of strings.
        compare = state.get(CHARTS_COMPARE_ARCHETYPES, [])
        if compare and hasattr(self, "_compare_list"):
            self._compare_list.blockSignals(True)
            self._compare_list.clear()
            for arch in compare:
                self._compare_list.addItem(arch)
            self._compare_list.blockSignals(False)

    def _persist_charts_compare(self) -> None:
        """Persist the compare-trends archetype list to UIState."""
        if not hasattr(self, "_compare_list"):
            return
        items = [
            self._compare_list.item(i).text()
            for i in range(self._compare_list.count())
        ]
        UIState.instance().set(CHARTS_COMPARE_ARCHETYPES, items)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG)
        root.setSpacing(theme.SPACE_MD)

        title = QLabel("Charts")
        title.setStyleSheet(theme.h1_style())
        root.addWidget(title)

        outer = QHBoxLayout()
        outer.setSpacing(theme.SPACE_SM)
        root.addLayout(outer, 1)

        # ── Left: controls panel ──────────────────────────────────────
        ctrl = QGroupBox("Chart Controls")
        ctrl.setFixedWidth(230)
        ctrl.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        cv = QVBoxLayout(ctrl)
        cv.setSpacing(theme.SPACE_SM)

        # Chart type
        cv.addWidget(QLabel("Chart Type:"))
        self._type = QComboBox()
        self._type.addItems(["Meta Share", "Archetype Trend", "Compare Trends", "Meta Positioning", "Matchup Heatmap", "Untapped Ladder Trend"])
        self._type.currentTextChanged.connect(self._on_type_changed)
        self._type.currentTextChanged.connect(
            lambda txt: UIState.instance().set(CHARTS_CHART_TYPE, txt)
        )
        cv.addWidget(self._type)

        # Format
        cv.addWidget(QLabel("Format:"))
        self._fmt = QComboBox()
        self._fmt.addItems(["standard", "pioneer", "modern", "legacy", "all"])
        self._fmt.currentIndexChanged.connect(self._refresh_archetypes)
        self._fmt.currentTextChanged.connect(
            lambda txt: UIState.instance().set(CHARTS_FORMAT, txt)
        )
        cv.addWidget(self._fmt)

        # Archetype (Trend only) — editable combo populated from DB
        self._arch_label = QLabel("Archetype:")
        cv.addWidget(self._arch_label)
        self._arch = QComboBox()
        self._arch.setEditable(True)
        self._arch.setMinimumWidth(160)
        self._arch.lineEdit().setPlaceholderText("e.g. Izzet Prowess")
        self._arch.lineEdit().returnPressed.connect(self._on_arch_enter)
        cv.addWidget(self._arch)

        # Compare list (shown for Compare Trends mode)
        self._compare_label = QLabel("Selected archetypes:")
        self._compare_label.setStyleSheet(f"color: {theme.ACCENT}; font-weight: bold;")
        cv.addWidget(self._compare_label)
        self._compare_list = QListWidget()
        self._compare_list.setMaximumHeight(120)
        self._compare_list.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        self._compare_list.setStyleSheet(
            f"background: {theme.INPUT}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.BORDER}; font-size: 10px;"
        )
        cv.addWidget(self._compare_list)

        cmp_row = QHBoxLayout()
        self._add_arch_btn = QPushButton("+ Add")
        self._add_arch_btn.setStyleSheet(theme.btn_secondary())
        self._add_arch_btn.clicked.connect(self._add_compare_arch)
        cmp_row.addWidget(self._add_arch_btn)
        self._rm_arch_btn = QPushButton(btn_icon("cancel"), "Remove")
        self._rm_arch_btn.setStyleSheet(theme.btn_secondary())
        self._rm_arch_btn.clicked.connect(self._remove_compare_arch)
        cmp_row.addWidget(self._rm_arch_btn)
        self._compare_btn_row = QWidget()
        self._compare_btn_row.setLayout(cmp_row)
        cv.addWidget(self._compare_btn_row)

        # Timeframe
        cv.addWidget(QLabel("Timeframe:"))
        self._weeks = QComboBox()
        for label, _ in theme.TIMEFRAME_OPTIONS:
            self._weeks.addItem(label)
        self._weeks.setCurrentText(theme.TIMEFRAME_DEFAULT)
        self._weeks.currentTextChanged.connect(
            lambda txt: UIState.instance().set(CHARTS_TIMEFRAME, txt)
        )
        cv.addWidget(self._weeks)

        # Top N (not shown for Trend)
        self._top_label = QLabel("Top N archetypes:")
        cv.addWidget(self._top_label)
        self._top_n = QSpinBox()
        self._top_n.setRange(3, 20)
        self._top_n.setValue(10)
        self._top_n.valueChanged.connect(
            lambda v: UIState.instance().set(CHARTS_TOP_N, int(v))
        )
        cv.addWidget(self._top_n)

        # Date range
        cv.addWidget(QLabel("From:"))
        self._date_from = QDateEdit()
        self._date_from.setDate(QDate.currentDate().addDays(-84))
        self._date_from.setCalendarPopup(True)
        self._date_from.setDisplayFormat("yyyy-MM-dd")
        cv.addWidget(self._date_from)

        cv.addWidget(QLabel("To:"))
        self._date_to = QDateEdit()
        self._date_to.setDate(QDate.currentDate())
        self._date_to.setCalendarPopup(True)
        self._date_to.setDisplayFormat("yyyy-MM-dd")
        cv.addWidget(self._date_to)

        self._use_dates = QCheckBox("Use date range")
        cv.addWidget(self._use_dates)


        # Buttons
        self._gen_btn = QPushButton(btn_icon("analyze"), "Generate Chart")
        self._gen_btn.setStyleSheet(theme.btn_primary())
        self._gen_btn.clicked.connect(self.generate)
        cv.addWidget(self._gen_btn)

        self._save_btn = QPushButton(btn_icon("export"), "Save PNG")
        self._save_btn.setStyleSheet(theme.btn_secondary())
        self._save_btn.clicked.connect(self._save_png)
        cv.addWidget(self._save_btn)

        self._status = QLabel("")
        self._status.setWordWrap(True)
        cv.addWidget(self._status)
        cv.addStretch()      # Generate sits under the controls, not at the bottom of the pane

        outer.addWidget(ctrl)

        # ── Right: chart canvas ───────────────────────────────────────
        self._canvas = ChartCanvas()
        outer.addWidget(self._canvas, 1)

        # Initial visibility — must run after all controls are created
        self._on_type_changed("Meta Share")

    def _on_type_changed(self, chart_type):
        is_trend     = chart_type == "Archetype Trend"
        is_compare   = chart_type == "Compare Trends"
        is_untapped  = chart_type == "Untapped Ladder Trend"
        need_arch    = is_trend or is_compare or is_untapped
        self._arch_label.setVisible(need_arch)
        self._arch.setVisible(need_arch)
        self._compare_label.setVisible(is_compare)
        self._compare_list.setVisible(is_compare)
        self._compare_btn_row.setVisible(is_compare)
        self._top_label.setVisible(not need_arch)
        self._top_n.setVisible(not need_arch)

    def _get_date_range(self):
        if not self._use_dates.isChecked():
            # Top N was picked all-time while the chart drew the chosen weeks:
            # "2 weeks" plotted last year's decks and left out the current #1.
            weeks = theme.TIMEFRAME_OPTIONS[self._weeks.currentIndex()][1]
            return (datetime.now() - timedelta(weeks=weeks) if weeks else None), None
        since = datetime.fromisoformat(
            self._date_from.date().toString("yyyy-MM-dd")
        )
        until = datetime.fromisoformat(
            self._date_to.date().toString("yyyy-MM-dd")
        )
        return since, until

    def generate(self):
        chart_type = self._type.currentText()
        fmt   = self._fmt.currentText()
        weeks = theme.TIMEFRAME_OPTIONS[self._weeks.currentIndex()][1]
        top   = self._top_n.value()
        since, until = self._get_date_range()
        # Two weeks of weekly points is two dots per deck: draw 8 weeks instead,
        # as the Dashboard chart does, and say so when done.
        self._widened = (chart_type in ("Meta Share", "Archetype Trend", "Compare Trends")
                         and weeks is not None and weeks < 8 and until is None)
        if self._widened:
            weeks, since = 8, datetime.now() - timedelta(weeks=8)

        self._gen_btn.setEnabled(False)
        self._status.setText("Generating\u2026")

        try:
            if chart_type == "Meta Share":
                self._canvas.plot_meta_share(fmt, top, weeks, since, until)
            elif chart_type == "Archetype Trend":
                arch = self._arch.currentText().strip()
                if not arch:
                    self._status.setText("Enter an archetype name.")
                    return
                self._canvas.plot_trend(arch, fmt, weeks, since, until)
            elif chart_type == "Compare Trends":
                archetypes = [
                    self._compare_list.item(i).text()
                    for i in range(self._compare_list.count())
                ]
                if len(archetypes) < 2:
                    self._status.setText("Add at least 2 archetypes to compare.")
                    return
                self._canvas.plot_compare(archetypes, fmt, weeks, since, until)
            elif chart_type == "Meta Positioning":
                self._canvas.plot_scatter(fmt, top, weeks, since, until)
            elif chart_type == "Matchup Heatmap":
                self._canvas.plot_heatmap(fmt, top, 3, since, until)
            elif chart_type == "Untapped Ladder Trend":
                arch = self._arch.currentText().strip()
                if not arch:
                    self._status.setText("Enter an archetype name (matches MTGA ladder names).")
                    return
                self._canvas.plot_untapped_trend(arch, fmt)
            self._status.setText("Done. Shown over 8 weeks: a shorter window is too few weekly points."
                                 if getattr(self, "_widened", False) else "Done.")
        except Exception as e:
            self._status.setText(theme.friendly_error(e))
        finally:
            self._gen_btn.setEnabled(True)

    def _on_arch_enter(self):
        """Enter key in archetype field: add to compare list in Compare mode, generate otherwise."""
        if self._type.currentText() == "Compare Trends":
            self._add_compare_arch()
        else:
            self.generate()

    def _add_compare_arch(self):
        arch = self._arch.currentText().strip()
        if not arch:
            return
        # Don't add duplicates
        existing = [
            self._compare_list.item(i).text()
            for i in range(self._compare_list.count())
        ]
        if arch not in existing:
            self._compare_list.addItem(arch)
        self._arch.lineEdit().clear()
        self._persist_charts_compare()

    def _remove_compare_arch(self):
        for item in self._compare_list.selectedItems():
            self._compare_list.takeItem(self._compare_list.row(item))
        self._persist_charts_compare()

    def _save_png(self):
        """Save the currently displayed chart figure to data/charts/."""
        charts_dir = os.path.join(_project_root, "data", "charts")
        os.makedirs(charts_dir, exist_ok=True)
        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = self._type.currentText().replace(" ", "_").lower()
        fmt  = self._fmt.currentText()
        path = os.path.join(charts_dir, f"{name}_{fmt}_{ts}.png")
        try:
            self._canvas._fig.savefig(
                path, dpi=150, bbox_inches="tight", facecolor=theme.CHART_BG
            )
            self._status.setText(f"Saved: {os.path.basename(path)}")
        except Exception as e:
            self._status.setText(f"Save failed: {e}")

    # ------------------------------------------------------------------
    # External API — called from other tabs (e.g. clicking a row in Dashboard)
    # ------------------------------------------------------------------

    def _refresh_archetypes(self):
        """Populate the archetype combo with top archetypes for the current format."""
        fmt = self._fmt.currentText()

        def _do():
            from db.database import get_combined_connection
            from analysis.win_rates import is_all_formats
            conn = get_combined_connection()
            try:
                q = """
                    SELECT d.archetype, COUNT(*) AS cnt
                    FROM decks d
                    JOIN events e ON e.id = d.event_id
                    WHERE d.archetype != ''
                """
                params = []
                from db.formats import format_clause
                _fc, _fp = format_clause(fmt, "e.format")
                q += _fc
                params += _fp
                q += " GROUP BY d.archetype ORDER BY cnt DESC LIMIT 100"
                rows = conn.execute(q, params).fetchall()
            finally:
                conn.close()
            return [r[0] for r in rows]

        w = DataLoadWorker(_do)
        w.result.connect(self._on_archetypes_loaded)
        w.start()
        self._workers.append(w)

    def _on_archetypes_loaded(self, archetypes: list):
        current = self._arch.currentText()
        self._arch.blockSignals(True)
        self._arch.clear()
        self._arch.addItems(archetypes)
        idx = self._arch.findText(current)
        self._arch.setCurrentIndex(idx if idx >= 0 else -1)
        if idx < 0:
            self._arch.lineEdit().setText(current)
        self._arch.blockSignals(False)

    def show_archetype_trend(self, archetype, format_name="standard"):
        """Programmatically load this tab and render a trend chart."""
        self._type.setCurrentText("Archetype Trend")
        self._arch.setCurrentText(archetype)
        self._fmt.setCurrentText(format_name)
        self._canvas.plot_trend(
            archetype, format_name,
            theme.TIMEFRAME_OPTIONS[self._weeks.currentIndex()][1],
        )
