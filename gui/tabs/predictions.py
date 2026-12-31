"""
Tab - Predictions
  Table of recent predictions with status (pending / correct / wrong),
  Generate + Validate actions, and per-signal accuracy KPIs.

Rebuilt to docs/UI_DESIGN_CONTRACT.md: analytics archetype
(header -> filters -> KPIs -> content) with the page state contract
(awaiting-input / loading / results / no-results / error). Behavior,
queries and worker wiring are unchanged from the pre-revamp tab.
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QCheckBox, QStackedWidget,
)
from PyQt6.QtGui import QColor

from gui.worker_threads import DataLoadWorker
from gui.widgets.kit import SegmentedControl, KpiStrip
import gui.theme as theme
from gui.icons_util import btn_icon


# Segmented-control label -> value passed to the analysis layer.
_FORMATS = [("Standard", "standard"), ("Pioneer", "pioneer"),
            ("Modern", "modern"), ("Legacy", "legacy"), ("All", "all")]
# Accuracy cards: overall + the documented prediction types.
_TYPE_CARDS = [("overall", "Overall"), ("top_meta", "Top Meta"),
               ("trending_up", "Trending Up"), ("trending_down", "Trending Down")]


CALL_WORDS = {"top_meta": "Stays top 5", "trending_up": "Share rises", "trending_down": "Share falls"}
CALL_HELP = ("Stays top 5 = among the five most played decks that week  |  "
             "Share rises / Share falls = its share of the field moves that way")


def pending_text(target_week, today) -> str:
    """Words for a prediction with no score yet. A week (Monday to Sunday) can be scored
    once it is over; the daily job does that, Validate does it now."""
    from datetime import date, timedelta
    try:
        end = date.fromisoformat((target_week or "")[:10]) + timedelta(days=6)
    except ValueError:
        return "not yet scored"
    if today > end:
        return "week over: scored at the next daily run"
    return f"week ends {end:%b} {end.day}"


def actual_text(ptype, rank, share) -> str:
    """What happened, in the unit the call was made in: a share for a rise / fall call
    (the Predicted cell says "from 3.6%"), a rank for a top-5 call."""
    if rank is None and share is None:
        return "\u2014"
    if rank is None and not share:
        return "no lists that week"
    if ptype in ("trending_up", "trending_down") and share is not None:
        return f"to {share:.1%}"
    return f"#{rank}" if rank is not None else f"{share:.1%}"


def newest_line(predictions) -> str:
    """One line saying how current the list is, from the newest row."""
    rows = [p for p in predictions or [] if p.get("created_at")]
    if not rows:
        return ""
    p = max(rows, key=lambda r: r["created_at"])
    made, week = p["created_at"][:10], (p.get("target_week") or "")[:10]
    return f"Newest predictions: made {made}" + (f" for the week of {week}" if week else "") + "."


def accuracy_cards(report) -> dict:
    """{card key: {"correct", "total"}} for every card, plus "_old". When the report
    has per-type counts but no overall (the all-time fallback), overall is their sum:
    the screen showed "Overall: no data" beside three cards with numbers."""
    report = report or {}
    out = {"_old": bool(report.get("_old"))}
    for key, _label in _TYPE_CARDS:
        v = report.get(key)
        v = v if isinstance(v, dict) else {}
        out[key] = {"correct": int(v.get("correct") or 0), "total": int(v.get("total") or 0)}
    if not out["overall"]["total"]:
        parts = [out[k] for k, _ in _TYPE_CARDS if k != "overall"]
        out["overall"] = {"correct": sum(x["correct"] for x in parts),
                          "total": sum(x["total"] for x in parts)}
    return out


class PredictionsTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._workers = []
        self._loaded_once = False
        self._build_ui()

    def cleanup(self):
        from gui.worker_utils import stop_worker
        for w in self._workers:
            stop_worker(w)
        self._workers.clear()

    def showEvent(self, e):
        # Load existing predictions the first time the tab is shown, so it
        # opens to real content (or a proper awaiting-input state) instead of
        # a blank table.
        super().showEvent(e)
        if not self._loaded_once:
            self._loaded_once = True
            self._load()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_LG, theme.SPACE_LG,
                                  theme.SPACE_LG, theme.SPACE_LG)
        layout.setSpacing(theme.SPACE_MD)

        # -- Header: title + status + page-level refresh --------------------
        header = QHBoxLayout()
        title = QLabel("Predictions")
        title.setStyleSheet(theme.h1_style())
        header.addWidget(title)
        header.addStretch()
        self._status = QLabel("")
        self._status.setStyleSheet(f"color: {theme.TEXT_DIM}; background: transparent;")
        header.addWidget(self._status)
        self._refresh_btn = QPushButton(btn_icon("refresh"), "Refresh")
        self._refresh_btn.setStyleSheet(theme.btn_secondary())
        self._refresh_btn.clicked.connect(self._load)
        header.addWidget(self._refresh_btn)
        layout.addLayout(header)

        # -- Filters + generate/validate actions ----------------------------
        ctrl = QHBoxLayout()
        ctrl.setSpacing(theme.SPACE_SM)

        self._fmt = SegmentedControl([lbl for lbl, _ in _FORMATS], current="Standard")
        self._fmt.valueChanged.connect(lambda _v: self._load())
        ctrl.addWidget(self._fmt)

        self._weeks = QComboBox()
        for label, weeks in theme.TIMEFRAME_OPTIONS:
            if weeks is None:
                continue  # predictions need a bounded window; no All Time
            self._weeks.addItem(label, weeks)
        idx = self._weeks.findData(4)
        if idx >= 0:
            self._weeks.setCurrentIndex(idx)
        self._weeks.setFixedWidth(96)
        self._weeks.setToolTip(
            "Weeks of recent meta data used when generating predictions"
        )
        ctrl.addWidget(self._weeks)

        self._pending_only = QCheckBox("Pending only")
        self._pending_only.toggled.connect(lambda _c: self._load())
        ctrl.addWidget(self._pending_only)

        ctrl.addStretch()

        self._gen_btn = QPushButton(btn_icon("analyze"), "Generate")
        self._gen_btn.setStyleSheet(theme.btn_primary())
        self._gen_btn.clicked.connect(self._generate)
        ctrl.addWidget(self._gen_btn)

        self._val_btn = QPushButton(btn_icon("search"), "Validate")
        self._val_btn.setStyleSheet(theme.btn_success())
        self._val_btn.clicked.connect(self._validate)
        ctrl.addWidget(self._val_btn)
        layout.addLayout(ctrl)

        # -- Accuracy KPIs (which signals to trust) -------------------------
        self._kpis = KpiStrip(_TYPE_CARDS)
        layout.addWidget(self._kpis)
        # Shown only when every scored week is old: those were predicted and scored
        # while deck names in the database were unreliable (checked 2026-12-29: 14 of
        # the 24 scored "stays top 5" calls name a deck with no lists at all in the
        # target week), so the percentages say little about the method.
        self._old_note = QLabel(
            "These scores come from a few old weeks. Many of the misses are deck names that were "
            "later renamed or dropped, so read the percentages as untested, not as a track record. "
            "New weeks are scored once they end.")
        self._old_note.setWordWrap(True)
        self._old_note.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        self._old_note.setVisible(False)
        layout.addWidget(self._old_note)

        # -- Content: results table / empty state (stacked) -----------------
        self._table = QTableWidget(0, 6)
        self._table.setHorizontalHeaderLabels(
            ["Archetype", "Type", "Predicted", "Target Week", "Actual", "Correct"]
        )
        self._table.horizontalHeaderItem(1).setToolTip(
            CALL_HELP
        )
        from gui.widgets.table_helpers import keep_colors
        keep_colors(self._table)
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(1, 6):
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)

        self._empty = theme.empty_state_label(
            "No predictions yet",
            "Pick a format and click <b>Generate</b> to forecast the meta from "
            "recent trends, then <b>Validate</b> after the target week to score "
            "them.<br><br>"
            + CALL_HELP
        )

        self._stack = QStackedWidget()
        self._stack.addWidget(self._table)   # 0 = results
        self._stack.addWidget(self._empty)   # 1 = awaiting-input / no-results
        self._stack.setCurrentIndex(1)
        layout.addWidget(self._stack, 1)

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _fmt_value(self) -> str:
        return (self._fmt.value() or "Standard").lower()

    def _generate(self):
        fmt = self._fmt_value()
        weeks = self._weeks.currentData() or 4
        self._status.setText("Generating predictions\u2026")
        self._gen_btn.setEnabled(False)

        def _do():
            from analysis.predictions import generate_predictions
            return generate_predictions(fmt, weeks_back=weeks, commit=True)

        def _done(preds):
            n = len(preds) if preds else 0
            self._status.setText(f"Generated {n} prediction{'s' if n != 1 else ''}.")
            self._gen_btn.setEnabled(True)
            self._load()

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda e: (
            self._status.setText(theme.friendly_error(e)),
            self._gen_btn.setEnabled(True),
        ))
        w.start()
        self._workers.append(w)

    def _validate(self):
        fmt = self._fmt_value()
        self._status.setText("Validating\u2026")
        self._val_btn.setEnabled(False)

        def _do():
            from analysis.predictions import validate_predictions
            return validate_predictions(fmt)

        def _done(results):
            n = len(results) if results else 0
            self._status.setText(f"Validated {n} prediction{'s' if n != 1 else ''}.")
            self._val_btn.setEnabled(True)
            self._load()

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda e: (
            self._status.setText(theme.friendly_error(e)),
            self._val_btn.setEnabled(True),
        ))
        w.start()
        self._workers.append(w)

    def _load(self):
        fmt     = self._fmt_value()
        pending = self._pending_only.isChecked()

        def _do():
            from analysis.predictions import recent_predictions, accuracy_report
            preds  = recent_predictions(fmt, limit=200, pending_only=pending)
            report = accuracy_report(fmt)
            if not any(isinstance(v, dict) and v.get("total") for v in report.values()):
                report = dict(accuracy_report(fmt, limit=3650), _old=True)
            return {"predictions": preds, "report": report}

        def _show(data):
            self._populate(data.get("predictions", []))
            self._show_accuracy(data.get("report", {}))

        w = DataLoadWorker(_do)
        w.result.connect(_show)
        w.error.connect(lambda e: self._status.setText(theme.friendly_error(e)))
        w.start()
        self._workers.append(w)

    # ------------------------------------------------------------------
    # Display helpers
    # ------------------------------------------------------------------

    def _populate(self, predictions):
        self._table.setRowCount(0)
        if not predictions:
            self._stack.setCurrentIndex(1)  # awaiting-input / no-results
            return
        self._stack.setCurrentIndex(0)
        from datetime import date
        today = date.today()
        self._status.setText(newest_line(predictions))
        self._table.setRowCount(0)      # refilling in place is slow
        self._table.setRowCount(len(predictions))
        for row, p in enumerate(predictions):
            arch       = p.get("archetype", "")
            ptype      = p.get("prediction_type", "")
            pred_rank  = p.get("predicted_rank")
            pred_share = p.get("predicted_share")
            call = CALL_WORDS.get(ptype, ptype)
            predicted  = (
                f"#{pred_rank} most played" if pred_rank is not None
                else f"from {pred_share:.1%}" if pred_share is not None
                else "\u2014"
            )
            target     = (p.get("target_week") or "")[:10] or "\u2014"
            act_rank   = p.get("actual_rank")
            act_share  = p.get("actual_share")
            actual     = actual_text(ptype, act_rank, act_share)
            correct = p.get("correct")

            self._table.setItem(row, 0, QTableWidgetItem(arch))
            self._table.setItem(row, 1, QTableWidgetItem(call))
            self._table.setItem(row, 2, QTableWidgetItem(predicted))
            self._table.setItem(row, 3, QTableWidgetItem(target))
            self._table.setItem(row, 4, QTableWidgetItem(actual))

            if correct is None:
                ci = QTableWidgetItem(pending_text(p.get("target_week"), today))
                ci.setForeground(QColor(theme.TEXT_DIM))
            elif correct:
                ci = QTableWidgetItem("\u2713 correct")
                ci.setForeground(QColor(theme.WIN))
            else:
                ci = QTableWidgetItem("\u2717 wrong")
                ci.setForeground(QColor(theme.LOSS))
            self._table.setItem(row, 5, ci)

    def _show_accuracy(self, report):
        report = accuracy_cards(report)
        self._old_note.setVisible(bool(report["_old"] and report["overall"]["total"]))
        for key, _label in _TYPE_CARDS:
            v = report[key]
            if v["total"] > 0:
                acc = v["correct"] / v["total"]
                tone = "win" if acc >= 0.6 else "loss" if acc < 0.4 else "neutral"
                self._kpis.set(key, f"{acc:.0%}", f"{v['correct']} of {v['total']} right"
                               + (", all time (none scored in the last 90 days)" if report["_old"] else ""),
                               tone=tone)
            else:
                self._kpis.set(key, "\u2014", "none scored yet")
