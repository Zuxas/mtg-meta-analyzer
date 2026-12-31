"""
Tab — Search
  Sub-tabs: Card Lookup | Deck Search | Head-to-Head
"""
import os
import re
import sqlite3
from PyQt6.QtWidgets import QCheckBox
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QLineEdit, QTabWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QTextBrowser, QTextEdit, QComboBox, QFrame, QSplitter,
    QDialog, QDialogButtonBox, QScrollArea, QGridLayout, QStackedWidget,
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap, QColor

from gui.worker_threads import DataLoadWorker
from gui.icons_util import btn_icon
import gui.theme as theme


# ---------------------------------------------------------------------------
# Card image helpers  (unchanged)
# ---------------------------------------------------------------------------

def _finish(placement, event: str) -> str:
    from analysis.finishes import finish_text
    return finish_text(placement, event)


def _card_image_cache_path(card_name: str) -> str:
    here = os.path.dirname(__file__)
    cache_dir = os.path.normpath(os.path.join(here, "..", "..", "data", "card_images"))
    os.makedirs(cache_dir, exist_ok=True)
    safe = card_name.replace("/", "_").replace(":", "_").replace("?", "_")
    return os.path.join(cache_dir, f"{safe}.jpg")


def _fetch_card_image(card_name: str) -> str | None:
    path = _card_image_cache_path(card_name)
    if os.path.exists(path):
        return path
    try:
        import requests
        from urllib.parse import quote
        r = requests.get(
            f"https://api.scryfall.com/cards/named?exact={quote(card_name)}",
            timeout=10,
            headers={"User-Agent": "MTGMetaAnalyzer/1.0"},
        )
        if r.status_code != 200:
            return None
        uris = r.json().get("image_uris", {})
        img_url = uris.get("normal") or uris.get("large") or uris.get("small")
        if not img_url:
            return None
        ir = requests.get(img_url, timeout=15)
        if ir.status_code == 200:
            with open(path, "wb") as f:
                f.write(ir.content)
            return path
    except Exception:
        pass
    return None


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _btn(text, style="primary", icon=None):
    """Local button factory. `icon` takes an icons_util semantic name; the
    helper returns a null QIcon when qtawesome is missing or the name is
    unknown, and Qt renders a bare button in that case -- so this stays
    optional and cannot fail."""
    w = QPushButton(btn_icon(icon), text) if icon else QPushButton(text)
    w.setStyleSheet(theme.btn_primary() if style == "primary" else theme.btn_secondary())
    return w


def _empty_html(title: str, hint: str = "") -> str:
    """Centered empty-state HTML matching theme.empty_state_label, so a label
    can be flipped between awaiting-input and no-results text."""
    return (
        f"<div style='color:{theme.TEXT_DIM}; text-align:center; line-height:1.6;'>"
        f"<div style='font-size:14px; color:{theme.TEXT}; margin-bottom:6px;'>{title}</div>"
        + (f"<div style='font-size:11px;'>{hint}</div>" if hint else "")
        + "</div>"
    )


def _set_empty(label, title: str, hint: str = "") -> None:
    label.setText(_empty_html(title, hint))


from gui.widgets.table_helpers import NumItem as _NumItem, DateItem as _DateItem, date_sort_key as _date_sort_key
from db.helpers import SQL_NORM_DATE, normalize_event_date


_DATE_KEY = SQL_NORM_DATE.format(col="e.date")   # ISO out (2026-09-21 date sweep)


def _deck_search_sql(fmt, query, max_placement, date_from, date_to, player_q,
                     card_names, any_card_names):
    """(sql, params) for the deck search. Module-level so the date bounds
    (ISO `YYYY-MM-DD`, straight from the inputs) are testable without Qt."""
    sql = f"""
        SELECT d.id AS deck_id, d.archetype, d.player, d.placement,
               e.id AS event_id, e.name AS event_name, e.date,
               e.url AS event_url,
               ({_DATE_KEY}) AS sort_date
        FROM decks d
        JOIN events e ON e.id = d.event_id
        WHERE lower(e.format) = lower(?)
    """
    params = [fmt]
    if query:
        sql += " AND lower(d.archetype) LIKE ?"
        params.append(f"%{query.lower()}%")
    if max_placement is not None:
        sql += " AND d.placement <= ?"
        params.append(max_placement)
    if date_from:
        sql += f" AND ({_DATE_KEY}) >= ?"
        params.append(date_from)
    if date_to:
        sql += f" AND ({_DATE_KEY}) <= ?"
        params.append(date_to)
    if player_q:
        sql += " AND lower(d.player) LIKE ?"
        params.append(f"%{player_q.lower()}%")
    # AND-semantics card filter: require a deck_cards row for
    # each requested card. One EXISTS subquery per card so all
    # names must be present on the same deck.
    for card in card_names:
        sql += (" AND EXISTS (SELECT 1 FROM deck_cards dc "
                "JOIN cards c ON c.id = dc.card_id "
                "WHERE dc.deck_id = d.id "
                "AND dc.is_sideboard = 0 "
                "AND lower(c.name) = lower(?))")
        params.append(card)
    # OR-semantics: a single EXISTS whose inner IN clause covers
    # all 'Any of' names, so the deck matches if it plays any.
    if any_card_names:
        any_ph = ",".join("lower(?)" for _ in any_card_names)
        sql += (f" AND EXISTS (SELECT 1 FROM deck_cards dc "
                f"JOIN cards c ON c.id = dc.card_id "
                f"WHERE dc.deck_id = d.id "
                f"AND dc.is_sideboard = 0 "
                f"AND lower(c.name) IN ({any_ph}))")
        params.extend(any_card_names)
    sql += f" ORDER BY sort_date DESC, d.placement ASC LIMIT {DECK_SEARCH_LIMIT}"
    return sql, params

_PLACEMENT_FILTERS = {
    "Any placement": None,
    "1st place":     1,
    "Top 4":         4,
    "Top 8":         8,
    "Top 16":        16,
}


# ---------------------------------------------------------------------------
# Deck detail dialog — shows exact registered 75 for one deck_id
# ---------------------------------------------------------------------------


def field_share_map(standings) -> dict:
    """{lower-case deck name: share of recent decklists} from meta standings rows."""
    return {str(r["archetype"]).strip().lower(): r.get("meta_share") or 0.0
            for r in (standings or []) if r.get("archetype")}


def current_field_rows(matchups, only_current: bool) -> list:
    """The My Deck vs Field rows to show: all of them, or only opponents with a
    share of the current field (a deck a ban removed has none)."""
    return [m for m in matchups if not only_current or m.get("field_share")]

DECK_SEARCH_LIMIT = 500


def deck_count_text(n: int, limit: int = DECK_SEARCH_LIMIT) -> str:
    """Result count for Deck Search; says so when the list was cut at the limit."""
    if n >= limit:
        return f"Newest {limit} results shown: there are more. Narrow the search to reach older lists."
    return f"{n} result{'s' if n != 1 else ''}"


class _DeckDetailDialog(QDialog):
    def __init__(self, deck_id: int, archetype: str, player: str,
                 placement, event: str, date: str, fmt: str,
                 parent=None, on_simulate=None):
        super().__init__(parent)
        self._deck_id   = deck_id
        self._archetype = archetype
        self._player    = player
        self._fmt       = fmt
        self._workers   = []
        self._on_simulate = on_simulate
        self._mainboard = {}
        self._sideboard = {}

        title = f"{archetype}  —  {player or 'Unknown'}  ({_finish(placement, event) or 'no placing'})"
        self.setWindowTitle(title)
        self.setMinimumSize(*theme.DIALOG_MD)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM)
        layout.setSpacing(theme.SPACE_SM)

        # Header
        hdr = QLabel(f"<b>{archetype}</b>  ·  {player or '—'}  ·  "
                     f"Finish: <b>{_finish(placement, event) or 'unknown'}</b>  ·  {event}  ·  {date}")
        hdr.setStyleSheet(f"color: {theme.ACCENT}; font-size: 11px;")
        hdr.setWordWrap(True)
        layout.addWidget(hdr)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"background: {theme.BORDER};")
        layout.addWidget(sep)

        # Deck list area: two columns (mainboard | sideboard)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._main_browser = QTextBrowser()
        self._main_browser.setFont(QFont("Consolas", 10))
        self._main_browser.setStyleSheet(
            f"background: {theme.PANEL}; border: 1px solid {theme.BORDER}; border-radius: 3px;"
        )
        splitter.addWidget(self._main_browser)

        self._side_browser = QTextBrowser()
        self._side_browser.setFont(QFont("Consolas", 10))
        self._side_browser.setStyleSheet(
            f"background: {theme.PANEL}; border: 1px solid {theme.BORDER}; border-radius: 3px;"
        )
        splitter.addWidget(self._side_browser)
        splitter.setSizes([420, 240])
        layout.addWidget(splitter, 1)

        # Buttons
        btn_row = QHBoxLayout()
        self._export_btn = QPushButton("Export")
        self._export_btn.setStyleSheet(theme.btn_secondary())
        self._export_btn.clicked.connect(self._export)
        btn_row.addWidget(self._export_btn)
        if on_simulate is not None:
            self._sim_btn = QPushButton("Simulate ▸")
            self._sim_btn.setStyleSheet(theme.btn_secondary())
            self._sim_btn.setToolTip("Send this decklist to META > SIMULATE.")
            self._sim_btn.clicked.connect(self._send_to_simulate)
            btn_row.addWidget(self._sim_btn)
        btn_row.addStretch()
        close_btn = QPushButton("Close")
        close_btn.setStyleSheet(theme.btn_secondary())
        close_btn.clicked.connect(self.accept)
        btn_row.addWidget(close_btn)
        layout.addLayout(btn_row)

        self._main_browser.setPlainText("Loading…")
        self._load()

    def _send_to_simulate(self):
        """Serialize the loaded 75 as plain text and hand off to SIMULATE."""
        if not self._mainboard and not self._sideboard:
            return
        lines = []
        for card, qty in sorted(self._mainboard.items()):
            lines.append(f"{qty} {card}")
        if self._sideboard:
            lines.append("")
            lines.append("Sideboard")
            for card, qty in sorted(self._sideboard.items()):
                lines.append(f"{qty} {card}")
        text = "\n".join(lines)
        source = f"{self._archetype} ({self._player or 'unknown'})"
        if self._on_simulate:
            try:
                self._on_simulate(text, source, format_hint=self._fmt)
            except Exception:
                pass
            self.accept()  # close dialog after dispatching

    def _load(self):
        deck_id = self._deck_id

        def _do():
            from db.database import get_combined_connection
            conn = get_combined_connection()
            try:
                rows = conn.execute("""
                    SELECT c.name, dc.quantity, dc.is_sideboard
                    FROM deck_cards dc
                    JOIN cards c ON c.id = dc.card_id
                    WHERE dc.deck_id = ?
                    ORDER BY dc.is_sideboard, c.name
                """, (deck_id,)).fetchall()
            finally:
                conn.close()
            main, side = {}, {}
            for r in rows:
                if r["is_sideboard"]:
                    side[r["name"]] = r["quantity"]
                else:
                    main[r["name"]] = r["quantity"]
            return {"main": main, "side": side}

        def _show(data):
            main = data["main"]
            side = data["side"]
            self._mainboard = main
            self._sideboard = side

            if not main and not side:
                self._main_browser.setPlainText("No card data stored for this deck.")
                return

            # Mainboard grouped by type heuristic (lands last, spells first)
            def _type_sort_key(name):
                return name  # alphabetical for now

            main_total = sum(main.values())
            side_total = sum(side.values())

            main_lines = [f"// Mainboard ({main_total} cards)"]
            for name in sorted(main.keys(), key=_type_sort_key):
                main_lines.append(f"{main[name]:2d}  {name}")

            self._main_browser.setPlainText("\n".join(main_lines))

            side_lines = [f"// Sideboard ({side_total} cards)"]
            if side:
                for name in sorted(side.keys()):
                    side_lines.append(f"{side[name]:2d}  {name}")
            else:
                side_lines.append("(none stored)")
            self._side_browser.setPlainText("\n".join(side_lines))

        w = DataLoadWorker(_do)
        w.result.connect(_show)
        w.error.connect(lambda e: self._main_browser.setPlainText(theme.friendly_error(e)))
        w.start()
        self._workers.append(w)

    def _export(self):
        if not hasattr(self, "_mainboard"):
            return
        from gui.widgets.deck_export import show_export_menu
        show_export_menu(
            self._export_btn,
            self._mainboard,
            self._sideboard,
            self._archetype,
            self._fmt,
        )


# ---------------------------------------------------------------------------
# Main Search Tab
# ---------------------------------------------------------------------------

def real_record_html(a: str, b: str, real) -> str:
    """The line a player wants first: matches played between the two decks.
    `real` = (win rate of a, matches, 'real' | 'mtgdecks') or None."""
    if not real:
        return (f'<p style="color:{theme.TEXT_DIM}">No match results filed under the names {a} and {b} '
                f'(match results sometimes use other names for a deck); the placings below are all there is.</p>')
    wr, n, src = real
    from analysis.wilson import wilson_bounds
    wins = round(wr * n)
    lo, hi = wilson_bounds(wins, n)
    where = ("tournament match results" if src == "real"
             else "the MTGDecks win-rate table (paper and online pooled)")
    color = theme.TEXT if lo <= 0.5 <= hi else (theme.WIN if wr > 0.5 else theme.LOSS)
    return (f'<p style="font-size:18px; color:{color}; margin:0 0 2px 0;"><b>{a}</b> won {wins} of {n} '
            f'matches against {b}: {wr:.0%}</p>'
            f'<p style="color:{theme.TEXT_DIM}; margin:0 0 12px 0;">Likely range {lo:.0%}-{hi:.0%}'
            + ("" if not (lo <= 0.5 <= hi) else ", which includes 50%: no clear favourite")
            + f'. From {where}, all dates on file, so results from before the last ban or set release are in it.</p><hr>')


class SearchTab(QWidget):
    def __init__(self, parent=None, on_simulate=None):
        """
        on_simulate: optional callable(deck_text: str, source_label: str).
        When provided, the DeckDetailDialog (opened by double-clicking a
        deck search result) shows a 'Simulate' button that dispatches the
        selected 75 to the SIMULATE tab.
        """
        super().__init__(parent)
        self._workers = []
        self._card_browser = None
        self._on_simulate = on_simulate
        self._build_ui()

    def cleanup(self):
        from gui.worker_utils import stop_worker
        for w in self._workers:
            stop_worker(w)
        self._workers.clear()
        if self._card_browser and hasattr(self._card_browser, "cleanup"):
            self._card_browser.cleanup()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG, theme.SPACE_LG)
        layout.setSpacing(theme.SPACE_MD)

        title = QLabel("Search")
        title.setStyleSheet(theme.h1_style())
        layout.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._build_card_browser_tab(), "Card Browser")
        tabs.addTab(self._build_deck_tab(),         "Deck Search")
        tabs.addTab(self._build_h2h_tab(),          "Head-to-Head")
        layout.addWidget(tabs)

    # ======================================================================
    # Card Browser  (replaced old Card Lookup — now full Scryfall-style)
    # ======================================================================

    def _build_card_browser_tab(self):
        from gui.tabs.card_browser import CardBrowserTab
        self._card_browser = CardBrowserTab()
        return self._card_browser

    # ======================================================================
    # Deck Search  (rewritten — filters + sortable + click opens exact deck)
    # ======================================================================

    def _build_deck_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM)
        v.setSpacing(6)

        # ── Row 1: query + format + placement ─────────────────────────
        row1 = QHBoxLayout()
        row1.setSpacing(6)

        row1.addWidget(QLabel("Archetype:"))
        self._deck_q = QLineEdit()
        self._deck_q.setPlaceholderText("e.g. Prowess")
        self._deck_q.returnPressed.connect(self._search_decks)
        row1.addWidget(self._deck_q, 2)

        row1.addWidget(QLabel("Format:"))
        self._deck_fmt = QComboBox()
        self._deck_fmt.addItems(["standard", "pioneer", "modern", "legacy"])
        self._deck_fmt.setFixedWidth(110)
        row1.addWidget(self._deck_fmt)

        row1.addWidget(QLabel("Placement:"))
        self._deck_placement = QComboBox()
        self._deck_placement.addItems(list(_PLACEMENT_FILTERS.keys()))
        self._deck_placement.setFixedWidth(140)
        row1.addWidget(self._deck_placement)

        v.addLayout(row1)

        # ── Row 2: date filter + search button ────────────────────────
        row2 = QHBoxLayout()
        row2.setSpacing(6)

        row2.addWidget(QLabel("From:"))
        self._deck_from = QLineEdit()
        self._deck_from.setPlaceholderText("YYYY-MM-DD")
        self._deck_from.setFixedWidth(116)
        row2.addWidget(self._deck_from)

        row2.addWidget(QLabel("To:"))
        self._deck_to = QLineEdit()
        self._deck_to.setPlaceholderText("YYYY-MM-DD")
        self._deck_to.setFixedWidth(116)
        row2.addWidget(self._deck_to)

        row2.addWidget(QLabel("Player:"))
        self._deck_player_q = QLineEdit()
        self._deck_player_q.setPlaceholderText("optional")
        self._deck_player_q.setFixedWidth(120)
        row2.addWidget(self._deck_player_q)

        row2.addWidget(QLabel("All of:"))
        self._deck_cards_q = QLineEdit()
        self._deck_cards_q.setPlaceholderText(
            "exact names, comma-separated — all must be in deck"
        )
        self._deck_cards_q.setToolTip(
            "Filter to decks whose mainboard contains ALL of these cards.\n"
            "Names are matched exactly — use Scryfall spelling. Example:\n"
            "  Ragavan, Nimble Pilferer, Wrenn and Six"
        )
        self._deck_cards_q.returnPressed.connect(self._search_decks)
        self._deck_cards_q.setMinimumWidth(180)
        row2.addWidget(self._deck_cards_q, 1)

        row2.addWidget(QLabel("Any of:"))
        self._deck_cards_any_q = QLineEdit()
        self._deck_cards_any_q.setPlaceholderText(
            "exact names, comma-separated — any one matches"
        )
        self._deck_cards_any_q.setToolTip(
            "Filter to decks whose mainboard contains AT LEAST ONE of "
            "these cards. Combine with 'All of:' to e.g. find control "
            "decks playing Force of Negation OR Spell Pierce."
        )
        self._deck_cards_any_q.returnPressed.connect(self._search_decks)
        self._deck_cards_any_q.setMinimumWidth(180)
        row2.addWidget(self._deck_cards_any_q, 1)

        btn = _btn("Search", icon="search")
        btn.clicked.connect(self._search_decks)
        row2.addWidget(btn)

        self._deck_status = QLabel("")
        self._deck_status.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        row2.addWidget(self._deck_status)
        row2.addStretch()
        v.addLayout(row2)

        # ── Results table ──────────────────────────────────────────────
        hint = QLabel("Click any row to open the exact registered decklist for that player.")
        hint.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
        v.addWidget(hint)

        self._deck_table = QTableWidget(0, 5)
        self._deck_table.setHorizontalHeaderLabels(
            ["Archetype", "Player", "Place", "Event", "Date"]
        )
        hh = self._deck_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for i in (1, 2, 4):
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self._deck_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._deck_table.setAlternatingRowColors(True)
        self._deck_table.verticalHeader().setVisible(False)
        self._deck_table.setSortingEnabled(True)
        self._deck_table.itemDoubleClicked.connect(self._on_deck_row_click)
        self._deck_table.itemClicked.connect(self._on_deck_row_click)

        self._deck_empty = theme.empty_state_label(
            "Search for decks",
            "Filter by archetype, card, player, placement or date, then Search."
        )
        self._deck_stack = QStackedWidget()
        self._deck_stack.addWidget(self._deck_table)   # 0 = results
        self._deck_stack.addWidget(self._deck_empty)   # 1 = awaiting-input / no-results
        self._deck_stack.setCurrentIndex(1)
        v.addWidget(self._deck_stack, 1)
        return w

    def showEvent(self, event):
        super().showEvent(event)
        if not getattr(self, "_seeded", False):     # open on the format's latest lists, not a blank page
            self._seeded = True
            from PyQt6.QtCore import QTimer
            QTimer.singleShot(200, self._seed_deck_search)

    def _seed_deck_search(self):
        try:
            if not self._deck_table.rowCount():
                self._search_decks()
        except Exception:       # never raise from a timer slot
            pass
        try:                    # My Deck vs Field opens on the deck the prep screens use
            if not self._vsf_arch.currentText().strip():
                from db.saved_decks import get_decks
                from gui.tabs.prep_checklist import default_deck
                d = default_deck(get_decks()) or {}
                arch, fmt = (d.get("archetype") or "").strip(), (d.get("format") or "").lower()
                if arch and self._vsf_fmt.findText(fmt) >= 0:
                    self._vsf_arch.setEditText(arch)
                    self._vsf_fmt.setCurrentText(fmt)
                    self._run_vs_field()
        except Exception:
            pass

    def _search_decks(self):
        query = self._deck_q.text().strip()
        fmt   = self._deck_fmt.currentText()

        placement_label = self._deck_placement.currentText()
        max_placement   = _PLACEMENT_FILTERS.get(placement_label)

        date_from = self._deck_from.text().strip()      # YYYY-MM-DD, compared as ISO
        date_to   = self._deck_to.text().strip()
        player_q  = self._deck_player_q.text().strip()
        card_names = [c.strip() for c in self._deck_cards_q.text().split(",")
                       if c.strip()]
        any_card_names = [c.strip() for c in self._deck_cards_any_q.text().split(",")
                           if c.strip()]

        self._deck_status.setText("Searching…")
        self._deck_table.setSortingEnabled(False)
        self._deck_table.setRowCount(0)

        def _do():
            from db.database import get_combined_connection
            sql, params = _deck_search_sql(fmt, query, max_placement, date_from, date_to,
                                           player_q, card_names, any_card_names)
            conn = get_combined_connection()
            try:
                rows = conn.execute(sql, params).fetchall()
            finally:
                conn.close()
            return [dict(r) for r in rows]

        def _show(rows):
            self._deck_table.setSortingEnabled(False)
            self._deck_table.setRowCount(0)      # refilling in place is slow
            self._deck_table.setRowCount(len(rows))
            for r, row in enumerate(rows):
                arch_item = QTableWidgetItem(row["archetype"] or "")
                # Store deck_id + format in UserRole for click handler
                arch_item.setData(Qt.ItemDataRole.UserRole, {
                    "deck_id":   row["deck_id"],
                    "archetype": row["archetype"] or "",
                    "player":    row["player"] or "",
                    "placement": row["placement"],
                    "event":     row["event_name"] or "",
                    "date":      row["date"] or "",
                    "fmt":       fmt,
                })
                self._deck_table.setItem(r, 0, arch_item)
                self._deck_table.setItem(r, 1, QTableWidgetItem(row["player"] or ""))

                finish = _finish(row["placement"], row["event_name"] or "")
                league = finish == "5-0"        # no placing: no medal colour
                place_item = _NumItem(finish if league else str(row["placement"] or ""))
                place_val  = 9999 if league else row["placement"] or 9999
                if place_val == 1:
                    place_item.setForeground(QColor(theme.HILITE))
                elif place_val <= 4:
                    place_item.setForeground(QColor(theme.WIN))
                elif place_val <= 8:
                    place_item.setForeground(QColor(theme.ACCENT))
                self._deck_table.setItem(r, 2, place_item)
                ev_item = QTableWidgetItem(row["event_name"] or "")
                ev_item.setForeground(QColor(theme.ACCENT))
                ev_item.setToolTip("Click to see all decks from this event")
                ev_item.setData(Qt.ItemDataRole.UserRole, {
                    "event_id": row.get("event_id"),
                    "event_name": row.get("event_name", ""),
                    "event_url": row.get("event_url", ""),
                })
                self._deck_table.setItem(r, 3, ev_item)
                raw_date = row["date"] or ""
                self._deck_table.setItem(r, 4, _DateItem(raw_date, _date_sort_key(raw_date)))

            self._deck_table.setSortingEnabled(True)
            self._deck_table.sortByColumn(4, Qt.SortOrder.DescendingOrder)
            if rows:
                self._deck_stack.setCurrentIndex(0)
            else:
                _set_empty(self._deck_empty, "No decks found",
                           "Try a broader archetype, wider dates, or fewer card filters.")
                self._deck_stack.setCurrentIndex(1)
            self._deck_status.setText(deck_count_text(len(rows)))

        w = DataLoadWorker(_do)
        w.result.connect(_show)
        w.error.connect(lambda e: (
            self._deck_status.setText(theme.friendly_error(e)),
        ))
        w.start()
        self._workers.append(w)

    def _on_deck_row_click(self, item):
        row = self._deck_table.currentRow()
        col = self._deck_table.currentColumn()

        # Event column click → show all decks from that event
        if col == 3:
            ev_item = self._deck_table.item(row, 3)
            if ev_item:
                ev_data = ev_item.data(Qt.ItemDataRole.UserRole)
                if isinstance(ev_data, dict) and ev_data.get("event_id"):
                    from gui.widgets.event_peers import EventPeersDialog
                    dlg = EventPeersDialog(
                        event_id=ev_data["event_id"],
                        event_name=ev_data.get("event_name", ""),
                        event_url=ev_data.get("event_url", ""),
                        parent=self,
                    )
                    dlg.exec()
                    return

        arch_item = self._deck_table.item(row, 0)
        if not arch_item:
            return
        meta = arch_item.data(Qt.ItemDataRole.UserRole)
        if not meta or not isinstance(meta, dict):
            return
        dlg = _DeckDetailDialog(
            deck_id   = meta["deck_id"],
            archetype = meta["archetype"],
            player    = meta["player"],
            placement = meta["placement"],
            event     = meta["event"],
            date      = meta["date"],
            fmt       = meta["fmt"],
            parent    = self,
            on_simulate = self._on_simulate,
        )
        dlg.exec()

    # ======================================================================
    # Head-to-Head  (rewritten — rich HTML + My Deck vs Field)
    # ======================================================================

    def _h2h_fill_names(self, fmt: str):
        try:
            from PyQt6.QtCore import Qt as _Qt
            from PyQt6.QtWidgets import QCompleter
            from analysis.win_rates import get_meta_standings
            from datetime import datetime, timedelta
            names = [r["archetype"] for r in get_meta_standings(        # recent window: fast, and current names
                fmt, top=150, min_appearances=2, since=datetime.now() - timedelta(days=120))]
        except Exception:
            names = []
        try:
            for edit, example in ((self._h2h_a, names[0] if names else "Boros Energy"),
                                  (self._h2h_b, names[1] if len(names) > 1 else "Azorius Control")):
                edit.setPlaceholderText(f"e.g. {example}")
                if names:
                    comp = QCompleter(names, edit)
                    comp.setCaseSensitivity(_Qt.CaseSensitivity.CaseInsensitive)
                    comp.setFilterMode(_Qt.MatchFlag.MatchContains)
                    edit.setCompleter(comp)
            # first fill: show the format's two most played decks against each other
            if (len(names) > 1 and not getattr(self, "_h2h_seeded", False)
                    and not self._h2h_a.text() and not self._h2h_b.text()):
                self._h2h_seeded = True
                self._h2h_a.setText(names[0])
                self._h2h_b.setText(names[1])
                self._run_h2h()
        except RuntimeError:        # the tab was closed before the deferred call ran
            pass

    def _build_h2h_tab(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)

        inner = QTabWidget()
        inner.addTab(self._build_avsa_pane(),  "Archetype vs Archetype")
        inner.addTab(self._build_vsfield_pane(), "My Deck vs Field")
        v.addWidget(inner)
        return w

    # ------------------------------------------------------------------
    # Archetype vs Archetype pane
    # ------------------------------------------------------------------

    def _build_avsa_pane(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM)
        v.setSpacing(theme.SPACE_SM)

        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_SM)

        row.addWidget(QLabel("Deck A:"))
        self._h2h_a = QLineEdit()
        self._h2h_a.setPlaceholderText("e.g. Boros Energy")
        self._h2h_a.returnPressed.connect(self._run_h2h)
        row.addWidget(self._h2h_a, 1)

        row.addWidget(QLabel("vs"))

        row.addWidget(QLabel("Deck B:"))
        self._h2h_b = QLineEdit()
        self._h2h_b.setPlaceholderText("e.g. Azorius Control")
        self._h2h_b.returnPressed.connect(self._run_h2h)
        row.addWidget(self._h2h_b, 1)

        self._h2h_fmt = QComboBox()
        self._h2h_fmt.addItems(["standard", "pioneer", "modern", "legacy"])
        self._h2h_fmt.setFixedWidth(110)
        row.addWidget(self._h2h_fmt)
        # Names had to be typed exactly, with Modern examples shown for Standard:
        # complete from the chosen format's own decks and use its top two as examples.
        self._h2h_fmt.currentTextChanged.connect(self._h2h_fill_names)
        from PyQt6.QtCore import QTimer                      # after startup, not during it
        QTimer.singleShot(2500, lambda: self._h2h_fill_names(self._h2h_fmt.currentText()))

        self._h2h_tf = QComboBox()
        for label, _ in theme.TIMEFRAME_OPTIONS:
            self._h2h_tf.addItem(label)
        self._h2h_tf.setCurrentText(theme.TIMEFRAME_DEFAULT)
        self._h2h_tf.setFixedWidth(100)
        row.addWidget(self._h2h_tf)

        btn = _btn("Compare", icon="analyze")
        btn.clicked.connect(self._run_h2h)
        row.addWidget(btn)
        v.addLayout(row)

        self._h2h_result = QTextBrowser()
        self._h2h_result.setFont(QFont("Consolas", 10))
        self._h2h_result.setOpenExternalLinks(True)
        self._h2h_empty = theme.empty_state_label(
            "Head-to-head matchup",
            "Enter two archetypes and press Compare for their shared-event "
            "record, matchup estimate and event-by-event history."
        )
        self._h2h_stack = QStackedWidget()
        self._h2h_stack.addWidget(self._h2h_result)   # 0 = result
        self._h2h_stack.addWidget(self._h2h_empty)    # 1 = awaiting-input
        self._h2h_stack.setCurrentIndex(1)
        v.addWidget(self._h2h_stack, 1)
        return w

    def _run_h2h(self):
        from datetime import datetime, timedelta
        a     = self._h2h_a.text().strip()
        b     = self._h2h_b.text().strip()
        fmt   = self._h2h_fmt.currentText()
        weeks = theme.TIMEFRAME_OPTIONS[self._h2h_tf.currentIndex()][1]
        since = (datetime.now() - timedelta(weeks=weeks)) if weeks is not None else None
        if not a or not b:
            self._h2h_result.setPlainText("Enter both archetype names.")
            self._h2h_stack.setCurrentIndex(0)
            return
        self._h2h_result.setPlainText("Loading…")
        self._h2h_stack.setCurrentIndex(0)

        def _do():
            from analysis.win_rates import get_head_to_head, get_meta_standings
            h2h       = get_head_to_head(a, b, format_name=fmt, since=since)
            # Also fetch meta standings for context / fallback
            standings = get_meta_standings(fmt, top=60, since=since)
            wr_map = {s["archetype"].lower(): s["est_match_winpct"] for s in standings}
            real = None
            try:        # matches actually played between the two, all results on file
                from gui.tabs.prep_checklist import matchup_table, matchup_vs, matchup_src
                table = matchup_table(fmt)
                wr, n = matchup_vs(table, a, b)
                if wr is not None and n:
                    real = (wr, n, matchup_src(table, a, b))
            except Exception:
                pass
            return {"h2h": h2h, "wr_map": wr_map, "real": real}

        def _show(data):
            self._h2h_result.setHtml(
                real_record_html(a, b, data.get("real"))
                + _format_h2h_html(a, b, fmt, data["h2h"], data["wr_map"])
            )

        w = DataLoadWorker(_do)
        w.result.connect(_show)
        w.error.connect(lambda e: self._h2h_result.setPlainText(theme.friendly_error(e)))
        w.start()
        self._workers.append(w)

    # ------------------------------------------------------------------
    # My Deck vs Field pane
    # ------------------------------------------------------------------

    def _build_vsfield_pane(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM, theme.SPACE_SM)
        v.setSpacing(theme.SPACE_SM)

        row = QHBoxLayout()
        row.setSpacing(theme.SPACE_SM)

        row.addWidget(QLabel("My archetype:"))
        self._vsf_arch = QComboBox()
        self._vsf_arch.setEditable(True)
        self._vsf_arch.lineEdit().setPlaceholderText("e.g. Boros Energy")
        row.addWidget(self._vsf_arch, 1)

        row.addWidget(QLabel("Format:"))
        self._vsf_fmt = QComboBox()
        self._vsf_fmt.addItems(["standard", "pioneer", "modern", "legacy"])
        self._vsf_fmt.setFixedWidth(110)
        self._vsf_fmt.currentTextChanged.connect(self._vsf_fmt_changed)
        row.addWidget(self._vsf_fmt)

        btn = _btn("Show Matchups", icon="field")
        btn.clicked.connect(self._run_vs_field)
        row.addWidget(btn)

        # Every deck that ever shared events is on file, including ones a ban has
        # since removed (Broodscale Combo was third by matches a month after its ban).
        self._vsf_current = QCheckBox("Current field only")
        self._vsf_current.setChecked(True)
        self._vsf_current.setToolTip(
            "Show only opponents with decklists posted in the last 4 weeks.\n"
            "Untick to see every deck this archetype has ever met.")
        self._vsf_current.toggled.connect(lambda *_: self._vsf_apply_filter())
        row.addWidget(self._vsf_current)

        self._vsf_status = QLabel("")
        self._vsf_status.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        v.addLayout(row)
        # On its own wrapping line: beside the buttons one long sentence made the whole
        # app at least 2031 px wide.
        self._vsf_status.setWordWrap(True)
        v.addWidget(self._vsf_status)

        # Paste decklist for auto-detect
        hint = QLabel(
            "Optionally paste your decklist below for archetype auto-detection:"
        )
        hint.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 10px;")
        v.addWidget(hint)

        dl_row = QHBoxLayout()
        self._vsf_decklist = QTextEdit()
        self._vsf_decklist.setPlaceholderText(
            "4 Emberholt Charger\n2 Manifold Mouse\n..."
        )
        self._vsf_decklist.setMaximumHeight(100)
        self._vsf_decklist.setFont(QFont("Consolas", 9))
        dl_row.addWidget(self._vsf_decklist, 1)

        detect_btn = _btn("Detect", style="secondary", icon="search")
        detect_btn.setToolTip("Detect archetype from pasted decklist")
        detect_btn.setFixedWidth(96)      # 70 cut the label to "Dete"
        detect_btn.clicked.connect(self._detect_archetype)
        dl_row.addWidget(detect_btn)
        v.addLayout(dl_row)

        # Matchup table
        from gui.widgets.table_helpers import keep_colors
        self._vsf_table = keep_colors(QTableWidget(0, 9))
        self._vsf_table.setHorizontalHeaderLabels(
            ["Opponent Archetype", "Placed Higher", "Verdict", "Placings sample", "Shared Events",
             "Match WR", "Matches", "In field", "Since ban"]
        )
        hh = self._vsf_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in range(1, 9):
            hh.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        # matches actually played come first on screen; the placings columns follow
        hh.moveSection(5, 1)
        hh.moveSection(6, 2)
        # "Reads As" (Favored / Unfavored from placings) contradicted the match win rate
        # beside it on a third of the rows (Amulet Titan: 58% of 161 matches, "Unfavored").
        # Since 2026-12-29 the column carries a verdict from MATCHES played
        # (matchup_verdict) and sits right after Matches.
        hh.moveSection(hh.visualIndex(2), 3)
        hh.moveSection(hh.visualIndex(7), 1)        # "In field" right after the name
        self._vsf_table.horizontalHeaderItem(7).setToolTip(
            "This deck's share of decklists posted in the last 4 weeks.\n"
            "Blank = not in the current field (it may have been banned out).")
        hh.moveSection(hh.visualIndex(8), 2)        # "Since ban" after "In field"
        self._vsf_table.horizontalHeaderItem(8).setToolTip(
            "How this deck's share of posted decklists moved across the format's newest ban:\n"
            "share since the ban minus share in the 28 days before it, in points.\n"
            "'new' = lists only since the ban. Blank = no ban in the last 90 days.")
        hh.sortIndicatorChanged.connect(lambda *_: self._vsf_apply_filter())
        self._vsf_table.horizontalHeaderItem(3).setToolTip(
            "How many shared events stand behind the Placed Higher number (high / medium / low).\n"
            "It says nothing about the Verdict, which comes from matches played.")
        self._vsf_table.horizontalHeaderItem(2).setToolTip(
            "From matches played: Favored / Unfavored when the range around the match\n"
            "win rate clears 50%; Close when it is established as near even; Even or\n"
            "ahead / No clear disadvantage when the range includes 50% and leans that way; Too few\n"
            "matches under 20; Unclear for a wide range around 50%; No data with no matches.")
        self._vsf_table.horizontalHeaderItem(5).setToolTip(
            "Your archetype's win rate in matches actually played against this deck\n"
            "(tournament results, or the MTGDecks table where there are none). All dates on file.")
        self._vsf_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._vsf_table.setAlternatingRowColors(True)
        self._vsf_table.verticalHeader().setVisible(False)
        self._vsf_table.setSortingEnabled(True)

        self._vsf_empty = theme.empty_state_label(
            "Your deck vs the field",
            "Pick your archetype (or paste a decklist and Detect), then Show Matchups."
        )
        self._vsf_stack = QStackedWidget()
        self._vsf_stack.addWidget(self._vsf_table)   # 0 = results
        self._vsf_stack.addWidget(self._vsf_empty)   # 1 = awaiting-input / no-results
        self._vsf_stack.setCurrentIndex(1)
        v.addWidget(self._vsf_stack, 1)

        # Populate arch combo on load
        self._vsf_fmt_changed("standard")
        return w

    def _vsf_fmt_changed(self, fmt):
        current = self._vsf_arch.currentText()
        def _do():
            from analysis.win_rates import recent_meta_standings
            return [s["archetype"] for s in recent_meta_standings(fmt, top=30)]
        def _done(archs):
            self._vsf_arch.blockSignals(True)
            self._vsf_arch.clear()
            self._vsf_arch.addItems(archs or [])
            self._vsf_arch.setCurrentText(current)
            self._vsf_arch.blockSignals(False)
        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(lambda _: None)
        w.start()
        self._workers.append(w)

    def _detect_archetype(self):
        decklist = self._vsf_decklist.toPlainText().strip()
        if not decklist:
            self._vsf_status.setText("Paste a decklist first.")
            return
        fmt = self._vsf_fmt.currentText()
        self._vsf_status.setText("Detecting…")

        def _do():
            # Parse card names from decklist
            input_cards = set()
            for line in decklist.splitlines():
                line = line.strip()
                m = re.match(r'^\d+\s+(.+)$', line)
                if m:
                    input_cards.add(m.group(1).strip().lower())
            if not input_cards:
                return ""

            from db.database import get_combined_connection
            conn = get_combined_connection()
            try:
                archs = conn.execute("""
                    SELECT d.archetype, COUNT(*) as cnt
                    FROM decks d JOIN events e ON e.id = d.event_id
                    WHERE lower(e.format) = lower(?) AND d.archetype != ''
                    GROUP BY d.archetype HAVING cnt >= 5
                    ORDER BY cnt DESC LIMIT 30
                """, [fmt]).fetchall()

                best_arch, best_score = "", 0.0
                for arch_row in archs:
                    arch = arch_row["archetype"]
                    cards = conn.execute("""
                        SELECT c.name, COUNT(*) as freq
                        FROM deck_cards dc
                        JOIN cards c ON c.id = dc.card_id
                        JOIN decks d ON d.id = dc.deck_id
                        JOIN events e ON e.id = d.event_id
                        WHERE lower(d.archetype) LIKE lower(?)
                          AND lower(e.format) = lower(?)
                          AND dc.is_sideboard = 0
                        GROUP BY c.name HAVING freq >= 2
                    """, [f"%{arch}%", fmt]).fetchall()

                    arch_cards = {r["name"].lower() for r in cards}
                    if not arch_cards:
                        continue
                    overlap = len(input_cards & arch_cards)
                    score = overlap / len(arch_cards)
                    if score > best_score:
                        best_score = score
                        best_arch = arch
            finally:
                conn.close()

            return best_arch if best_score > 0.25 else ""

        def _done(detected):
            if detected:
                self._vsf_arch.setCurrentText(detected)
                self._vsf_status.setText(f"Detected: {detected}")
            else:
                self._vsf_status.setText("Could not detect archetype — enter manually.")

        dw = DataLoadWorker(_do)
        dw.result.connect(_done)
        dw.error.connect(lambda e: self._vsf_status.setText(theme.friendly_error(e)))
        dw.start()
        self._workers.append(dw)

    def _vsf_apply_filter(self):
        """Hide opponents that are not in the current field (when ticked) and
        write the status line for the rows left. Re-run after every sort: hidden
        flags belong to row positions, not to the items that move between them."""
        matchups = getattr(self, "_vsf_matchups", None)
        if matchups is None:
            return
        only = self._vsf_current.isChecked()
        tbl = self._vsf_table
        for r in range(tbl.rowCount()):
            it = tbl.item(r, 7)
            tbl.setRowHidden(r, bool(only and not (it and it.text())))
        # "Placings sample" read "high" on every row shown: a column that never varies is noise
        confs = [tbl.item(r, 3).text() for r in range(tbl.rowCount())
                 if not tbl.isRowHidden(r) and tbl.item(r, 3)]
        tbl.setColumnHidden(3, len(confs) > 1 and len(set(confs)) == 1)
        shown = current_field_rows(matchups, only)
        from analysis.tournament import matchup_verdict
        v = [matchup_verdict(m["match_wr"], int(m.get("match_n") or 0))
             for m in shown if m.get("match_wr") is not None]
        hidden = len(matchups) - len(shown)
        ev = matchups[0].get("ban_ev") if matchups else None
        old = (f" -- pre-ban results: {ev['since']:,} of {ev['total']:,} matches are since the {ev['date']} ban"
               if ev else "")
        self._vsf_status.setText(
            f"{len(shown)} opponents" + (" in the current field" if only else "")
            + f", by matches played: {v.count('Favored')} favored, "
            f"{v.count('Unfavored')} unfavored, {v.count('Close')} close{old}"
            + (f"   |   {hidden} not played in the last 4 weeks are hidden" if hidden else "")
            + "   |   Placed Higher = placings, not matches"
        )

    def _run_vs_field(self):
        archetype = self._vsf_arch.currentText().strip()
        fmt       = self._vsf_fmt.currentText()
        if not archetype:
            self._vsf_status.setText("Enter your archetype.")
            return
        self._vsf_status.setText("Loading matchups…")
        self._vsf_table.setSortingEnabled(False)
        self._vsf_table.setRowCount(0)

        def _do():
            from analysis.win_rates import get_archetype_matchups
            # 1 shared event gave 300 rows of "100% Favored": ask for at least 3
            rows = get_archetype_matchups(archetype, format_name=fmt, min_shared_events=3)
            try:        # matches actually played, the same pooled table the Prep Checklist uses
                from gui.tabs.prep_checklist import matchup_table, matchup_vs
                table = matchup_table(fmt)
                for m in rows:
                    m["match_wr"], m["match_n"] = matchup_vs(table, archetype, m["opponent"])
            except Exception:
                pass
            try:        # which of these decks is still being played
                from analysis.win_rates import recent_meta_standings
                share = field_share_map(recent_meta_standings(fmt, top=80))
                for m in rows:
                    m["field_share"] = share.get(str(m["opponent"]).strip().lower())
            except Exception:
                pass
            try:        # which of them rose, fell or appeared since the newest ban
                from analysis.tournament import ban_share_shift
                shift = ban_share_shift(fmt)
                for m in rows:
                    m["ban_shift"] = shift.get(str(m["opponent"]).strip().lower())
            except Exception:
                pass
            try:        # are these numbers mostly the format as it was before the ban
                from analysis.tournament import ban_evidence, mostly_pre_ban
                ev = ban_evidence(archetype, fmt)
                for m in rows:
                    m["ban_ev"] = ev if mostly_pre_ban(ev) else None
            except Exception:
                pass
            return rows

        def _show(matchups):
            self._vsf_table.setSortingEnabled(False)
            self._vsf_table.setRowCount(len(matchups))

            for r, m in enumerate(matchups):
                wr   = m["win_rate"]
                conf = m["confidence"]
                se   = m["shared_events"]

                opp_item = QTableWidgetItem(m["opponent"])
                self._vsf_table.setItem(r, 0, opp_item)

                wr_item = _NumItem(f"{wr*100:.0f}%")
                wr_item.setForeground(QColor(theme.TEXT_DIM))     # placings: context, not the verdict
                self._vsf_table.setItem(r, 1, wr_item)

                from analysis.tournament import matchup_verdict
                _mn = int(m.get("match_n") or 0)
                fav_text = matchup_verdict(m.get("match_wr") or 0.5, _mn if m.get("match_wr") is not None else 0)
                shown_text = fav_text
                from analysis.tournament import HISTORY_VERDICTS
                if m.get("ban_ev") and fav_text in HISTORY_VERDICTS:
                    shown_text = "Historically " + fav_text.lower()     # same words as the Event Optimizer
                fav_item = QTableWidgetItem(shown_text)
                fav_item.setForeground(QColor(
                    theme.TEXT_DIM if m.get("ban_ev") else      # pre-ban history: no green / red
                    {"Favored": theme.WIN, "Unfavored": theme.LOSS, "Close": theme.TEXT}.get(fav_text, theme.TEXT_DIM)))
                self._vsf_table.setItem(r, 2, fav_item)

                conf_colors = {"high": theme.WIN, "medium": theme.HILITE, "low": theme.WARN, "none": theme.TEXT_DIM}
                conf_item = QTableWidgetItem(conf)
                conf_item.setForeground(QColor(conf_colors.get(conf, theme.TEXT)))
                self._vsf_table.setItem(r, 3, conf_item)

                self._vsf_table.setItem(r, 4, _NumItem(str(se)))
                mwr, mn = m.get("match_wr"), int(m.get("match_n") or 0)
                mw_item = _NumItem(f"{mwr*100:.0f}%" if mwr is not None and mn else "\u2014")
                from analysis.tournament import matchup_edge
                edge = matchup_edge(mwr, mn) if mwr is not None else ""
                if edge:
                    if not m.get("ban_ev"):
                        mw_item.setForeground(QColor(theme.WIN if edge == "ahead" else theme.LOSS))
                elif mn >= 20:
                    mw_item.setToolTip("The range around this number includes 50%: close.")
                elif mn:
                    mw_item.setForeground(QColor(theme.TEXT_DIM))
                    mw_item.setToolTip(f"Only {mn} matches: too few to lean on.")
                self._vsf_table.setItem(r, 5, mw_item)
                self._vsf_table.setItem(r, 6, _NumItem(str(mn)))
                fs = m.get("field_share")
                self._vsf_table.setItem(r, 7, _NumItem(f"{fs*100:.1f}%" if fs else ""))
                sh = m.get("ban_shift")
                sh_item = _NumItem("" if sh is None else ("new" if sh == "new" else f"{sh:+.1f}"))
                sh_item.setForeground(QColor(
                    theme.ACCENT if sh == "new" or (isinstance(sh, (int, float)) and abs(sh) >= 2.0)
                    else theme.TEXT_DIM))
                self._vsf_table.setItem(r, 8, sh_item)

            self._vsf_matchups = matchups
            self._vsf_table.setSortingEnabled(True)
            self._vsf_table.sortByColumn(6, Qt.SortOrder.DescendingOrder)     # most matches played first
            if matchups:
                self._vsf_stack.setCurrentIndex(0)
            else:
                _set_empty(self._vsf_empty, "No matchup data",
                           "No opponent shared 3 or more events with this archetype. "
                           "Try another format or a more common deck.")
                self._vsf_stack.setCurrentIndex(1)
            self._vsf_apply_filter()

        dw = DataLoadWorker(_do)
        dw.result.connect(_show)
        dw.error.connect(lambda e: self._vsf_status.setText(theme.friendly_error(e)))
        dw.start()
        self._workers.append(dw)


# ---------------------------------------------------------------------------
# H2H HTML formatter
# ---------------------------------------------------------------------------

def _format_h2h_html(a: str, b: str, fmt: str, data: dict, wr_map: dict) -> str:
    P = theme.PANEL
    T = theme.TEXT
    AC = theme.ACCENT
    DIM = theme.TEXT_DIM

    if not data or data.get("shared_events", 0) == 0:
        # Fallback: estimate from meta standings
        def _find_wr(name):
            nl = name.lower()
            if nl in wr_map:
                return wr_map[nl]
            for k, v in wr_map.items():
                if nl in k or k in nl:
                    return v
            return None

        wr_a = _find_wr(a)
        wr_b = _find_wr(b)

        lines = [
            f'<h3 style="color:{AC};">No Direct H2H Data Found</h3>',
            f'<p style="color:{DIM};">No shared events found for <b>{a}</b> vs <b>{b}</b> in {fmt.upper()}.</p>',
        ]
        if wr_a and wr_b:
            est = wr_a / (wr_a + wr_b)
            fav = a if est >= 0.5 else b
            lines.append(
                f'<p><b>Estimated matchup from meta data:</b></p>'
                f'<p style="font-size: 14px;">'
                f'<b>{a}</b>: {est*100:.1f}%  vs  <b>{b}</b>: {(1-est)*100:.1f}%</p>'
                f'<p style="color:{DIM};">'
                f'Based on estimated match win % ({a}: {wr_a*100:.1f}%, {b}: {wr_b*100:.1f}%). '
                f'<b>{fav}</b> is favored based on meta performance.</p>'
                f'<p style="color:#f58231; font-size: 10px;">'
                f'Note: This is an Elo-style estimate from placement data, not actual match results.</p>'
            )
        else:
            lines.append(
                f'<p style="color:{DIM};">Could not find meta data for one or both archetypes. '
                f'Check spelling or try a different format.</p>'
            )
        return f'<div style="color:{T}; font-family: Consolas; font-size: 11px; line-height: 1.5;">' + \
               "\n".join(lines) + "</div>"

    a_wins   = data["a_wins"]
    b_wins   = data["b_wins"]
    ties     = data["ties"]
    total    = data["shared_events"]
    a_wr     = data["a_win_rate"]
    b_wr     = data["b_win_rate"]
    conf     = data.get("confidence", "low")
    matchups = data.get("matchups", [])
    note     = data.get("note", "")

    fav_color = theme.WIN if a_wr > b_wr else (theme.LOSS if a_wr < b_wr else theme.HILITE)
    conf_color = {"high": theme.WIN, "medium": theme.HILITE, "low": theme.WARN, "none": theme.TEXT_DIM}.get(conf, DIM)

    lines = [
        f'<h3 style="color:{AC}; margin:0 0 8px 0;">{a}  vs  {b}  ({fmt.upper()})</h3>',
        '<table style="border-collapse: collapse; margin-bottom: 12px;">',
        f'<tr><td style="padding-right:24px; font-size: 18px; color:{fav_color};">'
        f'<b>{a}</b> finished higher in {a_wins} of {total} shared events</td>',
        f'<td style="color:{conf_color}; font-size: 11px;">Placings, not matches played against each other. Confidence: {conf}</td></tr>',
        '</table>',
    ]

    # Avg placement comparison
    a_avg = data.get("a_avg_placement")
    b_avg = data.get("b_avg_placement")
    if a_avg and b_avg:
        lines.append(
            f'<p style="color:{DIM}; font-size: 10px;">Avg placement when both appeared: '
            f'{a} → {a_avg:.1f}  |  {b} → {b_avg:.1f}</p>'
        )

    # Trend: last 90 days vs all-time
    if matchups:
        from datetime import datetime, timedelta
        cutoff_str = (datetime.now() - timedelta(days=90)).strftime("%Y-%m-%d")
        recent = [m for m in matchups
                  if (normalize_event_date(m.get("date", "")) or "") >= cutoff_str]
        if recent and len(recent) < total:
            a_key = f"{a}_place"
            b_key = f"{b}_place"
            r_a_wins = sum(1 for m in recent if m.get(a_key, 999) < m.get(b_key, 999))
            r_total  = len(recent)
            r_wr     = r_a_wins / r_total if r_total else 0
            trend_color = theme.WIN if abs(r_wr - a_wr) < 0.05 else theme.WARN
            lines.append(
                f'<p style="color:{trend_color}; font-size: 10px;">'
                f'Last 90 days ({r_total} events): {a} wins {r_a_wins}/{r_total} '
                f'({r_wr*100:.0f}%)  '
                f'{"— trending same" if abs(r_wr - a_wr) < 0.05 else "— trend shifted"}'
                f'</p>'
            )

    # Event-by-event table
    if matchups:
        lines.append(f'<h4 style="color:{AC}; margin: 10px 0 4px 0;">Shared Events ({len(matchups)})</h4>')
        lines.append(
            '<table style="border-collapse: collapse; width: 100%; font-size: 10px;">'
            f'<tr style="color:{DIM};">'
            '<th style="text-align:left; padding-right:12px;">Event</th>'
            '<th style="text-align:left; padding-right:12px;">Date</th>'
            f'<th style="padding-right:12px;">{a[:20]} Place</th>'
            f'<th style="padding-right:12px;">{b[:20]} Place</th>'
            '<th style="text-align:left;">Result</th>'
            '</tr>'
        )
        a_key = f"{a}_place"
        b_key = f"{b}_place"
        for m in matchups[:50]:
            result = m.get("result", "")
            rc = theme.WIN if a in result else (theme.LOSS if b in result else DIM)
            lines.append(
                f'<tr>'
                f'<td style="padding-right:12px;">{m.get("event","")[:35]}</td>'
                f'<td style="padding-right:12px; color:{DIM};">{m.get("date","")}</td>'
                f'<td style="text-align:center; padding-right:12px;">{m.get(a_key,"—")}</td>'
                f'<td style="text-align:center; padding-right:12px;">{m.get(b_key,"—")}</td>'
                f'<td style="color:{rc};">{result}</td>'
                f'</tr>'
            )
        lines.append('</table>')

    if note:
        lines.append(f'<p style="color:{DIM}; font-size: 10px; margin-top: 8px;">{note}</p>')

    return (
        f'<div style="color:{T}; font-family: Consolas; font-size: 11px; line-height: 1.5;">'
        + "\n".join(lines)
        + "</div>"
    )
