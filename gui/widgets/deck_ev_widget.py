"""
gui/widgets/deck_ev_widget.py -- Field-weighted EV view for a saved deck.

Per-deck dashboard that combines paper matchup data + Untapped Bo3 +
SB plan difficulty bumps into a single field-weighted WR with a
matchup-by-matchup breakdown.

Auto-runs when a deck is loaded. The field is paper lists since the last ban when there
are enough of them, else the last 14 days (analysis.deck_ev).
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QCheckBox, QFrame, QTableWidget, QTableWidgetItem, QHeaderView, QGroupBox,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont

from gui.icons_util import btn_icon
import gui.theme as theme


def _wr_color(wr: float) -> QColor:
    """Foreground color for a win-rate value (0..1)."""
    if wr >= 0.60:   return QColor(80, 220, 100)
    if wr >= 0.55:   return QColor(120, 190, 130)
    if wr >= 0.45:   return QColor(theme.TEXT)
    if wr >= 0.40:   return QColor(220, 140, 120)
    return QColor(230, 90, 70)


_SOURCE_COLORS = {
    "paper":    QColor(theme.ACCENT),
    "untapped": QColor(166, 117, 194),  # untapped purple-ish
    "mirror":   QColor(theme.TEXT_DIM),
    "guess":    QColor(theme.WARN),
    "thin":     QColor(theme.WARN),
}


def field_words(source: str) -> str:
    """Plain words for compute_deck_ev's field_source, with the Dashboard scope."""
    try:
        from analysis.win_rates import get_event_scope
        scope = {"paper": "paper events", "online": "online events"}.get(get_event_scope() or "", "all events")
    except Exception:
        scope = "all events"
    return {"decks-14d": f"decklists of {scope}, last 14 days",
            "matches-14d": "match seats in tournament results, last 14 days (too few decklists)",
            }.get(source or "", str(source))


class DeckEvWidget(QWidget):
    """Per-deck field-weighted EV breakdown."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._deck_id = None
        self._result = None
        self._build_ui()

    def set_deck(self, deck: dict):
        """Load EV view for the given deck."""
        if not deck or not deck.get("id"):
            self._render_empty()
            return
        self._deck_id = deck["id"]
        self._recompute()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM,
                                theme.SPACE_SM, theme.SPACE_SM)
        root.setSpacing(8)

        # Top: headline EV + recalc button
        header_row = QHBoxLayout()
        self._head_lbl = QLabel("Loading…")
        hf = QFont()
        hf.setPointSize(18)
        hf.setBold(True)
        self._head_lbl.setFont(hf)
        # Wraps: the headline + coverage text must not set the tab's min width.
        self._head_lbl.setWordWrap(True)
        header_row.addWidget(self._head_lbl, 1)

        self._recalc_btn = QPushButton(
            btn_icon("refresh"), "Recalculate")
        self._paper = QCheckBox("Paper field")
        self._paper.setChecked(True)
        self._paper.setToolTip(
            "On: the field is paper lists since the last ban (or the last 28 days when the ban is\n"
            "over 90 days old). An RC is paper. Needs 300 paper lists; with fewer, or with the\n"
            "Dashboard set to Paper or Online, the last 14 days are used and the line below says so.\n"
            "Off: always the last 14 days of the Dashboard's All events / Paper / Online choice.")
        self._paper.toggled.connect(lambda _on: self._recompute())
        header_row.addWidget(self._paper)
        self._recalc_btn.setStyleSheet(theme.btn_secondary())
        self._recalc_btn.clicked.connect(self._recompute)
        header_row.addWidget(self._recalc_btn)
        root.addLayout(header_row)

        # Subline: covered field share + low-confidence
        self._sub_lbl = QLabel("")
        self._sub_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        self._sub_lbl.setWordWrap(True)
        root.addWidget(self._sub_lbl)
        self._ban_lbl = QLabel("")
        self._ban_lbl.setStyleSheet(f"color: {theme.WARN}; font-size: 11px;")
        self._ban_lbl.setWordWrap(True)
        self._ban_lbl.setVisible(False)
        root.addWidget(self._ban_lbl)

        # Best / Worst summary
        bw_row = QHBoxLayout()
        self._best_box = QGroupBox("Top favorable matchups")
        self._best_layout = QVBoxLayout(self._best_box)
        self._best_layout.setContentsMargins(8, 14, 8, 8)
        bw_row.addWidget(self._best_box, 1)
        self._worst_box = QGroupBox("Top unfavorable matchups")
        self._worst_layout = QVBoxLayout(self._worst_box)
        self._worst_layout.setContentsMargins(8, 14, 8, 8)
        bw_row.addWidget(self._worst_box, 1)
        root.addLayout(bw_row)

        # Full breakdown table
        breakdown_lbl = QLabel(
            "<b>Per-matchup breakdown</b>  "
            f"<span style='color:{theme.TEXT_DIM};font-size:10px;'>"
            "(sorted by contribution to total EV)</span>"
        )
        root.addWidget(breakdown_lbl)
        from gui.widgets.table_helpers import keep_colors
        self._tbl = keep_colors(QTableWidget(0, 9))
        self._tbl.setHorizontalHeaderLabels([
            "Opponent", "Field %", "Pre-board WR", "Post-board WR",
            "Your label", "Source", "Matches", "Adds to total", "Post-board need"
        ])
        self._tbl.horizontalHeaderItem(3).setToolTip(
            "The pre-board win rate moved by YOUR difficulty label on the saved sideboard plan:\n"
            "Easy +5 points, Hard -5, Medium or no plan: unchanged.\n"
            "A label you set, not a measurement; the total above uses this column.")
        self._tbl.horizontalHeaderItem(4).setToolTip(
            "The difficulty you set on your sideboard plan for this matchup (My Decks >\n"
            "Sideboard Plans). A dash = no plan saved.")
        self._tbl.horizontalHeaderItem(6).setToolTip(
            "Matches behind the win rate. Under 20 is marked 'too few': one good or bad day\n"
            "moves the number a lot.")
        self._tbl.horizontalHeaderItem(8).setToolTip(
            "How often you must win sideboarded GAMES for this matchup to be an even MATCH.\n"
            "Assumes games 2 and 3 are won at the same rate; play / draw is not modelled.\n"
            "Post-board GAME win rate this sideboard plan has to reach for the\n"
            "matchup to become a 50% MATCH (Chapin MG-12: P = p1(2q-q^2) + (1-p1)q^2,\n"
            "game 1 held at the observed match WR). Shown for matchups under 50%."
        )
        self._tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._tbl.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._tbl.verticalHeader().setVisible(False)
        self._tbl.setAlternatingRowColors(False)
        hh = self._tbl.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for ci in range(1, 9):
            hh.setSectionResizeMode(ci, QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self._tbl, 1)

    def _recompute(self):
        if not self._deck_id:
            self._render_empty()
            return
        try:
            from analysis.deck_ev import compute_deck_ev
            self._result = compute_deck_ev(self._deck_id, paper_first=self._paper.isChecked())
        except Exception as exc:
            self._head_lbl.setText(f"Error: {exc}")
            self._sub_lbl.setText("")
            self._tbl.setRowCount(0)
            return

        if "error" in self._result:
            self._head_lbl.setText(f"Error: {self._result['error']}")
            self._sub_lbl.setText("")
            self._tbl.setRowCount(0)
            return

        self._render(self._result)

    def _render_empty(self):
        self._head_lbl.setText("Select a deck on the left.")
        self._sub_lbl.setText("")
        self._tbl.setRowCount(0)
        self._clear_layout(self._best_layout)
        self._clear_layout(self._worst_layout)

    @staticmethod
    def _clear_layout(layout):
        while layout.count():
            item = layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

    def _render(self, r: dict):
        wr_pct = r["field_weighted_wr"] * 100
        self._ban_lbl.setText(r.get("ban_note") or "")
        self._ban_lbl.setVisible(bool(r.get("ban_note")))
        # Observed (paper/Untapped) share of the whole expected field: mirrors
        # and decks under the field floor are not counted as data (#70).
        has_data = r.get("observed_share", 0.0) * 100
        try:        # same rough range the Prep Checklist shows; colour only a clear result
            from gui.tabs.prep_checklist import ev_range
            half = ev_range(r) * 100
        except Exception:
            half = None
        rng = f" +/-{half:.0f}" if half is not None else ""
        # ban_note ends this way only when under half the matches are post-ban
        # (analysis.tournament.ban_evidence_text): then the number is history, the
        # same wording the Event Optimizer uses, and it is not coloured as a result.
        stale = self._stale = "before the ban" in (r.get("ban_note") or "")
        head = (f"Historical benchmark vs this field: {wr_pct:.0f}%{rng} (pre-ban results, not a current forecast)"
                if stale else f"Expected win rate vs this field: {wr_pct:.0f}%{rng}")
        self._head_lbl.setText(f"{head}   |   {has_data:.0f}% of field has matchup data")
        self._best_box.setTitle("Historically favorable matchups" if stale else "Top favorable matchups")
        self._worst_box.setTitle("Historically unfavorable matchups" if stale else "Top unfavorable matchups")
        clear = not stale and (half is None or abs(wr_pct - 50) > half)
        self._head_lbl.setStyleSheet(
            f"color: {_wr_color(r['field_weighted_wr']).name() if clear else theme.TEXT};"
        )
        self._head_lbl.setToolTip(
            "How the ARCHETYPE does in tournament results, not your own record with it. "
            "Each matchup's win rate weighted by how much of the field that deck is. "
            "The +/- is a rough range from the match counts behind each number; "
            "when it reaches 50% the deck is not clearly ahead or behind.")

        cov = r["field_total_share"] * 100
        low = r["low_confidence_share"] * 100
        g1 = r.get("g1_prior") or {}
        g1_txt = (f"  ·  G1 prior {g1['p1']*100:.1f}% (n={g1['n']}, match_log)"
                  if g1.get("p1") is not None else "")
        math_txt = "  ·  post-board math" if r.get("use_match_math") else ""
        fs = r.get("field_source")
        if fs == "decks-14d" and self._paper.isChecked():
            from analysis.win_rates import get_event_scope
            if not get_event_scope():
                fs = field_words(fs) + " (under 300 recent paper lists)"
        field_txt = (f"  ·  field from {field_words(fs)}" if fs and fs != "explicit" else "")
        self._sub_lbl.setToolTip(
            "The field each matchup is weighted by is named at the end of this line. With 'Paper field'\n"
            "on it follows the Prep Checklist's rule: paper lists since the last ban, when there are 300.")
        self._sub_lbl.setText(
            f"{r['deck_archetype']}  ·  "
            f"covers {cov:.0f}% of expected field  ·  "
            f"<span style='color:{theme.WARN};'>{low:.0f}% from under 20 matches</span>  ·  "
            f"{r.get('guess_share', 0.0) * 100:.0f}% of the estimate has no matchup data (50% baseline)  ·  "
            f"{len(r['rows'])} matchups in field{field_txt}{g1_txt}{math_txt}"
        )
        self._sub_lbl.setTextFormat(Qt.TextFormat.RichText)

        # Best / worst summaries
        self._clear_layout(self._best_layout)
        def _plain(row, color):
            # "Amulet Titan: 58% over 161 matches, 4.5% of the field"
            n = row.get("sample_n") or 0
            basis = f"over {n} matches" if n else "no matches: an estimate"
            if stale:                 # history, not a result: no green / red
                color = theme.TEXT
            lbl = QLabel(
                f"<b>{row['opponent']}</b>: "
                f"<span style='color:{color};'>{row['post_board_wr']*100:.0f}%</span> "
                f"<span style='color:{theme.TEXT_DIM};'>{basis}, "
                f"{row['share']*100:.1f}% of the field</span>")
            lbl.setStyleSheet("font-size: 12px;")
            return lbl

        _read = lambda rows: [x for x in rows if (x.get("sample_n") or 0) >= 20]
        for row in _read(r["best"]):
            self._best_layout.addWidget(_plain(row, theme.OK))
        if not _read(r["best"]):
            empty = QLabel("(no >55% post-board matchups)")
            empty.setStyleSheet(f"color: {theme.TEXT_DIM}; font-style: italic;")
            self._best_layout.addWidget(empty)
        self._best_layout.addStretch()

        self._clear_layout(self._worst_layout)
        for row in _read(r["worst"]):
            self._worst_layout.addWidget(_plain(row, theme.ERR))
        if not _read(r["worst"]):
            empty = QLabel("(no <45% post-board matchups)")
            empty.setStyleSheet(f"color: {theme.TEXT_DIM}; font-style: italic;")
            self._worst_layout.addWidget(empty)
        self._worst_layout.addStretch()

        # Full table
        rows = r["rows"]
        self._tbl.setRowCount(len(rows))
        moved = False
        for ri, row in enumerate(rows):
            name = QTableWidgetItem(row["opponent"])
            self._tbl.setItem(ri, 0, name)

            share = QTableWidgetItem(f"{row['share']*100:.1f}%")
            share.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._tbl.setItem(ri, 1, share)

            guess = row["source"] == "guess"      # no matches: "50.0%" would read as a result
            pre = QTableWidgetItem("\u2014" if guess else f"{row['pre_board_wr']*100:.1f}%")
            if guess:
                pre.setToolTip("No match results between the two decks: counted as 50% in the total.")
            thin = row["source"] == "thin"      # 5-9 matches: on file, shown, not used
            if thin and row.get("thin_wr") is not None:
                pre.setText(f"{row['thin_wr']*100:.0f}% (not used)")
                pre.setToolTip(f"{row['thin_wr']*100:.0f}% over {row['sample_n']} matches -- the same matches the "
                               "Prep Checklist shows. Too few to move the total: counted as 50% there.")
            pre.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            pre.setForeground(QColor(theme.TEXT) if getattr(self, "_stale", False)      # history: no red / green
                              else theme.edge_fg(row['pre_board_wr'], row.get("sample_n") or 0))
            self._tbl.setItem(ri, 2, pre)

            post = QTableWidgetItem("\u2014" if guess or thin else f"{row['post_board_wr']*100:.1f}%")
            shift = round((row["post_board_wr"] - row["pre_board_wr"]) * 100)
            if shift and row.get("difficulty"):
                post.setToolTip(f"{row['pre_board_wr']*100:.1f}% moved {shift:+d} points by your "
                                f"'{row['difficulty']}' label on the sideboard plan. A label, not a measurement.")
            post.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            post.setForeground(QColor(theme.TEXT) if getattr(self, "_stale", False)      # history: no red / green
                              else theme.edge_fg(row['post_board_wr'], row.get("sample_n") or 0))
            self._tbl.setItem(ri, 3, post)
            moved = moved or bool(shift)

            diff_item = QTableWidgetItem(row.get("difficulty") or "—")
            diff_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            diff_colors = {"Easy": theme.OK, "Medium": theme.WARN, "Hard": theme.ERR}
            if row.get("difficulty") in diff_colors:
                diff_item.setForeground(QColor(diff_colors[row["difficulty"]]))
            self._tbl.setItem(ri, 4, diff_item)

            src = row["source"]
            src_item = QTableWidgetItem(src)
            src_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            src_item.setForeground(_SOURCE_COLORS.get(src, QColor(theme.TEXT)))
            self._tbl.setItem(ri, 5, src_item)

            n_item = QTableWidgetItem((str(row["sample_n"]) + (": too few" if row["sample_n"] < 20 else ""))
                                      if row["sample_n"] > 0 else "—")
            n_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if row["sample_n"] < 20 and src != "mirror":
                n_item.setForeground(QColor(theme.WARN))
            self._tbl.setItem(ri, 6, n_item)

            contrib_item = QTableWidgetItem(f"{row['contribution']*100:.2f}pp")
            contrib_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._tbl.setItem(ri, 7, contrib_item)

            # "To reach 50%, post-board games have to be at X%" -- only for
            # matchups that are under 50% after the sideboard plan.
            req = row.get("required_q_for_even")
            if row["post_board_wr"] < 0.5 and req is not None:
                req_item = QTableWidgetItem(f"{req*100:.1f}%")
                req_item.setForeground(QColor(
                    theme.TEXT_DIM if getattr(self, "_stale", False)       # built on pre-ban results
                    else theme.WARN if req <= 0.6 else theme.ERR))
                req_item.setToolTip(
                    f"To reach a 50% match win rate vs {row['opponent']}, this sideboard "
                    f"plan has to get post-board games to {req*100:.1f}% "
                    f"(game 1 held at {row.get('p1', row['pre_board_wr'])*100:.1f}%)."
                )
            else:
                req_item = QTableWidgetItem("—")
                req_item.setForeground(QColor(theme.TEXT_DIM))
            req_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            self._tbl.setItem(ri, 8, req_item)
        self._tbl.setColumnHidden(3, not moved)     # no label moves a number: it repeated Pre-board
