"""Full-depth replay viewer (M2).

A QMainWindow that steps through one cached match at event granularity:
left timeline tree, center lazy event table, right detail tabs + card
preview. Consumes analysis.replay_events.build_event_stream output via a
background worker; never re-parses Player.log itself.

See docs/superpowers/specs/2026-05-22-replay-viewer-design.md (M2).
Display logic lives in gui/replay_view_model.py (Qt-free, unit-tested).
"""
from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import QAbstractTableModel, Qt, QModelIndex, QSortFilterProxyModel
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QTableView, QSplitter, QHeaderView, QSizePolicy, QAbstractItemView,
    QToolButton, QLineEdit, QButtonGroup, QCheckBox,
    QTreeWidget, QTreeWidgetItem,
    QTabWidget, QTableWidget, QTableWidgetItem, QListWidget, QTextEdit,
    QComboBox, QMenu,
)
from PyQt6.QtGui import QAction, QPixmap

import gui.theme as theme
from gui import replay_view_model as vm
from gui.widgets.replay_board_panel import ReplayBoardPanel


class ReplayEventTableModel(QAbstractTableModel):
    """Lazy table over events[], showing only visible_seqs rows.

    Columns: # / Turn / Player / Event. Lazy in the sense that data() formats
    one row on demand; a 2000-event match builds no per-row widgets.
    """

    COLUMNS = ["#", "Turn", "Player", "Event"]

    def __init__(self, events: list[dict], visible_seqs: list[int],
                 my_seat: Optional[int], opp_seat: Optional[int],
                 opp_name: str = "Opp", parent=None):
        super().__init__(parent)
        self._events = events
        self._by_seq = {e.get("seq"): e for e in events}
        self._visible = list(visible_seqs)
        self._my_seat = my_seat
        self._opp_seat = opp_seat
        self._opp_name = opp_name or "Opp"

    # -- lazy reset on filter change ---------------------------------------
    def set_visible_seqs(self, seqs: list[int]) -> None:
        self.beginResetModel()
        self._visible = list(seqs)
        self.endResetModel()

    # -- seq <-> row mapping (for selection sync) --------------------------
    def seq_for_row(self, row: int) -> Optional[int]:
        if 0 <= row < len(self._visible):
            return self._visible[row]
        return None

    def row_for_seq(self, seq: int) -> Optional[int]:
        try:
            return self._visible.index(seq)
        except ValueError:
            return None

    def event_for_row(self, row: int) -> Optional[dict]:
        seq = self.seq_for_row(row)
        return self._by_seq.get(seq) if seq is not None else None

    # -- QAbstractTableModel API ------------------------------------------
    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._visible)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self.COLUMNS)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if (orientation == Qt.Orientation.Horizontal
                and role == Qt.ItemDataRole.DisplayRole):
            return self.COLUMNS[section]
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or role != Qt.ItemDataRole.DisplayRole:
            return None
        ev = self.event_for_row(index.row())
        if ev is None:
            return None
        row = vm.format_event_row(ev, self._my_seat, self._opp_seat, self._opp_name)
        col = index.column()
        if col == 0:
            return str(row["seq"])
        if col == 1:
            return str(row["turn"]) if row["turn"] is not None else ""
        if col == 2:
            return row["player"]
        if col == 3:
            return row["summary"]
        return None


class ReplayViewerWindow(QMainWindow):
    """Top-level, non-modal full-depth replay viewer."""

    def __init__(self, arena_match_id: str, opp_name: str = "",
                 my_deck_label: str = "", parent=None, *, defer_load: bool = False,
                 loader=None, notes_enabled: bool = True):
        """loader: optional callable(force: bool) -> stream dict, for non-Arena
        sources (MTGO: analysis.mtgo_replay.build_mtgo_event_stream). Notes and
        marks persist by arena_match_id, so other sources pass notes_enabled=False."""
        super().__init__(parent)
        self._arena_match_id = arena_match_id
        self._loader = loader
        self._notes_enabled = notes_enabled
        self._marked_seqs: set[int] = set()
        self._notes_loaded = False  # gate: don't persist before notes load
        self._opp_name = opp_name or "Opp"
        self._my_deck_label = my_deck_label
        self._stream: Optional[dict] = None
        self._model: Optional[ReplayEventTableModel] = None
        self._current_seq: Optional[int] = None
        self._my_seat: Optional[int] = None
        self._opp_seat: Optional[int] = None
        self._worker = None

        self.setWindowTitle(f"Replay Viewer — {arena_match_id}")
        self.setMinimumSize(1100, 720)
        self.setStyleSheet(f"background: {theme.BG}; color: {theme.TEXT};")
        # Non-modal window: free its memory when the user closes it.
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)

        self._build_ui()
        if not defer_load:
            self._start_load(force=False)

    # ── UI skeleton ────────────────────────────────────────────────
    def _build_ui(self) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(theme.SPACE_MD, theme.SPACE_SM,
                                 theme.SPACE_MD, theme.SPACE_SM)
        outer.setSpacing(theme.SPACE_SM)

        # Top bar: match meta + nav (nav buttons wired in Task 9)
        self._topbar = QHBoxLayout()
        self._meta_lbl = QLabel("Loading…")
        self._meta_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        self._topbar.addWidget(self._meta_lbl, 1)
        self._counter_lbl = QLabel("")
        self._counter_lbl.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        self._topbar.addWidget(self._counter_lbl)
        outer.addLayout(self._topbar)

        # Nav buttons (added to the existing topbar, left of the counter)
        self._nav_btns = {}
        for key, glyph, tip in (("first", "◀◀", "First event"),
                                ("prev", "◀", "Previous"),
                                ("next", "▶", "Next"),
                                ("last", "▶▶", "Last event")):
            b = QToolButton()
            b.setText(glyph)
            b.setToolTip(tip)
            b.setStyleSheet(theme.btn_secondary())
            b.clicked.connect(lambda _=False, k=key: self._on_nav(k))
            self._topbar.insertWidget(self._topbar.count() - 1, b)
            self._nav_btns[key] = b

        self._jump_btn = QToolButton()
        self._jump_btn.setText("Jump To ▾")
        self._jump_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._jump_btn.setStyleSheet(theme.btn_secondary())
        self._jump_btn.setMenu(QMenu(self._jump_btn))
        self._topbar.insertWidget(self._topbar.count() - 1, self._jump_btn)

        self._mark_btn = QToolButton()
        self._mark_btn.setText("☆ Mark")
        self._mark_btn.setStyleSheet(theme.btn_secondary())
        self._mark_btn.setToolTip("Mark this event as important (saved with the replay)")
        self._mark_btn.setEnabled(False)
        self._mark_btn.clicked.connect(self._toggle_mark)
        self._topbar.insertWidget(self._topbar.count() - 1, self._mark_btn)

        self._export_btn = QToolButton()
        self._export_btn.setText("Export review")
        self._export_btn.setStyleSheet(theme.btn_secondary())
        self._export_btn.setToolTip("Export a Markdown review (notes + marked events)")
        self._export_btn.setEnabled(False)   # enabled once a replay loads
        self._export_btn.clicked.connect(self._on_export_review)
        self._topbar.insertWidget(self._topbar.count() - 1, self._export_btn)

        # Filter row: kind-group chips + search box
        filt = QHBoxLayout()
        filt.setSpacing(theme.SPACE_XS)
        self._chip_boxes = {}
        for group in vm.KIND_GROUPS:
            cb = QCheckBox(group)
            cb.setChecked(group not in vm.DEFAULT_OFF_GROUPS)
            cb.setStyleSheet(f"color: {theme.TEXT_DIM};")
            cb.stateChanged.connect(self._on_chip_changed)
            filt.addWidget(cb)
            self._chip_boxes[group] = cb
        filt.addStretch()
        self._search = QLineEdit()
        self._search.setPlaceholderText("Search events…")
        self._search.setStyleSheet(
            f"QLineEdit {{ background: {theme.INPUT}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.BORDER}; border-radius: 4px; padding: 3px 8px; }}"
        )
        self._search.textChanged.connect(self._on_search_changed)
        filt.addWidget(self._search)
        outer.addLayout(filt)

        self._active_groups = {
            g for g in vm.KIND_GROUPS if g not in vm.DEFAULT_OFF_GROUPS
        }
        self._proxy = None

        # Center: event table (tree + detail added in later tasks)
        self._table = QTableView()
        self._table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self._table.setAlternatingRowColors(True)
        self._table.verticalHeader().setVisible(False)
        self._table.setStyleSheet(
            f"QTableView {{ background: {theme.PANEL}; border: 1px solid {theme.BORDER}; "
            f"gridline-color: {theme.BORDER_LO}; alternate-background-color: {theme.INPUT}; }}"
            f"QHeaderView::section {{ background: {theme.SURFACE}; color: {theme.TEXT_DIM}; "
            f"border: none; padding: 4px; }}"
        )
        body = QSplitter(Qt.Orientation.Horizontal)
        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setStyleSheet(
            f"QTreeWidget {{ background: {theme.PANEL}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.BORDER}; }}"
        )
        self._tree.itemClicked.connect(self._on_tree_item_clicked)
        body.addWidget(self._tree)
        body.addWidget(self._table)

        # Right pane: detail tabs + card preview
        right = QWidget()
        right_v = QVBoxLayout(right)
        right_v.setContentsMargins(0, 0, 0, 0)
        self._tabs = QTabWidget()
        self._detail_tbl = QTableWidget(0, 2)
        self._detail_tbl.setHorizontalHeaderLabels(["Field", "Value"])
        self._detail_tbl.horizontalHeader().setStretchLastSection(True)
        self._detail_tbl.verticalHeader().setVisible(False)
        self._tabs.addTab(self._detail_tbl, "Event Details")
        self._stack_list = QListWidget()
        self._tabs.addTab(self._stack_list, "Stack")
        notes_tab = QWidget()
        notes_v = QVBoxLayout(notes_tab)
        notes_v.setContentsMargins(0, 0, 0, 0)
        self._notes = QTextEdit()
        self._notes.setPlaceholderText(
            "Notes for this replay (saved to your match log)…"
        )
        notes_v.addWidget(self._notes, 1)
        notes_btn_row = QHBoxLayout()
        self._notes_save_btn = QPushButton("Save notes")
        self._notes_save_btn.setStyleSheet(theme.btn_secondary())
        self._notes_save_btn.clicked.connect(
            lambda: self._persist_replay_notes(flash=True)
        )
        notes_btn_row.addWidget(self._notes_save_btn)
        self._notes_status = QLabel("")
        self._notes_status.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 10px;"
        )
        notes_btn_row.addWidget(self._notes_status)
        notes_btn_row.addStretch()
        notes_v.addLayout(notes_btn_row)
        self._tabs.addTab(notes_tab, "Notes")
        right_v.addWidget(self._tabs, 1)
        self._preview = QLabel()
        self._preview.setMinimumHeight(180)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setStyleSheet(
            f"background: {theme.PANEL}; border: 1px solid {theme.BORDER};"
        )
        right_v.addWidget(self._preview)
        body.addWidget(right)

        body.setStretchFactor(0, 1)  # tree
        body.setStretchFactor(1, 3)  # table
        body.setStretchFactor(2, 2)  # right pane
        outer.addWidget(body, 1)

        self._board_panel = ReplayBoardPanel()
        self._board_panel.setMinimumHeight(180)
        outer.addWidget(self._board_panel)
        self._last_board_seq = None  # memo so re-signals don't rebuild needlessly

        controls = QHBoxLayout()
        controls.setSpacing(theme.SPACE_SM)
        # Speed / Animate (playback, M5) are not built; two dead controls were removed 2026-12-31.
        self._show_board_changes = QCheckBox("Show Board Changes")
        controls.addWidget(self._show_board_changes)
        self._show_board_changes.stateChanged.connect(
            lambda *_: self._render_board(force=True)
        )
        controls.addStretch()
        controls.addWidget(QLabel("Always Visible:"))
        self._always_combo = QComboBox()
        self._always_combo.addItems(["Life", "Mana", "Phase", "Stack"])
        self._always_combo.currentTextChanged.connect(
            lambda *_: self._refresh_always_visible()
        )
        controls.addWidget(self._always_combo)
        self._always_lbl = QLabel("")
        self._always_lbl.setStyleSheet(f"color: {theme.ACCENT};")
        controls.addWidget(self._always_lbl)
        outer.addLayout(controls)

    # ── data load ─────────────────────────────────────────────────────
    def _start_load(self, force: bool) -> None:
        from gui.worker_threads import DataLoadWorker
        self._meta_lbl.setText("Loading replay…")

        def _do():
            if self._loader is not None:
                return self._loader(force)
            from analysis.replay_events import build_event_stream
            return build_event_stream(self._arena_match_id, force_refresh=force)

        w = DataLoadWorker(_do)
        w.result.connect(self._on_data_ready)
        w.error.connect(lambda msg: self._meta_lbl.setText(f"Load failed: {msg}"))
        w.finished.connect(w.deleteLater)
        w.start()
        self._worker = w

    def _on_data_ready(self, stream: Optional[dict]) -> None:
        if stream is None:
            self._meta_lbl.setText(
                "Replay data not found (MTGO game log missing)." if self._loader else
                "Match not found in Player.log / Player-prev.log "
                "(log may have rotated)."
            )
            return
        self._last_board_seq = None  # reset board memo so a reload re-renders
        self._stream = stream
        self._load_replay_notes()
        self._my_seat = stream.get("my_seat")
        self._opp_seat = stream.get("opp_seat")
        self._opp_name = stream.get("opp_name") or self._opp_name
        events = stream.get("events") or []

        self._model = ReplayEventTableModel(
            events, [e.get("seq") for e in events],
            self._my_seat, self._opp_seat, self._opp_name,
        )
        self._proxy = QSortFilterProxyModel(self)
        self._proxy.setSourceModel(self._model)
        self._proxy.setFilterKeyColumn(3)  # Event column
        self._proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self._table.setModel(self._proxy)
        self._populate_tree()
        self._apply_kind_filter()   # already present from Task 9; tree now precedes it
        self._build_jump_menu()
        hdr = self._table.horizontalHeader()
        hdr.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self._table.selectionModel().selectionChanged.connect(
            self._on_table_selection
        )

        meta = stream.get("match_meta") or {}
        self._meta_lbl.setText(
            f"{meta.get('event_name') or 'Match'}  ·  vs {self._opp_name}  ·  "
            f"{len(events)} events"
        )
        self._export_btn.setEnabled(True)
        if events:
            self._select_seq(events[0].get("seq"))

    # ── selection ─────────────────────────────────────────────────────────
    def _select_seq(self, seq: Optional[int]) -> None:
        if seq is None or self._model is None:
            return
        src_row = self._model.row_for_seq(seq)
        if src_row is None:
            return  # seq filtered out of the visible set; leave the cursor put
        self._current_seq = seq
        if self._proxy is not None:
            proxy_idx = self._proxy.mapFromSource(self._model.index(src_row, 0))
            if proxy_idx.isValid():
                self._table.selectRow(proxy_idx.row())
                # Jump To / the tree left the row just under the bottom edge. A row already in
                # view (one the player clicked) must not move.
                if not self._table.viewport().rect().contains(self._table.visualRect(proxy_idx)):
                    self._table.scrollTo(proxy_idx, self._table.ScrollHint.PositionAtCenter)
        total = self._model.rowCount()
        self._counter_lbl.setText(f"Event {src_row + 1}/{total}")
        leaf = getattr(self, "_leaf_by_seq", {}).get(seq)
        if leaf is not None:
            p = leaf.parent()
            while p is not None:
                p.setExpanded(True)
                p = p.parent()
            self._tree.setCurrentItem(leaf)
            self._tree.scrollToItem(leaf)
        ev = self._model.event_for_row(src_row)
        if ev is not None:
            self._update_detail(ev)
            self._update_preview(ev)
            self._refresh_always_visible()
        self._render_board()
        self._refresh_mark_button()

    def _on_table_selection(self, *args) -> None:
        idxs = self._table.selectionModel().selectedRows()
        if not idxs or self._model is None or self._proxy is None:
            return
        src_idx = self._proxy.mapToSource(idxs[0])
        seq = self._model.seq_for_row(src_idx.row())
        if seq is not None and seq != self._current_seq:
            self._select_seq(seq)

    def _on_nav(self, direction: str) -> None:
        if self._model is None or self._proxy is None:
            return
        # Navigate among rows currently visible in the proxy (kind filter AND
        # search), so Next/Prev never jumps to a row the search hides.
        visible = []
        for pr in range(self._proxy.rowCount()):
            src = self._proxy.mapToSource(self._proxy.index(pr, 0))
            seq = self._model.seq_for_row(src.row())
            if seq is not None:
                visible.append(seq)
        target = vm.nav_target(visible, self._current_seq, direction)
        if target is not None:
            self._select_seq(target)

    def _on_chip_changed(self, *args) -> None:
        self._active_groups = {
            g for g, cb in self._chip_boxes.items() if cb.isChecked()
        }
        self._apply_kind_filter()

    def _apply_kind_filter(self) -> None:
        if self._model is None or self._stream is None:
            return
        events = self._stream.get("events") or []
        allowed = vm.kinds_for_groups(self._active_groups)
        self._model.set_visible_seqs(vm.filter_events(events, allowed))
        if self._model.rowCount() == 0:
            self._counter_lbl.setText("0 events")
            self._current_seq = None
            self._refresh_mark_button()   # disable Mark when nothing is visible
            return
        # Keep cursor valid after the row set changes. set_visible_seqs reset
        # the model and cleared the table selection, so re-select in BOTH cases:
        # if the current event was filtered out, jump to the next visible one;
        # otherwise re-sync the surviving selection (highlight + counter).
        if self._model.row_for_seq(self._current_seq) is None:
            visible = [self._model.seq_for_row(r) for r in range(self._model.rowCount())]
            self._select_seq(vm.nav_target(visible, self._current_seq, "next"))
        else:
            self._select_seq(self._current_seq)

    def _populate_tree(self) -> None:
        if self._stream is None:
            return
        from gui import replay_view_model as _vm
        self._tree.clear()
        self._leaf_by_seq = {}
        tree = _vm.build_timeline_tree(
            self._stream.get("events") or [], self._my_seat, self._opp_seat,
            self._opp_name,
        )

        def _add(parent_item, node):
            item = QTreeWidgetItem([node.get("label", "")])
            if node.get("type") == "event":
                item.setData(0, Qt.ItemDataRole.UserRole, node.get("seq"))
                self._leaf_by_seq[node.get("seq")] = item
            if parent_item is None:
                self._tree.addTopLevelItem(item)
            else:
                parent_item.addChild(item)
            for child in node.get("children", []):
                _add(item, child)
            return item

        for game_node in tree:
            top = _add(None, game_node)
            top.setExpanded(True)

    def _find_tree_leaf(self, seq):
        return getattr(self, "_leaf_by_seq", {}).get(seq)

    def _on_tree_item_clicked(self, item, _col) -> None:
        seq = item.data(0, Qt.ItemDataRole.UserRole)
        if seq is not None:
            self._select_seq(seq)

    def _on_search_changed(self, text: str) -> None:
        if self._proxy is not None:
            self._proxy.setFilterFixedString(text)

    def _update_detail(self, event: dict) -> None:
        rows = vm.event_details_rows(event, self._my_seat, self._opp_seat,
                                     self._opp_name)
        self._detail_tbl.setRowCount(len(rows))
        for r, (label, value) in enumerate(rows):
            self._detail_tbl.setItem(r, 0, QTableWidgetItem(label))
            self._detail_tbl.setItem(r, 1, QTableWidgetItem(value))
        self._stack_list.clear()
        for sr in vm.stack_rows(event):
            tgt = f" -> {sr['targets']}" if sr["targets"] else ""
            self._stack_list.addItem(
                f"{sr['pos']}. {sr['name']} ({sr['controller']}){tgt}"
            )

    def _detail_text(self) -> str:
        """Concatenated detail-table text (used by tests + accessibility)."""
        out = []
        for r in range(self._detail_tbl.rowCount()):
            for c in range(2):
                it = self._detail_tbl.item(r, c)
                if it:
                    out.append(it.text())
        return " ".join(out)

    def _update_preview(self, event: dict) -> None:
        name = event.get("card_name")
        grpid = event.get("card_grpid")
        if not name:
            self._preview.clear()
            self._preview.setText("(no card)")
            return
        if getattr(self, "_preview_images", None) is None:
            from gui.widgets.card_image_cache import image_loader
            self._preview_images = image_loader(
                self, lambda: self._update_preview(self._preview_event))
        self._preview_event = event
        self._preview_images.reset()
        px = self._preview_images.pixmap(card_name=name, grpid=grpid)
        if px is not None:
            self._preview.setPixmap(
                px.scaledToHeight(176, Qt.TransformationMode.SmoothTransformation)
            )
        else:
            self._preview.setText(name)

    def _refresh_always_visible(self) -> None:
        if self._current_seq is None or self._model is None:
            return
        ev = self._model.event_for_row(self._model.row_for_seq(self._current_seq))
        if ev is not None:
            self._always_lbl.setText(
                vm.always_visible_value(ev, {"Stack": "stack_count"}.get(
                    self._always_combo.currentText(), self._always_combo.currentText().lower()))
            )

    def _render_board(self, *, force: bool = False) -> None:
        if self._model is None or self._current_seq is None:
            return
        if not force and self._current_seq == self._last_board_seq:
            return
        self._last_board_seq = self._current_seq
        ev = self._model.event_for_row(self._model.row_for_seq(self._current_seq))
        if ev is None:
            return
        from analysis.replay_events import replay_board_at
        events = (self._stream or {}).get("events") or []
        board = replay_board_at(events, self._current_seq)
        self._board_panel.render(
            board, ev, show_changes=self._show_board_changes.isChecked()
        )

    def _toggle_mark(self) -> None:
        seq = self._current_seq
        if (seq is None or self._model is None
                or self._model.row_for_seq(seq) is None):
            return  # only mark a currently-visible event
        if seq in self._marked_seqs:
            self._marked_seqs.discard(seq)
        else:
            self._marked_seqs.add(seq)
        self._persist_replay_notes()   # marks persist immediately
        self._refresh_mark_button()
        self._build_jump_menu()        # marked events appear in Jump-To

    def _refresh_mark_button(self) -> None:
        seq = self._current_seq
        visible = (seq is not None and self._model is not None
                   and self._model.row_for_seq(seq) is not None)
        self._mark_btn.setEnabled(visible and self._notes_enabled)
        marked = bool(visible and seq in self._marked_seqs)
        self._mark_btn.setText("★ Marked" if marked else "☆ Mark")
        self._mark_btn.setToolTip(
            f"Mark this event as important · {len(self._marked_seqs)} marked"
        )

    def _load_replay_notes(self) -> None:
        if not self._notes_enabled:
            self._notes.setReadOnly(True)
            self._notes.setPlaceholderText(
                "Notes aren't saved for MTGO replays yet (they are keyed to Arena match ids).")
            self._notes_save_btn.setEnabled(False)
            return
        from db.match_log import get_replay_notes
        data = get_replay_notes(self._arena_match_id)
        self._notes.setPlainText(data.get("text", ""))
        self._marked_seqs = set(data.get("marks", []))
        self._notes_loaded = True

    def _persist_replay_notes(self, *, flash: bool = False) -> None:
        # Never write before notes have loaded — otherwise the "Match not
        # found" / worker-error / close-before-load paths would clobber
        # previously-stored notes with empty defaults (silent data loss).
        if not self._notes_loaded:
            return
        from db.match_log import save_replay_notes
        ok = save_replay_notes(
            self._arena_match_id, self._notes.toPlainText(),
            sorted(self._marked_seqs),
        )
        if flash:
            self._notes_status.setText("Saved" if ok else "Not saved")

    def closeEvent(self, event) -> None:
        # Persist BEFORE WA_DeleteOnClose tears the widget down: read the text,
        # write the DB, THEN defer to the base class. Do not touch the widget
        # after super().closeEvent().
        try:
            self._persist_replay_notes()
        except Exception:
            pass
        super().closeEvent(event)

    def _build_jump_menu(self) -> None:
        menu = self._jump_btn.menu()
        menu.clear()
        meta = (self._stream or {}).get("match_meta") or {}
        for tgt in vm.jump_to_targets(meta, (self._stream or {}).get("events")):
            act = QAction(tgt["label"], self)
            act.triggered.connect(lambda _=False, s=tgt["seq"]: self._select_seq(s))
            menu.addAction(act)
        if self._marked_seqs and self._model is not None:
            menu.addSeparator()
            for s in sorted(self._marked_seqs):
                row = self._model.row_for_seq(s)
                ev = self._model.event_for_row(row) if row is not None else None
                label = (f"★ T{ev.get('turn_num')}: "
                         f"{vm.event_summary(ev, opp_name=self._opp_name)}"
                         if ev else f"★ seq {s}")
                act = QAction(label, self)
                act.triggered.connect(lambda _=False, ss=s: self._select_seq(ss))
                menu.addAction(act)

    def _build_review_markdown(self) -> str:
        return vm.replay_markdown(
            self._stream or {}, sorted(self._marked_seqs),
            self._notes.toPlainText(),
        )

    def _on_export_review(self) -> None:
        from PyQt6.QtWidgets import QFileDialog
        md = self._build_review_markdown()
        default = f"replay_review_{self._arena_match_id}.md"
        path, _ = QFileDialog.getSaveFileName(
            self, "Export replay review", default, "Markdown (*.md)"
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(md)
            self._meta_lbl.setText(f"Exported review → {path}")
        except OSError as e:
            self._meta_lbl.setText(f"Export failed: {e}")
