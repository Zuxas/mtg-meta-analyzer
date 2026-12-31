"""PUZZLES tab — Solve | Inbox | Author sub-modes (Phase 2)."""
from __future__ import annotations

import json
import time
from datetime import date
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTextEdit,
    QComboBox, QScrollArea, QSpinBox, QSplitter, QFrame, QTabWidget, QTableWidget,
    QTableWidgetItem, QHeaderView, QMessageBox,
)

from analysis.puzzles.scene_builder import Scene, PlayerState, build_scene
from analysis.puzzles.feed import daily_stats, todays_feed
from db import puzzles as db_puzzles
from gui.state import UIState
from gui.state_keys import PUZZLES_DAILY_TARGET
from gui.widgets.puzzle_scene import PuzzleSceneWidget, is_boardless
from gui.widgets.puzzle_author_dialog import PuzzleAuthorDialog

from gui.widgets.table_helpers import NumItem
import gui.theme as theme
from gui.widgets.kit import toast_info


_CATEGORY_OPTIONS = [
    ("All", ""),
    ("🎯 Find lethal", "find_lethal"),
    ("🛡 Stabilize", "stabilize"),
    ("⚡ Tempo / Race", "tempo"),
    ("🎲 Outs math", "drill_outs"),
]


class PuzzlesTab(QWidget):
    """Solo solve loop + Inbox candidate review. Author opens as a dialog."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_puzzle: Optional[dict] = None
        self._reveal_t0_ms: Optional[int] = None
        self._last_rating_delta: Optional[float] = None
        self._target_override: Optional[int] = None   # "Keep going" raises the target in memory only
        self._build_ui()
        self._load_next_puzzle()
        self._refresh_inbox()

    # ── Construction ───────────────────────────────────────────
    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(6)

        self._sub_tabs = QTabWidget()
        self._sub_tabs.addTab(self._build_solve_panel(), "Solve")
        self._sub_tabs.addTab(self._build_inbox_panel(), "Inbox")
        outer.addWidget(self._sub_tabs, 1)

    def _build_solve_panel(self) -> QWidget:
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(6)

        top = QHBoxLayout()
        self._category_combo = QComboBox()
        for label, value in _CATEGORY_OPTIONS:
            self._category_combo.addItem(label, value)
        self._category_combo.currentIndexChanged.connect(self._on_category_changed)
        top.addWidget(QLabel("Category:"))
        top.addWidget(self._category_combo)
        top.addSpacing(12)
        top.addWidget(QLabel("Daily target:"))
        self._target_spin = QSpinBox()
        self._target_spin.setRange(1, 50)
        self._target_spin.setValue(10)
        self._target_spin.setToolTip("Puzzles per day. Reviews that are due come first, then new ones; "
                                     "outs-math drills are generated when the feed runs short.")
        self._target_spin.valueChanged.connect(self._on_target_changed)
        top.addWidget(self._target_spin)
        top.addStretch(1)
        self._stats_lbl = QLabel("")
        top.addWidget(self._stats_lbl)
        v.addLayout(top)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        self._scene_widget = PuzzleSceneWidget()
        # The board is a stack of fixed-size card rows (~720px tall). Wrapped
        # in a QScrollArea -- the same treatment SettingsTab / DeckAnalyzerTab /
        # EventWidget got for the 900px MainWindow min-height gate -- so a
        # board puzzle scrolls on a short window instead of forcing the
        # window taller. (Surfaced 2026-09-21: the daily feed serves overdue
        # board puzzles first, where the old newest-first order happened to
        # land on a boardless drill.)
        self._scene_scroll = QScrollArea()
        self._scene_scroll.setWidgetResizable(True)
        self._scene_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._scene_scroll.setWidget(self._scene_widget)
        splitter.addWidget(self._scene_scroll)

        right = QFrame()
        right_v = QVBoxLayout(right)
        right_v.setContentsMargins(8, 8, 8, 8)
        right_v.setSpacing(6)
        self._question_lbl = QLabel("")
        self._question_lbl.setTextFormat(Qt.TextFormat.RichText)
        self._question_lbl.setWordWrap(True)
        right_v.addWidget(self._question_lbl)

        self._answer_edit = QTextEdit()
        self._answer_edit.setPlaceholderText("Step-by-step play...")
        right_v.addWidget(self._answer_edit, 1)

        btn_row = QHBoxLayout()
        self._reveal_btn = QPushButton("Reveal solution")
        self._reveal_btn.clicked.connect(self._on_reveal)
        btn_row.addWidget(self._reveal_btn)
        right_v.addLayout(btn_row)

        self._solution_lbl = QLabel("")
        self._solution_lbl.setTextFormat(Qt.TextFormat.RichText)
        self._solution_lbl.setWordWrap(True)
        self._solution_lbl.setStyleSheet(
            f"QLabel {{ background: {theme.PANEL}; padding: 6px; "
            f"border: 1px solid {theme.BORDER}; border-radius: 4px; }}"
        )
        self._solution_lbl.hide()
        right_v.addWidget(self._solution_lbl)

        self._verdict_chip = QLabel("")
        self._verdict_chip.setTextFormat(Qt.TextFormat.RichText)
        self._verdict_chip.setWordWrap(True)
        self._verdict_chip.hide()
        right_v.addWidget(self._verdict_chip)

        verdict_row = QHBoxLayout()
        self._got_it_btn = QPushButton("✓ I had it")
        self._got_it_btn.clicked.connect(lambda: self._record_and_next("correct"))
        self._missed_btn = QPushButton("✗ Missed it")
        self._missed_btn.clicked.connect(lambda: self._record_and_next("incorrect"))
        for b in (self._got_it_btn, self._missed_btn):
            b.hide()
            verdict_row.addWidget(b)
        right_v.addLayout(verdict_row)

        self._keep_going_btn = QPushButton("Keep going \u2192")
        self._keep_going_btn.setToolTip("Serve more reviews / new puzzles beyond today's target "
                                        "(the saved target is not changed).")
        self._keep_going_btn.clicked.connect(self._on_keep_going)
        self._keep_going_btn.hide()
        right_v.addWidget(self._keep_going_btn)

        splitter.addWidget(right)
        splitter.setSizes([720, 320])
        v.addWidget(splitter, 1)
        self._solve_splitter = splitter
        self._question_panel = right
        return panel

    def _build_inbox_panel(self) -> QWidget:
        panel = QWidget()
        v = QVBoxLayout(panel)
        v.setContentsMargins(4, 4, 4, 4)
        v.setSpacing(6)

        # Toolbar: refresh + category filter
        top = QHBoxLayout()
        self._inbox_category_combo = QComboBox()
        for label, value in _CATEGORY_OPTIONS:
            self._inbox_category_combo.addItem(label, value)
        self._inbox_category_combo.currentIndexChanged.connect(self._refresh_inbox)
        top.addWidget(QLabel("Filter:"))
        top.addWidget(self._inbox_category_combo)
        refresh_btn = QPushButton("↻ Refresh")
        refresh_btn.clicked.connect(self._refresh_inbox)
        top.addWidget(refresh_btn)
        top.addStretch(1)
        v.addLayout(top)

        self._inbox_table = QTableWidget(0, 4)
        self._inbox_table.setHorizontalHeaderLabels(["Type", "Position", "Turn", "Score"])
        self._inbox_table.verticalHeader().setVisible(False)
        self._inbox_table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self._inbox_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._inbox_table.setSelectionBehavior(
            QTableWidget.SelectionBehavior.SelectRows
        )
        v.addWidget(self._inbox_table, 1)

        # Action buttons
        btns = QHBoxLayout()
        promote_btn = QPushButton("📥 Promote → Author")
        promote_btn.clicked.connect(self._on_promote_selected)
        dismiss_btn = QPushButton("✗ Dismiss")
        dismiss_btn.clicked.connect(self._on_dismiss_selected)
        btns.addWidget(promote_btn)
        btns.addWidget(dismiss_btn)
        btns.addStretch(1)
        v.addLayout(btns)
        return panel

    # ── Solve mode data flow ───────────────────────────────────
    def _on_category_changed(self, _idx: int) -> None:
        self._target_override = None     # "Keep going" is per category/session, not sticky
        self._load_next_puzzle()

    def _on_target_changed(self, value: int) -> None:
        self._target_override = None
        try:
            UIState.instance().set(PUZZLES_DAILY_TARGET, int(value))
        except Exception:
            pass    # a preferences error must not abort the app (PyQt6 aborts on a raising slot)
        self._load_next_puzzle()

    def _on_keep_going(self) -> None:
        stats = daily_stats(self._effective_target(), date.today(),
                            self._category_combo.currentData() or None)
        self._target_override = stats.done_today + 1
        self._load_next_puzzle()

    def _effective_target(self) -> int:
        return self._target_override or int(self._target_spin.value())

    def _load_next_puzzle(self) -> None:
        cat = self._category_combo.currentData() or None
        self._refresh_stats()
        self._keep_going_btn.hide()
        try:
            feed = todays_feed(cat, self._effective_target(), date.today())
        except Exception as exc:                       # noqa: BLE001
            # Every Solve-tab slot ends here, and PyQt6 aborts the process on a
            # raising slot. The feed reads (and may write, via top-up) the live
            # DB, which a scrape can hold locked. Degrade to a message.
            self._current_puzzle = None
            self._question_lbl.setText(
                f"<i style='color:{theme.TEXT_DIM};'>Feed unavailable: {exc}. "
                "Press F5 / Reload Tab to retry.</i>")
            self._answer_edit.clear(); self._answer_edit.setEnabled(False)
            self._reveal_btn.setEnabled(False)
            self._solution_lbl.hide(); self._verdict_chip.hide()
            self._got_it_btn.hide(); self._missed_btn.hide()
            return
        if not feed.puzzles:
            self._current_puzzle = None
            if feed.remaining == 0:
                nxt = (f"next reviews due {feed.next_due.isoformat()}" if feed.next_due
                       else "nothing scheduled yet")
                self._question_lbl.setText(
                    f"<b style='color:#80c890;'>Done for today \u2713</b> "
                    f"<span style='color:{theme.TEXT_DIM};'>\u2014 {nxt}</span>")
                self._keep_going_btn.show()
            else:
                self._question_lbl.setText(
                    f"<i style='color:{theme.TEXT_DIM};'>Queue is empty. "
                    "Promote a candidate from the Inbox tab or run "
                    "scripts/scan_for_puzzles.py to populate it.</i>")
            self._answer_edit.clear(); self._answer_edit.setEnabled(False)
            self._reveal_btn.setEnabled(False)
            self._solution_lbl.hide()
            self._verdict_chip.hide()
            self._got_it_btn.hide(); self._missed_btn.hide()
            self._scene_widget.set_scene(_empty_scene())
            self._apply_board_layout(boardless=True)
            return
        puzzle = feed.puzzles[0]
        self._current_puzzle = puzzle
        self._render_puzzle(puzzle)

    def showEvent(self, event):
        super().showEvent(event)
        if getattr(self, "_hydrated_state", False):
            return
        self._hydrated_state = True
        saved = UIState.instance().get(PUZZLES_DAILY_TARGET)
        if saved is not None and hasattr(self, "_target_spin"):
            self._target_spin.blockSignals(True)
            self._target_spin.setValue(max(1, min(50, int(saved))))
            self._target_spin.blockSignals(False)
            self._load_next_puzzle()

    def _render_puzzle(self, puzzle: dict) -> None:
        self._reveal_t0_ms = int(time.monotonic() * 1000)
        self._answer_edit.clear(); self._answer_edit.setEnabled(True)
        self._reveal_btn.setEnabled(True)
        self._solution_lbl.hide()
        self._verdict_chip.hide()
        self._got_it_btn.hide(); self._missed_btn.hide()
        cat_label = {
            "find_lethal": "🎯 Find lethal",
            "stabilize": "🛡 Stabilize",
            "tempo": "⚡ Tempo / Race",
            "drill_outs": "🎲 Outs math",
        }.get(puzzle["category"], puzzle["category"])
        stars = "★" * puzzle["difficulty"] + "☆" * (5 - puzzle["difficulty"])
        self._question_lbl.setText(
            f"<div style='color:{theme.ACCENT};font-size:11px;'>{cat_label} · {stars}</div>"
            f"<div style='font-size:14px;font-weight:bold;margin-top:4px;'>"
            f"{puzzle['question']}</div>"
            f"<div style='color:{theme.TEXT_DIM};font-size:11px;margin-top:6px;'>"
            f"{puzzle.get('notes', '') or ''}</div>"
        )
        scene = Scene.from_dict(puzzle["scene"])
        self._scene_widget.set_scene(scene)
        self._apply_board_layout(boardless=is_boardless(scene))

    def _apply_board_layout(self, *, boardless: bool) -> None:
        """GR-7: boardless puzzles (drill_outs, or any scene with no cards
        anywhere) render a compact question-card layout -- PuzzleSceneWidget
        hidden entirely, question panel takes the vast majority of the tab
        width. Board-having puzzles keep the original board+question split
        unaffected."""
        self._scene_scroll.setVisible(not boardless)
        self._scene_widget.setVisible(not boardless)
        if boardless:
            # A hidden splitter child is auto-collapsed by QSplitter, but
            # setSizes() too so the question panel dominates deterministically
            # regardless of any prior manual drag of the splitter handle.
            self._solve_splitter.setSizes([0, 1])
        else:
            self._solve_splitter.setSizes([720, 320])

    def _render_verdict_chip(self, result: dict) -> None:
        """Show the auto-grader verdict as a colored chip below the
        author's solution. Self-grade buttons remain for user override."""
        requested = (self._current_puzzle or {}).get("grading_mode") or "self"
        colors = {
            "correct":     "#80c890",
            "partial":     "#d4a050",
            "incorrect":   "#d88060",
            "user_marked": "#808080",
        }
        color = colors.get(result.get("verdict"), "#808080")
        fallback_tag = ""
        if result.get("grader_used") != requested and requested != "self":
            fallback_tag = (
                f" <span style='color:#808080;font-size:9px;'>"
                f"(fallback from {requested})</span>"
            )
        self._verdict_chip.setText(
            f"<div style='border-left:3px solid {color};padding:4px 8px;"
            f"background:#1a1a22;color:#e6e6e6;font-size:11px;'>"
            f"<b style='color:{color};'>{result.get('verdict', '?').upper()}</b>"
            f"{fallback_tag}<br/>"
            f"<span style='color:#aaa;'>{result.get('explanation', '')}</span></div>"
        )
        self._verdict_chip.show()

    def _on_reveal(self) -> None:
        if self._current_puzzle is None:
            return
        self._solution_lbl.setText(
            f"<b>Author's solution:</b><br/>"
            + (self._current_puzzle["solution_text"]
               .replace("\n", "<br/>"))
        )
        self._solution_lbl.show()
        # Auto-grade if puzzle's grading_mode is keyword or llm
        from analysis.puzzles.graders import grade
        user_answer = self._answer_edit.toPlainText().strip()
        if user_answer:
            try:
                result = grade(self._current_puzzle, user_answer)
                self._render_verdict_chip(result)
            except BaseException:
                # Defensive: grading should never crash the reveal
                pass
        else:
            self._verdict_chip.hide()
        self._got_it_btn.show(); self._missed_btn.show()
        self._reveal_btn.setEnabled(False)

    def _record_and_next(self, verdict: str) -> None:
        if self._current_puzzle is None:
            return
        ms = None
        if self._reveal_t0_ms is not None:
            ms = int(time.monotonic() * 1000) - self._reveal_t0_ms
        db_puzzles.record_attempt(
            puzzle_id=self._current_puzzle["id"],
            user_answer=self._answer_edit.toPlainText(),
            verdict=verdict,
            grader_used="self",
            time_spent_ms=ms,
        )
        # Rating update is best-effort on top of the recorded attempt -- a bug
        # here must never block advancing to the next puzzle.
        self._last_rating_delta = None
        try:
            from analysis.puzzles.rating_loop import apply_attempt
            res = apply_attempt(
                puzzle_id=self._current_puzzle["id"],
                difficulty=self._current_puzzle["difficulty"],
                verdict=verdict,
            )
            if res is not None:
                self._last_rating_delta = res.user_delta
        except BaseException:
            pass
        self._load_next_puzzle()

    def _refresh_stats(self) -> None:
        target = self._effective_target()
        parts = []
        try:
            today = daily_stats(target, date.today(), self._category_combo.currentData() or None)
            parts.append(f"<b>Today {today.done_today}/{target}</b>")
            if today.due_count:
                parts.append(f"{today.due_count} due")
            if today.new_count:
                parts.append(f"{today.new_count} new")
            if today.streak >= 2:
                parts.append(f"streak {today.streak}\U0001F525")
        except Exception:                              # noqa: BLE001 -- see _load_next_puzzle
            parts.append(f"<b>Today ?/{target}</b>")
        stats = db_puzzles.get_session_stats()
        wr_pct = stats["wr_overall"] * 100
        self._stats_lbl.setText(
            " \u00b7 ".join(parts)
            + f" <span style='color:{theme.TEXT_DIM};'>| All time:</span> "
            f"<b style='color:#80c890;'>{stats['n_solved']} \u2713</b> \u00b7 "
            f"<b style='color:#d88060;'>{stats['n_missed']} \u2717</b> \u00b7 "
            f"{wr_pct:.0f}%"
            + self._rating_html()
        )

    def _rating_html(self) -> str:
        """Solver's Glicko rating + last-attempt delta, appended to the session
        line. Best-effort: never let a rating read break the stats display."""
        try:
            from analysis.puzzles.rating_loop import get_user_rating
            r = get_user_rating()
        except BaseException:
            return ""
        delta_html = ""
        if self._last_rating_delta is not None:
            d = self._last_rating_delta
            color = "#80c890" if d >= 0 else "#d88060"
            delta_html = (
                f" <span style='color:{color};'>"
                f"{'+' if d >= 0 else ''}{d:.0f}</span>"
            )
        return (
            f" <span style='color:{theme.TEXT_DIM};'>· Rating</span> "
            f"<b style='color:{theme.ACCENT};'>{r.mu:.0f}</b>"
            f"<span style='color:{theme.TEXT_DIM};'>&plusmn;{r.phi:.0f}</span>"
            + delta_html
        )

    # ── Inbox mode ─────────────────────────────────────────────
    def _refresh_inbox(self) -> None:
        cat = self._inbox_category_combo.currentData() or None
        rows = db_puzzles.get_inbox(category=cat, top_n=200)
        self._inbox_table.setUpdatesEnabled(False)
        self._inbox_table.setSortingEnabled(False)
        self._inbox_table.setRowCount(len(rows))
        for r, row in enumerate(rows):
            kind = QTableWidgetItem((row["category"] or "").replace("_", " ").capitalize())
            kind.setData(Qt.ItemDataRole.UserRole, row)
            self._inbox_table.setItem(r, 0, kind)
            self._inbox_table.setItem(r, 1, QTableWidgetItem(_inbox_position(row)))
            self._inbox_table.setItem(r, 2, NumItem(str(row["turn_num"])))
            self._inbox_table.setItem(r, 3, NumItem(f"{row['heuristic_score']:.2f}"))
        self._inbox_table.setSortingEnabled(True)
        self._inbox_table.setUpdatesEnabled(True)

    def _selected_inbox_row(self) -> Optional[dict]:
        # The row carries its own candidate: looking it up by row number in the unsorted,
        # unfiltered list promoted or dismissed a different puzzle after a sort or filter.
        item = self._inbox_table.item(self._inbox_table.currentRow(), 0)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _on_promote_selected(self) -> None:
        row = self._selected_inbox_row()
        if row is None:
            toast_info(self, "No selection", "Pick a candidate row first.")
            return
        # Synthetic candidates (e.g. sim-mined lethal puzzles) carry the full
        # scene + solution in evidence and have no cached replay. Prefer that;
        # fall back to rebuilding from a cached MTGA replay for real matches.
        prefill = _prefill_from_evidence(row)
        if prefill is not None:
            scene, kwargs = prefill
        else:
            scene = build_scene(
                arena_match_id=row["arena_match_id"],
                game_num=int(row["game_num"] or 1),
                turn_num=int(row["turn_num"]),
            )
            if scene is None:
                QMessageBox.warning(
                    self, "Scene unavailable",
                    f"No cached replay for {row['arena_match_id']} and no "
                    "embedded scene. Run replay_fetcher or play the match again.",
                )
                return
            kwargs = {}
        dlg = PuzzleAuthorDialog(
            scene=scene, inbox_id=row["id"],
            suggested_category=row["category"], parent=self, **kwargs,
        )
        if dlg.exec():
            self._refresh_inbox()
            self._load_next_puzzle()

    def _on_dismiss_selected(self) -> None:
        row = self._selected_inbox_row()
        if row is None:
            return
        db_puzzles.dismiss_inbox(row["id"])
        self._refresh_inbox()

    # Test helper
    def findChild_text_recursive(self) -> str:
        out = []
        for lbl in self.findChildren(QLabel):
            out.append(lbl.text())
        for te in self.findChildren(QTextEdit):
            out.append(te.placeholderText() or "")
            out.append(te.toPlainText() or "")
        return " ".join(out)

    def cleanup(self) -> None:
        pass


def _empty_scene() -> Scene:
    return Scene(
        arena_match_id="", game_num=0, turn_num=0, play_or_draw="play",
        you=PlayerState(name="You"), opp=PlayerState(name="Opp"),
        notes="",
    )


def _format_line(line: list) -> tuple[str, list]:
    """Turn a mined action line (['PLAY_LAND:Marsh Flats', 'Bolt', ...]) into
    a numbered human solution + the card-name keyword list."""
    steps, cards = [], []
    for i, step in enumerate(line, 1):
        kind, _, name = str(step).partition(":")
        if name:  # 'PLAY_LAND:Name'
            steps.append(f"{i}. Play {name}")
            cards.append(name)
        else:      # bare card name = a cast
            steps.append(f"{i}. Cast {kind}")
            cards.append(kind)
    steps.append("Then attack for lethal.")
    return "\n".join(steps), cards


def _inbox_position(row: dict) -> str:
    """One line on the position, without the solution the evidence carries."""
    try:
        sc = json.loads(row.get("evidence") or "")["scene"]
        me, opp = sc["you"], sc["opp"]
        n = len(me.get("hand") or [])
        return (f"{me.get('name') or 'You'} at {me.get('life')} against {opp.get('name') or 'opponent'} at "
                f"{opp.get('life')}, {n} card{'' if n == 1 else 's'} in hand")
    except (ValueError, TypeError, KeyError, AttributeError):
        return f"From your match {str(row.get('arena_match_id') or '')[:8]}, game {row.get('game_num') or 1}"


def _prefill_from_evidence(row: dict):
    """If an inbox row carries an embedded scene (synthetic/sim-mined
    candidate), return (Scene, author_prefill_kwargs). Else None so the caller
    falls back to rebuilding a scene from a cached replay."""
    raw = row.get("evidence")
    if not raw:
        return None
    try:
        ev = json.loads(raw)
    except (ValueError, TypeError):
        return None
    scene_d = ev.get("scene") if isinstance(ev, dict) else None
    if not scene_d:
        return None
    try:
        scene = Scene.from_dict(scene_d)
    except (KeyError, TypeError):
        return None
    line = ev.get("solution_line") or []
    solution, cards = _format_line(line) if line else ("", [])
    remaining = scene.opp.life
    if ev.get("source") == "gauntlet-miner":
        # real opponent board: blockers + a revealed hand the kill was verified vs
        opp = ev.get("opp_deck") or scene.opp.name
        blockers = sum(1 for c in scene.opp.battlefield_creatures if not c.tapped)
        question = (f"{opp} is at {remaining} with {blockers} untapped "
                    f"creature(s) and their hand revealed. You have lethal "
                    f"this turn. What's the line?")
        # the deck's own pilot missing it = a harder find
        difficulty = 4 if ev.get("apl_found") is False else 3
    else:
        question = (f"You have lethal this turn — opponent at "
                    f"{remaining}. What's the line?")
        difficulty = 4 if ev.get("greedy_misses") else 2
    kwargs = {
        "suggested_question": question,
        "suggested_solution": solution,
        "suggested_keywords": cards,
        "suggested_difficulty": difficulty,
        "suggested_grading": "self",
    }
    return scene, kwargs
