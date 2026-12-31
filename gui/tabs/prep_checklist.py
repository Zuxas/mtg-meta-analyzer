"""
Sub-tab — Pre-Event Prep Checklist

Picks up one of your saved decks and shows an at-a-glance readiness
grid: for each top-N meta archetype, do I have an SB plan, what's my
real-match WR, what's my personal WR, am I ready for the matchup?

Green = ready (SB plan exists + positive WR); amber = plan exists but
bad matchup; red = no plan + relevant matchup (high meta share).
"""
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QSplitter, QTextBrowser,
)
from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont

import gui.theme as theme
from gui.worker_threads import DataLoadWorker


def matchup_table(fmt: str) -> dict:
    """{deck: {opponent: {"winrate", "matches"}}} with lower-case canonical names:
    real results where there are any, the scraped MTGDecks table elsewhere."""
    from analysis.archetypes import normalize as norm_arch
    from analysis.win_rates import get_real_matchup_winrates
    from analysis.tournament import REAL_MIN_MATCHES
    from gui.tabs.heatmap_tab import pool_real_matchups
    from db.matchup_queries import get_matchup_matrix

    def _low(m, src):
        return {norm_arch(a).lower(): {norm_arch(b).lower(): dict(v, src=src) for b, v in o.items()}
                for a, o in m.items()}
    table = _low(get_matchup_matrix(fmt), "mtgdecks")
    for a, o in _low(pool_real_matchups(
            get_real_matchup_winrates(fmt, min_matches=REAL_MIN_MATCHES), norm_arch), "real").items():
        table.setdefault(a, {}).update(o)
    return table


def matchup_src(table: dict, mine: str, opp: str):
    """'real' (tournament match results) or 'mtgdecks' (scraped table), None if no number."""
    from analysis.archetypes import normalize as norm_arch
    a, b = norm_arch(mine or "").lower(), norm_arch(opp or "").lower()
    e = table.get(a, {}).get(b) or table.get(b, {}).get(a)
    return e.get("src") if e else None


def matchup_vs(table: dict, mine: str, opp: str) -> tuple:
    """(win rate or None, matches) for `mine` against `opp`, either way round."""
    from analysis.archetypes import normalize as norm_arch
    a, b = norm_arch(mine or "").lower(), norm_arch(opp or "").lower()
    if b in table.get(a, {}):
        e = table[a][b]
        return e["winrate"], e.get("matches") or 0
    if a in table.get(b, {}):
        e = table[b][a]
        return 1.0 - e["winrate"], e.get("matches") or 0
    return None, 0


PSEUDO_FORMATS = ("standard", "modern", "pioneer", "legacy", "pauper")


def saved_deck_index(decks, archetype: str, fmt: str):
    """Index of the first saved deck of this archetype and format (names normalised), or None."""
    from analysis.archetypes import normalize
    key = lambda s: (normalize(s or "") or "").strip().lower()
    want, f = key(archetype), (fmt or "").strip().lower()
    if not want:
        return None
    return next((i for i, d in enumerate(decks or [])
                 if key(d.get("archetype")) == want and (d.get("format") or "").strip().lower() == f), None)


def pseudo_deck(archetype: str, fmt: str):
    """A stand-in for a saved deck: archetype and format only, no id, no cards. The
    checklist needs nothing else for the field, the results and the practice cards;
    plans, sideboard use and plan checks are simply absent. None for an empty name."""
    from analysis.archetypes import normalize
    arch = (normalize((archetype or "").strip()) or "").strip()
    fmt = (fmt or "").strip().lower()
    if not arch or fmt not in PSEUDO_FORMATS:
        return None
    return {"id": None, "name": f"{arch}  [{fmt}]  (no saved deck)", "archetype": arch, "format": fmt,
            "mainboard": {}, "sideboard": {}}


def default_deck(decks: list):
    """The deck a prep screen should open on: the one selected in My Decks,
    unless that is not a full list (a 48-card ladder import was the default on
    2026-12-29); then the first saved deck with 60+ main."""
    full = lambda d: sum((d.get("mainboard") or {}).values()) >= 60
    try:
        from gui.state import UIState
        from gui.state_keys import MY_DECKS_SELECTED_DECK_ID
        want = UIState.instance().get(MY_DECKS_SELECTED_DECK_ID)
    except Exception:
        want = None
    picked = next((d for d in decks if d.get("id") == want and full(d)), None)
    return picked or next((d for d in decks if full(d)), None) or (decks[0] if decks else None)


class PrepChecklistTab(QWidget):
    open_optimizer = pyqtSignal(object)   # the current deck (saved, or the no-saved-deck stand-in)
    def __init__(self, parent=None):
        super().__init__(parent)
        self._decks = []
        self._current_deck = None
        self._workers = []
        self._build_ui()
        self._load_decks()

    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setContentsMargins(theme.SPACE_MD, theme.SPACE_MD,
                                theme.SPACE_MD, theme.SPACE_MD)
        lay.setSpacing(theme.SPACE_SM)

        header = self._title = QLabel("Pre-Event Prep Checklist")
        header.setStyleSheet(theme.h1_style())
        lay.addWidget(header)

        desc = QLabel("Pick a saved deck: the table lists the decks most worth practising against, "
                      "most urgent first (hover for how the order and the Ready column work).")
        desc.setToolTip(
            "Order: common in the field, no sideboard plan, few of your own matches, and a bad matchup\n"
            "when the results are recent enough to say so (after a ban the old matchup numbers stay as\n"
            "history and do not rank).\n"
            "Ready: green = sideboard plan and a favorable matchup; amber = plan but a tough matchup;\n"
            "red = no plan against a deck that is 5% of the field or more.\n"
            "PLAN SET = a plan is saved, but the results are mostly from before a ban: saved, not tested.")
        desc.setWordWrap(True)
        desc.setStyleSheet(f"color: {theme.TEXT_DIM}; font-size: 11px;")
        lay.addWidget(desc)

        # Controls
        ctrl = QHBoxLayout()
        ctrl.setSpacing(theme.SPACE_SM)
        ctrl.addWidget(QLabel("Saved deck:"))
        self._deck_combo = QComboBox()
        self._deck_combo.setMinimumWidth(260)
        self._deck_combo.currentIndexChanged.connect(self._on_deck_changed)
        self._deck_combo.activated.connect(lambda _i: setattr(self, "_auto_pick", False))
        ctrl.addWidget(self._deck_combo)

        from gui.icons_util import btn_icon
        self._refresh_btn = QPushButton(btn_icon("refresh"), "Refresh")
        self._refresh_btn.setStyleSheet(theme.btn_secondary())
        self._refresh_btn.clicked.connect(self._load_decks)
        ctrl.addWidget(self._refresh_btn)
        self._summary_btn = QPushButton("Export summary")
        self._summary_btn.setStyleSheet(theme.btn_secondary())
        self._summary_btn.setToolTip("Write this checklist as a one-page Markdown file in exports/ "
                                     "(to print or paste). Nothing is saved to the database.")
        self._summary_btn.clicked.connect(self._export_summary)
        ctrl.addWidget(self._summary_btn)
        self._optimizer_btn = QPushButton("Open in Event Optimizer")
        self._optimizer_btn.setStyleSheet(theme.btn_secondary())
        self._optimizer_btn.setToolTip("Show this deck's archetype and format in the Event Optimizer.")
        self._optimizer_btn.clicked.connect(
            lambda: self._current_deck and self.open_optimizer.emit(self._current_deck))
        ctrl.addWidget(self._optimizer_btn)
        # Prep for a deck that is not saved yet: the field, the results, the practice
        # cards and the summary need only an archetype and a format (no plans without a 75).
        ctrl.addSpacing(theme.SPACE_MD)
        ctrl.addWidget(QLabel("or no saved deck:"))
        from PyQt6.QtWidgets import QLineEdit
        self._arch_edit = QLineEdit()
        self._arch_edit.setPlaceholderText("archetype, e.g. Mono Green Landfall")
        self._arch_edit.setMinimumWidth(220)
        self._arch_edit.returnPressed.connect(self._open_typed_archetype)
        ctrl.addWidget(self._arch_edit)
        self._arch_fmt = QComboBox()
        self._arch_fmt.addItems(list(PSEUDO_FORMATS))
        ctrl.addWidget(self._arch_fmt)
        self._arch_btn = QPushButton("Open")
        self._arch_btn.setStyleSheet(theme.btn_secondary())
        self._arch_btn.setToolTip("Open the checklist for this archetype without a saved deck: field, results,\n"
                                  "practice cards and summary. Sideboard plans need a deck saved in My Decks.")
        self._arch_btn.clicked.connect(self._open_typed_archetype)
        ctrl.addWidget(self._arch_btn)
        from gui.state import UIState
        from gui.state_keys import PREP_LAST_ARCHETYPE
        last = UIState.instance().get(PREP_LAST_ARCHETYPE) or {}
        if isinstance(last, dict) and last.get("format") in PSEUDO_FORMATS:
            # Typed box only: nothing opens (and nothing is queried) until Open is pressed.
            self._arch_edit.setText(str(last.get("archetype") or ""))
            self._arch_fmt.setCurrentText(last["format"])
        ctrl.addStretch()

        self._summary_lbl = QLabel("")
        self._summary_lbl.setStyleSheet(
            f"color: {theme.ACCENT}; font-weight: bold;"
        )
        ctrl.addWidget(self._summary_lbl)
        lay.addLayout(ctrl)

        # "What should I register?" -- every saved deck of this format against
        # the field of the last 14 days, best first. Click a row to prep that deck.
        from gui.widgets.table_helpers import keep_colors
        self._reg = keep_colors(QTableWidget(0, 5))
        self._reg.setHorizontalHeaderLabels(
            ["Your decks vs this field", "Win rate vs field", "Field with data", "Worst common matchup", "Your record with it"])
        self._reg.horizontalHeaderItem(1).setToolTip(
            "Each matchup's win rate weighted by that deck's share of the field: paper lists since\n"
            "the last ban when there are 300 of them, else the last 14 days.\n"
            "A matchup with no results counts as 50%, so read it with the next column:\n"
            "under half of the field with data shows 'not enough data' instead of a number.\n"
            "\u00b1 is a rough range, not a formal interval: each matchup's sampling range weighted by "
            "field share, plus an assumed 20 points either way for the share with no data. "
            "Decks whose ranges overlap are not really ranked.")
        rh = self._reg.horizontalHeader()
        rh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        rh.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        for c in (1, 2, 4):
            rh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self._reg.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._reg.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._reg.verticalHeader().setVisible(False)
        self._reg.setMaximumHeight(176)
        self._reg.cellClicked.connect(self._on_register_clicked)
        self._reg.setVisible(False)
        self._reg_fmt = None
        lay.addWidget(self._reg)
        self._ban_lbl = QLabel("")
        self._ban_lbl.setStyleSheet(f"color: {theme.WARN}; font-size: 11px;")
        self._ban_lbl.setWordWrap(True)
        self._ban_lbl.setVisible(False)
        self._ban_text = ""
        lay.addWidget(self._ban_lbl)

        # Splitter: matchup table on left, SB plan detail on right
        splitter = QSplitter(Qt.Orientation.Horizontal)

        self._table = keep_colors(QTableWidget(0, 8))
        self._table.setHorizontalHeaderLabels([
            "Archetype", "Meta %", "Matchup WR", "Your WR", "SB Plan", "Ready", "Why this high",
            "Since ban"
        ])
        self._table.horizontalHeaderItem(7).setToolTip(
            "How this deck's share of posted decklists moved across the format's newest ban:\n"
            "its share since the ban minus its share in the 28 days before it, in points.\n"
            "'new' = lists since the ban, none in the 28 days before. Blank = no recent ban.\n"
            "'(rising / falling: N last 7 days)' = the last week is 3+ points away from that share.\n"
            "Both are ALL-EVENTS figures (paper and online together), also when Meta % shows the paper field:\n"
            "a week of paper lists alone is too few to read.")
        self._table.horizontalHeaderItem(2).setToolTip(
            "Your archetype against theirs: win rate (matches), from real tournament results; '(MTGDecks)' = that site's table instead.\n"
            "All real results on file, and the MTGDecks table where there are none.\n"
            "Not limited to the timeframe or to paper / online.")
        self._table.horizontalHeaderItem(1).setToolTip(
            "Share of the decklists since the newest ban (or the last 4 weeks), in the field named above the table.\n"
            "Posted lists are top finishers, not whole fields: this is a share of the decks that PLACED,\n"
            "which runs a little high for decks that win and low for decks that are played and lose.")
        hh = self._table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, 8):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        hh.moveSection(7, 2)                    # shown right after Meta %
        self._table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self._table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self._table.verticalHeader().setVisible(False)
        self._table.setAlternatingRowColors(True)
        self._table.currentCellChanged.connect(self._on_row_changed)
        splitter.addWidget(self._table)

        self._plan_view = QTextBrowser()
        self._plan_view.setFont(QFont("Consolas", 10))
        self._plan_view.setStyleSheet(
            f"background: {theme.PANEL}; color: {theme.TEXT}; "
            f"border: 1px solid {theme.BORDER};"
        )
        self._plan_view.setPlainText("Pick a row to see its sideboard plan.")
        self._plan_view.setOpenLinks(False)          # the "Sideboard overview" link is ours
        self._plan_view.anchorClicked.connect(lambda _url: self._show_overview())
        self._sb_use_html = ""
        splitter.addWidget(self._plan_view)
        splitter.setSizes([600, 320])
        lay.addWidget(splitter, 1)

    def cleanup(self):
        from gui.worker_utils import stop_worker
        for w in self._workers:
            stop_worker(w)
        self._workers.clear()

    # ------------------------------------------------------------------
    # Loading
    # ------------------------------------------------------------------

    def _load_decks(self):
        """Populate the saved-deck combo."""
        try:
            from db.saved_decks import get_decks
            self._decks = get_decks()
        except Exception:
            self._decks = []
        self._deck_combo.blockSignals(True)
        self._deck_combo.clear()
        self._deck_combo.addItem("-- pick a saved deck --")
        for d in self._decks:
            label = f"{d.get('name', '(unnamed)')}  [{d.get('format', '?')}]"
            self._deck_combo.addItem(label)
        for d in getattr(self, "_pseudo", []):      # archetypes opened without a saved deck
            self._deck_combo.addItem(d["name"])
        self._deck_combo.blockSignals(False)

    def showEvent(self, event):
        """Open on the deck the user is working on instead of an empty table:
        the one selected in My Decks, else the first saved deck."""
        super().showEvent(event)
        try:
            from analysis.win_rates import get_event_scope
            scope = get_event_scope()
            self._title.setText("Pre-Event Prep Checklist" + (f"  \u00b7  {scope} field; matchup numbers are pooled paper + online" if scope else ""))
            if scope != getattr(self, "_scope_seen", scope) and self._current_deck:
                self._reg_fmt = None                 # field changed: recompute both tables
                self._refresh_checklist()
            self._scope_seen = scope
        except Exception:
            pass
        if self._current_deck is None and self._decks and self._deck_combo.currentIndex() <= 0:
            d = default_deck(self._decks)
            self._auto_pick = True          # until the user chooses a deck themselves
            self._deck_combo.setCurrentIndex(self._decks.index(d) + 1 if d else 1)

    def open_for(self, archetype: str, fmt: str) -> str:
        """Show an archetype: the saved deck of it when there is one, else the archetype
        without a saved deck. Returns the deck-box text now selected ("" if nothing)."""
        if not self._decks:
            self._load_decks()
        i = saved_deck_index(self._decks, archetype, fmt)
        if i is not None:
            self._auto_pick = False
            if self._deck_combo.currentIndex() != i + 1:
                self._deck_combo.setCurrentIndex(i + 1)
        elif not self.open_archetype(archetype, fmt):
            return ""
        return self._deck_combo.currentText()

    def _open_typed_archetype(self):
        self.open_archetype(self._arch_edit.text(), self._arch_fmt.currentText())

    def open_archetype(self, archetype: str, fmt: str) -> bool:
        """Open the checklist for an archetype with no saved deck. Nothing is saved:
        the entry lives in this tab's deck box until the app closes."""
        deck = pseudo_deck(archetype, fmt)
        if not deck:
            return False
        self._pseudo = getattr(self, "_pseudo", [])
        known = next((i for i, d in enumerate(self._pseudo) if d["name"] == deck["name"]), None)
        if known is None:
            self._pseudo.append(deck)
            self._deck_combo.addItem(deck["name"])
            known = len(self._pseudo) - 1
        self._auto_pick = False
        self._deck_combo.setCurrentIndex(1 + len(self._decks) + known)
        from gui.state import UIState
        from gui.state_keys import PREP_LAST_ARCHETYPE
        UIState.instance().set(PREP_LAST_ARCHETYPE, {"archetype": deck["archetype"], "format": deck["format"]})
        return True

    def _on_deck_changed(self, idx: int):
        pseudo = getattr(self, "_pseudo", [])
        if idx - 1 >= len(self._decks) and idx - 1 - len(self._decks) < len(pseudo):
            self._current_deck = pseudo[idx - 1 - len(self._decks)]
            self._refresh_checklist()
            return
        if idx <= 0 or idx - 1 >= len(self._decks):
            self._current_deck = None
            self._table.setRowCount(0)
            self._plan_view.setPlainText("Pick a saved deck above.")
            self._summary_lbl.setText("")
            return
        self._current_deck = self._decks[idx - 1]
        self._refresh_checklist()

    def _refresh_checklist(self):
        deck = self._current_deck
        if not deck:
            return
        fmt = deck.get("format") or "modern"
        archetype = deck.get("archetype") or ""
        deck_id = deck.get("id")
        sideboard = dict(deck.get("sideboard") or {})      # read here, not in the loader
        deck_name = deck.get("name") or ""

        def _do():
            from analysis.win_rates import recent_meta_standings, get_real_matchup_winrates
            from analysis.archetypes import normalize as norm_arch
            from db.match_log import get_matchup_stats
            from db.saved_decks import get_sb_plans

            from analysis.win_rates import get_event_scope
            from analysis.tournament import lead_with_paper, pooled_share
            scope = get_event_scope()
            try:        # an RC is paper: where the paper field differs from online
                from analysis.tournament import ban_venue_shares
                venue = ban_venue_shares(fmt)
            except Exception:
                venue = {}
            paper_first = lead_with_paper(scope, venue)
            shape, spread = ("", ""), {}
            if paper_first or scope == "paper":
                try:
                    from analysis.tournament import paper_sample_shape, sample_shape_text
                    shape = sample_shape_text(paper_sample_shape(fmt))
                    from analysis.tournament import paper_event_spread
                    spread = paper_event_spread(fmt)
                except Exception:
                    pass
            # paper first: the table is the paper top 12 (Domain Zoo is 4.6% of paper
            # and 1.7% online -- pooled, it does not make the list at all)
            standings = (recent_meta_standings(fmt, top=12, event_type="paper") if paper_first
                         else recent_meta_standings(fmt, top=12))
            try:        # read on this worker thread; shown when the table is filled
                from analysis.tournament import ban_evidence_text
                self._ban_text = ban_evidence_text(archetype, fmt)
            except Exception:
                self._ban_text = ""
            try:        # larger paper events against smaller ones (an RC is a large one)
                from analysis.tournament import event_size_text
                self._size_text = event_size_text(fmt)
            except Exception:
                self._size_text = ""
            try:        # mostly pre-ban results must not set the practice order
                from analysis.tournament import ban_evidence, mostly_pre_ban
                self._ban_ev = (ban_evidence(archetype, fmt), archetype, fmt)
                pre_ban = mostly_pre_ban(self._ban_ev[0])
            except Exception:
                pre_ban, self._ban_ev = False, None
            # Real results first, the scraped MTGDecks table where there are none.
            # The lookup below is lower-case; the raw tables are not, so before
            # 2026-12-29 this column never found a single number.
            real = matchup_table(fmt)
            try:        # which decks rose, fell or appeared since the newest ban
                from analysis.tournament import ban_share_shift
                shift = ban_share_shift(fmt)
            except Exception:
                shift = {}
            try:        # which decks moved in the last week against the since-ban average
                from analysis.tournament import ban_week_shift
                week = ban_week_shift(fmt)
            except Exception:
                week = {}
            from analysis.tournament import stats_by_archetype
            # keyed by normalised archetype: the match log holds labels as typed ("Niv-To-Light")
            personal = stats_by_archetype(get_matchup_stats(archetype, format_name=fmt)) if archetype else {}
            # the player's own record since the ban: the part of it that is the current format
            ban_date = (shift.get("_meta") or {}).get("date")
            personal_since = (stats_by_archetype(get_matchup_stats(archetype, format_name=fmt, since=ban_date))
                              if archetype and ban_date else {})
            plans = get_sb_plans(deck_id) if deck_id else []
            plans_by_opp = {norm_arch((p.get("opponent_archetype") or "")).lower(): p
                             for p in plans}

            a_norm = norm_arch(archetype).lower()
            rows = []
            mirror = None
            for s in standings:
                opp = s.get("archetype", "")
                opp_norm = norm_arch(opp).lower()
                if opp_norm == a_norm:
                    # Not a row (its win rate is 50% by definition), but it must be said:
                    # the mirror was the most played deck and appeared nowhere (2026-12-31).
                    mp = plans_by_opp.get(opp_norm)
                    me = personal.get(opp_norm) or personal.get(opp) or {}
                    mirror = {"share": (venue["paper"].get(opp.strip().lower(), s.get("meta_share", 0))
                                        if paper_first else s.get("meta_share", 0)),
                              "plan": "saved" if mp and _plan_complete(mp) else "unfinished" if mp else "none",
                              "record": (me.get("wins", 0), me.get("losses", 0)), "name": opp}
                    continue

                real_wr, sample = matchup_vs(real, archetype, opp)
                src = matchup_src(real, archetype, opp)

                p = personal.get(opp_norm) or personal.get(opp) or {}
                p_wr = p.get("wr")
                p_n = p.get("total", 0)
                ps = personal_since.get(opp_norm) or personal_since.get(opp) or {}

                plan = plans_by_opp.get(opp_norm)
                # "4 in, none out" (an auto-suggested draft) is not a plan you can register with.
                has_plan = bool(plan) and _plan_complete(plan)

                rows.append({
                    # paper first: the share of ALL paper lists (the standings row leaves
                    # out one-off decks, which made the cell and its tooltip differ by 0.3)
                    "opp": opp, "meta_share": (venue["paper"].get(opp.strip().lower(), s.get("meta_share", 0))
                                               if paper_first else s.get("meta_share", 0)),
                    "ban_shift": shift.get(opp.strip().lower()), "ban_meta": shift.get("_meta"),
                    "real_wr": real_wr, "real_sample": sample, "src": src,
                    "p_wr": p_wr, "p_n": p_n,
                    "p_since": ((ps.get("wins", 0), ps.get("losses", 0)) if ban_date else None),
                    "has_plan": has_plan, "plan": plan, "draft": bool(plan) and not has_plan,
                    "pre_ban": pre_ban, "venue": venue, "week": week,
                    "scope": scope, "paper_first": paper_first, "shape": shape,
                    "seats": any(x.get("_source") == "matches" for x in standings),
                    "spread": spread,
                    "all_share": pooled_share(opp, venue) if paper_first else None,
                })
            try:        # deck-wide: which sideboard cards the plans actually use
                use = sideboard_use(sideboard, plans, [(r["opp"], r["meta_share"]) for r in rows],
                                    archetype, lambda s: norm_arch(s or "").lower())
                html = sideboard_use_html(use, deck_name)
            except Exception:
                html = ""
            for r in rows:
                r["sb_use_html"] = html
                r["mirror"] = mirror
            return sorted(rows, key=_priority, reverse=True)

        self._load_register(fmt)
        w = DataLoadWorker(_do)
        w.result.connect(self._on_data)
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _load_register(self, fmt: str):
        if self._reg_fmt == fmt:
            return
        self._reg_fmt = fmt
        ids = [(d.get("id"), d.get("name") or "(unnamed)", d.get("archetype") or "") for d in self._decks
               if (d.get("format") or "").lower() == fmt.lower() and d.get("id")]

        def _do():
            from analysis.deck_ev import compute_deck_ev
            out = []
            from db.match_log import get_matchup_stats
            # the field the opponent table shows (paper first when that rule holds)
            field = []
            try:
                from analysis.win_rates import recent_meta_standings, get_event_scope
                from analysis.tournament import ban_venue_shares, lead_with_paper
                from analysis.archetypes import normalize as norm_arch
                from db.saved_decks import get_sb_plans
                venue = ban_venue_shares(fmt)
                pf = lead_with_paper(get_event_scope(), venue)
                st = (recent_meta_standings(fmt, top=12, event_type="paper") if pf
                      else recent_meta_standings(fmt, top=12))
                field = [(s["archetype"],
                          venue["paper"].get(s["archetype"].strip().lower(), s.get("meta_share", 0)) if pf
                          else s.get("meta_share", 0)) for s in st]
            except Exception:
                field = []
            fields = {("paper since the ban" if field and pf else "field shown"): field} if field else {}
            try:        # the same question against two other readings of the field
                from datetime import datetime, timedelta
                from analysis.win_rates import get_meta_standings
                from analysis.tournament import larger_event_standings, from_matches
                big = larger_event_standings(fmt)
                if big:
                    fields["8+ list events"] = [(x["archetype"], x["meta_share"]) for x in big["rows"][:12]]
                pooled = get_meta_standings(fmt, top=12, min_appearances=1, sort_by="appearances",
                                            since=datetime.now() - timedelta(days=14))
                if pooled and not from_matches(pooled):
                    fields["all events, 14 days"] = [(x["archetype"], x.get("meta_share", 0)) for x in pooled]
            except Exception:
                pass
            for did, name, arch in ids:
                try:
                    r = compute_deck_ev(did, format_name=fmt)
                    r["paper_field"] = bool(field) and pf
                    try:
                        r["plans_cov"] = plan_coverage(field, get_sb_plans(did), arch,
                                                       lambda s: norm_arch(s or "").lower())
                    except Exception:
                        r["plans_cov"] = (0, 0, 0.0)
                    mine = get_matchup_stats(arch, format_name=fmt).values() if arch else []
                    r["own"] = (sum(m["wins"] for m in mine), sum(m["losses"] for m in mine))
                    since_rows = []
                    try:        # how much of this is the format as it is now
                        from analysis.tournament import ban_evidence
                        r["ban_ev"] = ban_evidence(arch, fmt)
                        if r["ban_ev"] and arch:
                            since = get_matchup_stats(arch, format_name=fmt,
                                                      since=r["ban_ev"]["date"]).values()
                            r["own_since"] = (sum(m["wins"] for m in since),
                                              sum(m["losses"] for m in since))
                            from db.match_log import get_matches
                            since_rows = get_matches(format_name=fmt, my_deck=arch,
                                                     since=r["ban_ev"]["date"], limit=2000)
                            r["env"] = env_note(env_split(since_rows), fmt)
                            r["tested"] = tested_coverage(field, since_rows, arch,
                                                          lambda s: norm_arch(s or "").lower(), fmt)
                    except Exception:
                        pass
                    try:        # a list you cannot register is not a candidate
                        from analysis.legality import check_list
                        from db.database import get_combined_connection
                        from db.saved_decks import get_deck
                        dk0 = get_deck(did) or {}
                        con = get_combined_connection()
                        try:
                            r["illegal"] = [f"{x['card']}: {x['issue']}" for x in check_list(
                                dk0.get("mainboard") or {}, dk0.get("sideboard") or {}, fmt.lower(), con)["issues"]]
                        finally:
                            con.close()
                    except Exception:
                        r["illegal"] = []
                    try:        # plans that cannot be carried out with the saved 75
                        from db.saved_decks import get_deck
                        dk = get_deck(did) or {}
                        r["plan_issues"] = plans_issues(
                            [p for p in get_sb_plans(did) if _plan_complete(p)],
                            dk.get("mainboard") or {}, dk.get("sideboard") or {})
                        if r["plan_issues"]:    # a plan that cannot be done is not preparation
                            broken = {o for o, _i in r["plan_issues"]}
                            r["plans_cov"] = plan_coverage(
                                field, [p for p in get_sb_plans(did) if p.get("opponent_archetype") not in broken],
                                arch, lambda s: norm_arch(s or "").lower())
                    except Exception:
                        r["plan_issues"] = []
                    try:
                        cant = {o for o, _i in r.get("plan_issues") or []}
                        r["robust"] = robustness(fields, [p for p in get_sb_plans(did)
                                                          if p.get("opponent_archetype") not in cant],
                                                 since_rows, arch,
                                                 lambda s: norm_arch(s or "").lower(), fmt)
                    except Exception:
                        r["robust"] = {}
                except Exception:
                    continue
                if not r.get("error"):
                    out.append((did, name, r))
            return out

        w = DataLoadWorker(_do)
        w.result.connect(self._on_register)
        w.finished.connect(w.deleteLater)
        w.start()
        self._workers.append(w)

    def _on_register(self, rows: list):
        ok = lambda r: r["observed_share"] >= 0.50
        rows = sorted(rows, key=lambda t: (bool(t[2].get("illegal")), not ok(t[2]), -t[2]["field_weighted_wr"]))
        self._reg.setVisible(len(rows) > 1)          # one deck: nothing to choose between
        self._reg.setRowCount(len(rows))
        # three decks do not need 176 px: fit the table to its rows (cap unchanged)
        self._reg.setMaximumHeight(min(176, self._reg.horizontalHeader().height() + 6
                                       + max(len(rows), 1) * self._reg.verticalHeader().defaultSectionSize()))
        # A ranking built on pre-ban matches is history: say so in the header and
        # take the colour off (ChatGPT check 8: do not rank decks on it).
        from analysis.tournament import mostly_pre_ban
        stale = any(mostly_pre_ban(r.get("ban_ev")) for _, _, r in rows)
        # After a ban the choice between decks is a preparedness question (ChatGPT
        # check 11): plans against the shown field and own post-ban matches come
        # first and set the order; the old benchmark is last and dim.
        heads = (["Your decks vs this field", "Sideboard plans ready", "Your matches since the ban",
                  "Pre-ban benchmark", "Your record with it (all dates)"] if stale else
                 ["Your decks vs this field", "Win rate vs field", "Field with data",
                  "Worst common matchup", "Your record with it"])
        for c, h in enumerate(heads):
            self._reg.horizontalHeaderItem(c).setText(h)
        self._reg_by_id = {did: r for did, _name, r in rows}
        if getattr(self, "_rows", None) and self._top_everywhere():
            self._on_data(self._rows)   # the opponent table came first: its Ready column needs this set
        if stale:
            rows = sorted(rows, key=lambda t: (bool(t[2].get("illegal")),
                                               -(t[2].get("plans_cov") or (0, 0, 0.0))[2],
                                               -sum(t[2].get("own_since") or (0, 0)), t[1]))
        for ri, (did, name, r) in enumerate(rows):
            n = QTableWidgetItem(name)
            n.setData(Qt.ItemDataRole.UserRole, did)
            bad_plans = r.get("plan_issues") or []
            if bad_plans and not stale:     # this layout has no plans cell: say it on the name
                n.setText(f"{name}\n{len(bad_plans)} plan{'s' if len(bad_plans) != 1 else ''} "
                          "cannot be done with this 75 (hover)")
                n.setForeground(QColor(theme.WARN))
                n.setToolTip("Plans that do not fit the saved 75:\n"
                             + "\n".join(f"  vs {o}: " + "; ".join(i) for o, i in bad_plans))
            illegal = r.get("illegal") or []
            if illegal:     # the top row was a list with a banned card (2026-12-31)
                n.setText(f"{name}\nNOT LEGAL: {len(illegal)} problem{'s' if len(illegal) != 1 else ''} (hover)")
                n.setForeground(QColor(theme.ERR))
                n.setToolTip("Cannot be registered as saved:\n  " + "\n  ".join(illegal[:12])
                             + (f"\n  and {len(illegal) - 12} more" if len(illegal) > 12 else "")
                             + ("\n\n" + n.toolTip() if n.toolTip() else ""))
            wr = r["field_weighted_wr"]
            if ok(r):
                half = ev_range(r)
                e = QTableWidgetItem(f"{wr:.0%} \u00b1{half * 100:.0f}")
                # green / red only when the whole range is on one side of 50%
                e.setForeground(QColor(theme.TEXT_DIM if stale else
                                       theme.WIN if wr - half > 0.5 else
                                       theme.LOSS if wr + half < 0.5 else theme.TEXT))
            else:
                e = QTableWidgetItem("not enough data")
                e.setForeground(QColor(theme.TEXT_OFF))
            cov = QTableWidgetItem(f"{r['observed_share']:.0%}")
            bad = max((x for x in r.get("worst") or []), key=lambda x: x["share"], default=None)
            worst = QTableWidgetItem(
                f"{bad['opponent']}  {bad['post_board_wr']:.0%}  ({bad['share']:.0%} of field)"
                if bad else "\u2014")
            w_own, l_own = r.get("own") or (0, 0)
            own_txt = f"{w_own}-{l_own}" if w_own + l_own else "\u2014"
            if r.get("ban_ev") and w_own + l_own:
                ws, ls = r.get("own_since") or (0, 0)
                own_txt += f"   (since the ban: {ws}-{ls})"
            own = QTableWidgetItem(own_txt)
            own.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            cells = (n, e, cov, worst, own)
            if stale:
                plans = QTableWidgetItem(
                    deck_status(r.get("plans_cov"), r.get("tested")) + "  \u00b7  "
                    + coverage_text(r.get("plans_cov") or (0, 0, 0.0), paper=bool(r.get("paper_field"))))
                # NOT `bad`: that name is the worst-matchup row used a few lines down
                # (shadowing it dropped "worst: ..." and crashed the tab when a plan was broken)
                rb_short, rb_tip = robustness_text(r.get("robust") or {})
                if bad_plans:
                    plans.setText(plans.text() + f"\n{len(bad_plans)} plan{'s' if len(bad_plans) != 1 else ''} "
                                  "cannot be done with this 75 (hover)")
                    plans.setForeground(QColor(theme.WARN))
                    rb_tip = ("Plans that do not fit the saved 75:\n"
                              + "\n".join(f"  vs {o}: " + "; ".join(i) for o, i in bad_plans)
                              + ("\n\n" + rb_tip if rb_tip else ""))
                if rb_short and (r.get("plans_cov") or (0, 0, 0.0))[0]:   # no plans: 0% everywhere says nothing
                    plans.setText(plans.text() + "\n" + rb_short)
                plans.setToolTip("Opposing decks in the field shown below for which this deck has a complete\n"
                                 "sideboard plan (as many cards out as in), and the share of the whole field they are."
                                 + ("\n\n" + rb_tip if rb_tip else ""))
                ws, ls = r.get("own_since") or (0, 0)
                note, env_tip = r.get("env") or ("", "")
                since = QTableWidgetItem((f"{ws + ls}  ({ws}-{ls})" + (f"  {note}" if note else ""))
                                         if ws + ls else "none")
                t_short, t_tip = tested_text(r["tested"]) if r.get("tested") else ("", "")
                if ws + ls and t_short and (r["tested"][0] or not note):
                    since.setText(since.text() + f"   {t_short}")    # "Arena only" already says untested
                since.setToolTip("\n".join(x for x in (env_tip, t_short, t_tip) if x))
                gaps = top_untested(r.get("tested"))
                if gaps:        # what to play first, under the count
                    since.setText(since.text() + f"\nuntested: {gaps}")
                if note:        # not the environment the event is played in
                    since.setForeground(QColor(theme.TEXT_DIM))
                bench = QTableWidgetItem(
                    (e.text() if ok(r) else "not enough data")
                    + (f"   worst: {bad['opponent']} {bad['post_board_wr']:.0%}" if bad else ""))
                bench.setForeground(QColor(theme.TEXT_DIM))
                bench.setToolTip("Built on match results that are mostly from before the ban: history, not a\n"
                                 "forecast, and not used for the order of this table.")
                own.setText(f"{w_own}-{l_own}" if w_own + l_own else "\u2014")
                cells = (n, plans, since, bench, own)
            for c, it in enumerate(cells):
                if c in (1, 2):
                    it.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                self._reg.setItem(ri, c, it)
        # rows can be two lines now ("untested: ..."): size them, then fit the table
        self._reg.resizeRowsToContents()
        fit = whole_rows_height(self._reg.horizontalHeader().height() + 6,
                                [self._reg.rowHeight(i) for i in range(self._reg.rowCount())], 340)
        self._reg.setMaximumHeight(fit)
        self._reg.setMinimumHeight(fit)     # without it the layout gave ten decks room for four
        # Open on the deck that does best against this field, once.
        # ...unless the runner-up's range overlaps it: then the order is not a finding.
        if rows and getattr(self, "_auto_pick", False) and ok(rows[0][2]):
            self._auto_pick = False
            top = rows[0][2]
            nxt = rows[1][2] if len(rows) > 1 and ok(rows[1][2]) else None
            if nxt is None or (top["field_weighted_wr"] - ev_range(top)
                               > nxt["field_weighted_wr"] + ev_range(nxt)):
                if not stale:        # do not auto-pick a deck off pre-ban numbers
                    self._select_register_row(0)

    def _on_register_clicked(self, row: int, _col: int):
        self._auto_pick = False
        self._select_register_row(row)

    def _select_register_row(self, row: int):
        did = self._reg.item(row, 0).data(Qt.ItemDataRole.UserRole)
        idx = next((i + 1 for i, d in enumerate(self._decks) if d.get("id") == did), 0)
        if idx:
            self._deck_combo.setCurrentIndex(idx)

    def _on_data(self, rows: list):
        self._table.setRowCount(len(rows))
        self._sb_use_html = rows[0].get("sb_use_html", "") if rows else ""
        if self._sb_use_html and self._table.currentRow() < 0:
            self._plan_view.setHtml(self._sb_use_html)
        common = common_reasons(rows)
        top5 = self._top_everywhere()
        ready_count = 0
        set_count = 0
        gap_count = 0
        for ri, r in enumerate(rows):
            self._table.setItem(ri, 0, QTableWidgetItem(r["opp"]))

            meta_pct = r["meta_share"] * 100
            meta_item = QTableWidgetItem(f"{meta_pct:.1f}%")
            meta_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            v = r.get("venue") or {}
            if v:
                from analysis.tournament import venue_gap_text, venue_window
                key = r["opp"].strip().lower()
                gap = venue_gap_text(r["opp"], v)
                if r.get("paper_first"):        # the paper share leads; pooled in brackets
                    meta_item.setText(f"{meta_pct:.1f}% paper  ({(r.get('all_share') or 0) * 100:.1f} all)")
                elif gap and not r.get("scope"):    # only where paper is a different field
                    meta_item.setText(f"{meta_pct:.1f}%  ({gap})")
                meta_item.setToolTip(
                    f"{venue_window(v).capitalize()}: paper {v['paper'].get(key, 0) * 100:.1f}% of "
                    f"{v['paper_lists']:,} lists, online {v['online'].get(key, 0) * 100:.1f}% of "
                    f"{v['online_lists']:,} lists.\nAn RC is a paper event. The Dashboard's "
                    "All events / Paper / Online switch sets which field every screen uses.")
                from analysis.tournament import spread_text
                where = spread_text(r["opp"], r.get("spread"))
                if where:       # a share is lists; this is how many separate events they come from
                    meta_item.setToolTip(where + " Shares are of published lists (top finishers), "
                                         "not of everyone who entered.\n" + meta_item.toolTip())
                    if r.get("paper_first"):
                        n_ev = r["spread"]["by_deck"][r["opp"].strip().lower()]
                        meta_item.setText(f"{meta_pct:.1f}% paper, {n_ev} events  "
                                          f"({(r.get('all_share') or 0) * 100:.1f} all)")
            self._table.setItem(ri, 1, meta_item)

            sh, bm = r.get("ban_shift"), r.get("ban_meta") or {}
            sh_txt = "" if sh is None else ("new" if sh == "new" else f"{sh:+.1f}")
            sh_item = QTableWidgetItem(sh_txt)
            sh_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            if sh == "new" or (isinstance(sh, (int, float)) and abs(sh) >= 2.0):
                sh_item.setForeground(QColor(theme.ACCENT))       # a move worth a look
            else:
                sh_item.setForeground(QColor(theme.TEXT_DIM))
            if bm:
                sh_item.setToolTip(
                    f"Share of decklists since the {bm['date']} ban ({bm['lists_now']:,} lists) minus the "
                    f"28 days before it ({bm['lists_before']:,} lists), in points.")
            wk = r.get("week") or {}
            if wk:
                from analysis.tournament import week_move_text
                move = week_move_text(r["opp"], wk)
                if move:
                    sh_item.setText((sh_txt + "  " if sh_txt else "") + f"({move})")
                    sh_item.setForeground(QColor(theme.ACCENT))
                sh_item.setToolTip(
                    (sh_item.toolTip() + "\n" if sh_item.toolTip() else "")
                    + f"Last {wk['days']} days: {wk['share'].get(r['opp'].strip().lower(), 0) * 100:.1f}% of "
                      f"{wk['lists']:,} lists (a week is a small sample: +/-4 points at this size).")
            self._table.setItem(ri, 7, sh_item)

            mu = _wr_item(r["real_wr"], r["real_sample"])
            if r.get("ban_shift") == "new" and not r["real_sample"]:
                mu.setText("new: no results yet")
                mu.setToolTip("This deck has decklists only since the ban: nobody has results against it yet.")
            if r.get("src"):
                real = r["src"] == "real"
                if not real:    # nearly every cell is real, so mark the exception
                    mu.setText(mu.text() + " (MTGDecks)")
                mu.setToolTip(("Real tournament match results (paper)." if real else
                               "MTGDecks win-rate table: paper and online pooled, its own time window.")
                              + ("\n" + mu.toolTip() if mu.toolTip() else ""))
            if r.get("pre_ban") and r["real_sample"]:
                mu.setForeground(QColor(theme.TEXT_DIM))
                mu.setToolTip((mu.toolTip() + "\n" if mu.toolTip() else "")
                              + "Mostly pre-ban results: shown as history, not used for the order.")
            if 0 < (r["real_sample"] or 0) < SMALL_SAMPLE and mu.text().endswith(")"):
                mu.setText(mu.text()[:-1] + ": too few)")
                mu.setForeground(QColor(theme.TEXT_DIM))
                mu.setToolTip((mu.toolTip() + "\n" if mu.toolTip() else "")
                              + f"Under {SMALL_SAMPLE} matches: one good or bad day moves this number a lot.")
            self._table.setItem(ri, 2, mu)
            own = _wr_item(r["p_wr"], r["p_n"])
            if r.get("p_since") is not None and r["p_n"]:
                ws, ls = r["p_since"]
                bd = (r.get("ban_meta") or {}).get("date", "the ban")
                own.setToolTip((own.toolTip() + "\n" if own.toolTip() else "")
                               + (f"Since the {bd} ban: {ws}-{ls}." if ws + ls else
                                  f"All of these matches are from before the {bd} ban."))
                if not ws + ls:
                    own.setForeground(QColor(theme.TEXT_DIM))
            self._table.setItem(ri, 3, own)

            plan_item = QTableWidgetItem("✓" if r["has_plan"] else "—")
            plan_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            plan_item.setForeground(QColor(theme.OK if r["has_plan"]
                                            else theme.TEXT_OFF))
            self._table.setItem(ri, 4, plan_item)

            # Readiness: green if plan + positive WR; amber if plan but bad;
            # red if meta-relevant (>5%) + no plan.
            ready, reason = row_status(r, top5)
            ready_item = QTableWidgetItem(ready)
            ready_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            color_map = {
                "READY": theme.OK, "PLAN": theme.WARN,
                "GAP": theme.ERR, "LOW PRIO": theme.TEXT_OFF, "PLAN SET": theme.ACCENT,
            }
            ready_item.setForeground(QColor(color_map.get(ready, theme.TEXT)))
            ready_item.setToolTip(reason)
            self._table.setItem(ri, 5, ready_item)
            why = QTableWidgetItem(_why(r, common))
            why.setForeground(QColor(theme.TEXT_DIM))
            self._table.setItem(ri, 6, why)

            if ready == "READY":
                ready_count += 1
            elif ready == "PLAN SET":
                set_count += 1
            elif ready == "GAP":
                gap_count += 1

        from analysis.tournament import field_line
        shape = (rows[0].get("shape") or ("", "")) if rows else ("", "")
        fl = field_line(rows[0].get("scope"), rows[0].get("venue") or {}, shape[0]) if rows else ""
        fl_short = fl.split(". ")[0].rstrip(".") + "." if fl else ""
        if rows and rows[0].get("seats"):     # get_meta_standings fell back to the matches table
            from analysis.tournament import SEATS_NOTE
            fl = fl_short = SEATS_NOTE
        elif rows and rows[0].get("paper_first") and getattr(self, "_size_text", ""):
            fl += "\n" + self._size_text
        above = "\n".join(t for t in (getattr(self, "_ban_text", ""), fl, mirror_line(rows),
                                      common_reasons_text(rows), next_to_test(rows, top5)) if t)
        # nothing row-specific to say in any row: the column is dead width
        self._table.setColumnHidden(6, bool(rows) and not any(_why(r, common) for r in rows) and bool(common))
        # same for "Your WR" / "SB plan" when every row is a dash and the line above
        # the table already says so ("Every deck below: no plan, no matches of yours")
        self._table.setColumnHidden(3, bool(rows) and bool(common) and not any(r["p_n"] for r in rows))
        self._table.setColumnHidden(4, bool(rows) and bool(common) and not any(r["has_plan"] for r in rows))
        # "Since ban" has nothing to show when the newest ban is old (Standard): a blank column
        self._table.setColumnHidden(7, bool(rows) and not any(
            (self._table.item(i, 7).text() if self._table.item(i, 7) else "") for i in range(len(rows))))
        # On screen: one short line each for what decides something. The full wording (five
        # long lines nobody read) is the hover text and what Export summary writes.
        short = "\n".join(t for t in (ban_short(getattr(self, "_ban_ev", None)), fl_short, mirror_line(rows),
                                      common_reasons_text(rows), next_to_test(rows, top5)) if t)
        self._ban_lbl.setText(short or above)
        from html import escape
        self._ban_lbl.setToolTip("<qt>" + "<br><br>".join(escape(t) for t in (above + "\n" + shape[1]).splitlines() if t)
                                 + "</qt>")
        self._rows, self._above = rows, above       # what Export summary writes
        self._ban_lbl.setVisible(bool(above))
        self._summary_lbl.setText(
            f"{ready_count} ready · {gap_count} gaps · {len(rows)} archetypes"
        )
        if set_count:       # after a ban: plans are saved, nothing says a matchup is winnable
            self._summary_lbl.setText(self._summary_lbl.text().replace(
                " ready", f" ready, {set_count} plan set (untested)", 1))

    def _top_everywhere(self) -> set:
        """Decks in the top 5 of every reading of the field that the selected deck has
        never been played against (robustness() of its deck-table row); empty until that row loads."""
        deck = self._current_deck or {}
        rb = (getattr(self, "_reg_by_id", {}).get(deck.get("id")) or {}).get("robust") or {}
        return {a.strip().lower() for a in rb.get("always_untested") or []}

    def _export_summary(self):
        """Write the checklist on screen as Markdown next to the prep package (exports/)."""
        deck, rows = self._current_deck, getattr(self, "_rows", None)
        if not deck or not rows:
            self._summary_lbl.setText("Pick a saved deck first.")
            return
        import os
        from datetime import datetime
        from PyQt6.QtGui import QDesktopServices
        from PyQt6.QtCore import QUrl
        name = deck.get("name") or "deck"
        md = prep_summary_markdown(name, deck.get("format") or "", rows, getattr(self, "_above", ""),
                                   getattr(self, "_reg_by_id", {}).get(deck.get("id")),
                                   datetime.now().strftime("%Y-%m-%d"))
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        exports = os.path.join(root, "exports")
        os.makedirs(exports, exist_ok=True)
        safe = "".join(c if c.isalnum() or c in " -_" else "_" for c in name).strip()
        fname = f"prep_summary_{safe}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        with open(os.path.join(exports, fname), "w", encoding="utf-8") as f:
            f.write(md)
        QDesktopServices.openUrl(QUrl.fromLocalFile(exports))
        self._summary_lbl.setText(f"Summary saved: exports/{fname}")

    def _show_overview(self):
        """Back from one opponent to the deck-wide sideboard view."""
        self._table.blockSignals(True)
        self._table.clearSelection()
        self._table.setCurrentCell(-1, -1)
        self._table.blockSignals(False)
        self._plan_view.setHtml(self._sb_use_html or "Pick a row to see its sideboard plan.")

    def _session_head(self, opp: str) -> str:
        """Why this opponent, from the row the table already holds."""
        row = next((r for r in getattr(self, "_rows", None) or [] if r.get("opp") == opp), None)
        return session_header_html(row, self._top_everywhere()) if row else ""

    def _back_link(self) -> str:
        return (f"<p><a href='overview' style='color:{theme.ACCENT}'>&larr; Sideboard overview</a></p>"
                if self._sb_use_html else "")

    def _on_row_changed(self, row: int, *_):
        if row < 0:
            return
        opp_item = self._table.item(row, 0)
        if opp_item is None:
            return
        opp = opp_item.text()
        # Find the matching stored data by iterating the plans we loaded
        deck = self._current_deck
        if not deck:
            return
        from db.saved_decks import get_sb_plans
        plans = get_sb_plans(deck.get("id")) if deck.get("id") else []
        from analysis.archetypes import normalize as norm_arch
        opp_norm = norm_arch(opp).lower()
        match = next(
            (p for p in plans
             if norm_arch(p.get("opponent_archetype") or "").lower() == opp_norm),
            None,
        )
        their_list = _opp_list_html(deck.get("format") or "", opp, has_plan=((match or {}).get("opp_build") or bool(match)))
        if not match:
            self._plan_view.setHtml(
                self._back_link() + self._session_head(opp) +
                f"<h3 style='color:{theme.WARN}'>No sideboard plan for {opp}</h3>"
                + ("" if deck.get("id") else
                   f"<p style='color:{theme.TEXT_DIM}'>This archetype is open without a saved deck: save your 75 "
                   "in My Decks first -- sideboard plans belong to a saved deck.</p>") +
                f"<p style='color:{theme.TEXT_DIM}'>Add one in the My Decks tab "
                f"(select this deck → SB plans section).</p>"
                + their_list
            )
            return
        html = _format_plan_html(match, opp)
        iss = plan_issues(match, deck.get("mainboard") or {}, deck.get("sideboard") or {})
        if iss:
            html = (f"<p style='color:{theme.ERR}'><b>This plan cannot be done with the saved 75:</b> "
                    + "; ".join(iss) + ". Fix it in My Decks (SB plans).</p>") + html
        self._plan_view.setHtml(self._back_link() + self._session_head(opp) + html + their_list)


def ban_short(stored) -> str:
    """The ban line cut to what it changes: how much of the matchup numbers is current.
    `stored` = (ban_evidence(), archetype, format) or None. "" when most matches are current."""
    from analysis.tournament import mostly_pre_ban
    ev, arch, fmt = stored or (None, "", "")
    if not ev or not mostly_pre_ban(ev):
        return ""
    return (f"{fmt.capitalize()} ban {ev['date']}: {ev['since']:,} of {arch}'s {ev['total']:,} recorded "
            "matches are since then, so the matchup numbers below are mostly pre-ban.")


def whole_rows_height(header: int, rows: list, cap: int) -> int:
    """Table height that ends on a row boundary: as many whole rows as fit under `cap`
    (at least one). With ten saved decks the 340 px cap cut the eighth row in half."""
    h = header
    for i, r in enumerate(rows):
        if i and h + r > cap:
            break
        h += r
    return h


def mirror_line(rows) -> str:
    """The mirror is not a row of the table: one line with its share, plan and record."""
    m = (rows[0].get("mirror") if rows else None) or None
    if not m:
        return ""
    w, l = m["record"]
    return (f"Mirror ({m['name']}): {m['share']:.1%} of the field, not a row below. "
            f"Sideboard plan: {m['plan']}. Your record in it: {f'{w}-{l}' if w + l else 'no matches'}.")


def _varies_html(fmt: str, opp: str, short: bool = False) -> str:
    """One list is one pilot's choices: name the slots that differ between lists
    (cards in 15-80% of them), from the same average-deck data as Tech Choices."""
    try:
        from analysis.deck_analysis import get_average_deck
        from datetime import date, timedelta
        since = (date.today() - timedelta(weeks=8)).isoformat()
        window = "from the last 8 weeks"
        try:        # lists from before a ban show cards that may no longer be legal
            from analysis.tournament import newest_ban
            ban = newest_ban(fmt)
            if ban and ban[0] > since:
                # the day AFTER, like the builds block: events dated on the ban day are pre-ban lists
                since = (date.fromisoformat(ban[0]) + timedelta(days=1)).isoformat()
                window = f"since the {ban[0]} ban"
        except Exception:
            pass
        avg = get_average_deck(opp, format_name=fmt, min_inclusion=0.15, since=since) or {}
    except Exception:
        return ""
    def flex(key):
        cards = [c for c in avg.get(key) or [] if 0.15 <= (c.get("inclusion_rate") or 0) <= 0.80]
        cards.sort(key=lambda c: -c["inclusion_rate"])
        return ", ".join(f"{c['name']} {c['inclusion_rate']:.0%}" for c in cards[:8])
    main, side = flex("mainboard"), flex("sideboard")
    dim = theme.TEXT_DIM
    if short:       # under the builds block, whose heading already names the deck and the window
        opp, window = "", ""
    lines = side_card_lines(avg.get("sideboard"))
    sb = ""
    if lines:       # one list is one pilot's fifteen: what the archetype brings in general
        sb = (f"<p style='color:{dim}'><b>Sideboard cards</b> across {avg.get('deck_count', 0)} "
              + " ".join(x for x in (opp, "lists", window) if x)
              + " (share of lists running it; average copies in those lists):<br>" + "<br>".join(lines) + "</p>")
    if not (main or side):
        return sb
    return sb + (f"<p style='color:{dim}'><b>Flex slots</b> (cards in 15-80% of "
            + " ".join(x for x in (opp, "lists", window) if x) + "; "
            f"staples above and new tech below that are not listed)<br>Main: {main or '&mdash;'}<br>Side: {side or '&mdash;'}</p>")


def side_card_lines(cards, top: int = 10) -> list:
    """["97% Wrath of the Skies x2", ...]: the most-run sideboard cards of an
    average-deck result, with the usual number of copies in the lists that run it."""
    cards = sorted((c for c in cards or [] if c.get("name")),
                   key=lambda c: (-(c.get("inclusion_rate") or 0), c["name"]))
    return [f"{c['name']}: {(c.get('inclusion_rate') or 0):.0%} of lists, "
            f"about {max(1, round(c.get('avg_qty_in') or 1))} each"
            for c in cards[:top]]


def builds_html(opp: str, lists, window: str, radius: float = 5, paper_first: bool = False,
                skipped: int = 0, plan_note=False) -> str:
    """The builds of an opposing deck (analysis.variants), each with the list at its
    centre -- a deck someone registered, never an average. "" when the lists do not
    form even one build (too few), so the caller falls back to one recent list."""
    from analysis.variants import group_variants, distinguishing_cards
    out = group_variants(lists, radius=radius)
    vs = out["variants"]
    if not vs:
        return ""
    paper = lambda ms: sum(1 for m in ms if not m.get("online"))
    paper_total = paper(lists)
    by_paper = paper_first and len(vs) > 1 and paper_total >= 5
    if by_paper:      # an RC is a paper event: the build paper players register comes first
        vs = sorted(vs, key=lambda v: -paper(v["members"]))
    as_main = lambda ms: [{"main": {n: q for q, n in (m.get("side") or [])}} for m in ms]
    dim = theme.TEXT_DIM
    rows = lambda cards: "<br>".join(f"{q} {n}" for q, n in cards)

    def deck_table(c):
        main = sorted(((n, card) for card, n in c["main"].items()), key=lambda t: (-t[0], t[1]))
        from analysis.finishes import finish_text
        place = (finish_text(c.get("placement"), c.get("event")) + " ").lstrip()
        return (f"<p style='color:{dim}'>{c.get('player') or 'unknown'}, {place}at "
                f"{c.get('event') or 'an event'} ({c.get('event_date') or 'undated'})</p>"
                f"<table cellspacing='0' cellpadding='0'><tr>"
                f"<td valign='top' style='padding-right:28px'><b>Main</b><br>{rows(main)}</td>"
                f"<td valign='top'><b>Sideboard</b><br>{rows(c.get('side') or []) or '&mdash;'}</td></tr></table>")

    def counts(v):
        on = sum(1 for m in v["members"] if m.get("online"))
        return f"{len(v['members'])} lists; paper {len(v['members']) - on} / online {on}"

    left = paper_total - sum(paper(v["members"]) for v in vs)
    unsettled = by_paper and left * 2 > paper_total
    cut = f"; {skipped} incomplete list{'s' if skipped != 1 else ''} left out" if skipped else ""
    parts = [f"<hr><h4 style='color:{theme.ACCENT}'>Builds of {opp} {window} ({out['total']} lists{cut})</h4>"]
    if plan_note and len(vs) > 1:
        # a plan is written against the archetype; these are different decks to board against
        # (ChatGPT check 14). `plan_note` = the build the plan names, or True for a plan that names none.
        if isinstance(plan_note, str):
            from html import escape
            parts.append(f"<p>Your plan is written for <b>{escape(plan_note)}</b>. It has not been checked "
                         "against the other builds below.</p>")
        else:
            parts.append(f"<p style='color:{theme.WARN}'>Your plan is for {opp} as a whole: it has not been "
                         "checked against these builds. The cards that set each build apart are listed below. "
                         "To name one: My Decks, Edit Plan, Their build.</p>")
    if unsettled:
        parts.append(f"<p style='color:{theme.WARN}'>Paper lists of {opp} are not settled: {left} of the "
                     f"{paper_total} fit no build below. The builds are mostly the online picture; "
                     "the most central paper list is at the end.</p>")
    elif by_paper:
        parts.append(f"<p style='color:{dim}'>Ordered by paper lists ({paper_total} of the {out['total']} "
                     "are from paper events): an RC is a paper event.</p>")
    if len(vs) == 1:
        parts.append(f"<p><b>One build: {vs[0]['share']:.0%} of the {out['total']} lists</b> are within "
                     f"{radius:g} maindeck cards of this list ({counts(vs[0])}).</p>" + deck_table(vs[0]["center"]))
    else:
        for i, v in enumerate(vs):
            others = [m for w in vs if w is not v for m in w["members"]]
            dc = distinguishing_cards(v["members"], others)
            tell = ("; ".join(f"{card} {a:.1f} (other builds {b:.1f})" for card, a, b in dc)
                    or "no card differs by a full copy on average")
            sd = distinguishing_cards(as_main(v["members"]), as_main(others))
            side = ("<br>Sideboard copies that set it apart: "
                    + "; ".join(f"{card} {a:.1f} (other builds {b:.1f})" for card, a, b in sd)) if sd else ""
            head = (f"{paper(v['members'])} of the {paper_total} paper lists, {v['share']:.0%} of all lists"
                    if by_paper else f"{v['share']:.0%} of lists")
            parts.append(f"<p><b>Build {'ABC'[i]}: {head}</b> ({counts(v)})<br>"
                         f"<span style='color:{dim}'>Average maindeck copies that set it apart: {tell}{side}</span></p>"
                         + deck_table(v["center"]))
    if out["outside"] >= 0.005:
        of_paper = f" ({left} of the {paper_total} paper lists)" if by_paper and left else ""
        parts.append(f"<p style='color:{dim}'>{out['outside']:.0%} of lists{of_paper} "
                     f"{'fit neither' if len(vs) == 2 else 'fit none of these' if len(vs) > 2 else 'are not this build'}"
                     f": more than {radius:g} maindeck cards from "
                     f"{'the list above' if len(vs) == 1 else 'every list above'}. "
                     "Each list shown is one somebody registered, not an average.</p>")
    if unsettled:
        pv = group_variants([m for m in lists if not m.get("online")], radius=radius,
                            min_lists=1, min_share=0, max_variants=1)["variants"][0]
        parts.append(f"<p><b>Most central paper list</b> ({len(pv['members'])} of the {paper_total} paper lists "
                     f"are within {radius:g} maindeck cards of it)</p>" + deck_table(pv["center"]))
    return "".join(parts)


def _current_lists(fmt: str, opp: str) -> tuple:
    """(complete lists, how many incomplete ones were left out, window words) of a deck:
    since the newest ban, else the last 8 weeks."""
    from datetime import date, timedelta
    from db.database import get_connection
    from analysis.variants import archetype_lists, complete
    since, window = date.today() - timedelta(weeks=8), "from the last 8 weeks"
    from analysis.tournament import newest_ban
    ban = newest_ban(fmt)
    if ban and ban[0] > since.isoformat():
        since = date.fromisoformat(ban[0]) + timedelta(days=1)
        window = f"since the {ban[0]} ban"
    with get_connection() as con:
        every = archetype_lists(con, fmt, opp, since)
    lists = complete(every)
    return lists, len(every) - len(lists), window


def current_build_names(fmt: str, opp: str) -> list:
    """Names to offer for "which build is this plan for"; [] on any failure."""
    try:
        from analysis.variants import build_names
        return build_names(_current_lists((fmt or "").lower(), opp)[0])
    except Exception:
        return []


def _builds_for(fmt: str, opp: str, has_plan=False) -> str:
    """builds_html() of the deck's current lists. `has_plan`: see builds_html's plan_note."""
    try:
        lists, skipped, window = _current_lists(fmt, opp)
        from analysis.win_rates import get_event_scope
        # the app is on "All events": lead with what paper players register
        return builds_html(opp, lists, window, paper_first=not get_event_scope(),
                           skipped=skipped, plan_note=has_plan)
    except Exception:
        return ""


def _opp_list_html(fmt: str, opp: str, has_plan=False) -> str:
    """The builds of the opposing deck, or one recent list when there are too few
    lists to group, to write the plan against."""
    built = _builds_for(fmt, opp, has_plan)
    if built:
        return built + _varies_html(fmt, opp, short=True)
    try:
        from datetime import date, timedelta
        from db.database import get_connection
        from analysis.gauntlet import representative_deck
        today = date.today()
        with get_connection() as con:
            d, _warn = representative_deck(con, fmt, opp, today - timedelta(days=28), today,
                                           today, allow_stale=True)
    except Exception:
        d = None
    dim = theme.TEXT_DIM
    if not d:
        return f"<p style='color:{dim}'>No decklist for {opp} in the database.</p>"
    rows = lambda cards: "<br>".join(f"{q} {n}" for q, n in cards)
    from analysis.finishes import finish_text
    place = (finish_text(d.get("placement"), d.get("event")) + " ").lstrip()
    return (f"<hr><h4 style='color:{theme.ACCENT}'>What {opp} is playing</h4>"
            f"<p style='color:{dim}'>{d.get('player') or 'unknown'}, {place}at "
            f"{d.get('event') or 'an event'} ({d.get('event_date') or 'undated'})</p>"
            f"<table cellspacing='0' cellpadding='0'><tr>"
            f"<td valign='top' style='padding-right:28px'><b>Main</b><br>{rows(d['main'])}</td>"
            f"<td valign='top'><b>Sideboard</b><br>{rows(d['side']) or '&mdash;'}</td></tr></table>"
            + _varies_html(fmt, opp))


def sideboard_use(sideboard, plans, field, my_archetype: str = "", norm=None) -> dict:
    """Is each sideboard card earning its slot against the field shown?
    {"cards": [(name, copies, decks it comes in against, share 0-1 of the field)],
     most used first; "unused": cards no complete plan brings in; "no_plan":
     [(archetype, share)] opposing decks without a complete plan, biggest first}.
    `sideboard` = {card: copies}; `field` = [(archetype, share)]; the mirror is left
    out and shares are of the WHOLE field (the listed decks are only part of it). A
    card counts once per opposing deck whichever of play / draw brings it in."""
    norm = norm or (lambda s: (s or "").strip().lower())
    mine = norm(my_archetype)
    rows = [(a, norm(a), sh or 0.0) for a, sh in field or [] if norm(a) != mine]
    tot = 1.0
    by_opp = {norm(p.get("opponent_archetype")): p for p in plans or [] if _plan_complete(p)}
    used = {}
    no_plan = []
    for name, key, sh in rows:
        p = by_opp.get(key)
        if not p:
            no_plan.append((name, sh / tot))
            continue
        for card in {_parse_card(e)[0] for k in ("play_in", "draw_in") for e in (p.get(k) or [])}:
            n, s = used.get(card.lower(), (0, 0.0))
            used[card.lower()] = (n + 1, s + sh / tot)
    cards = sorted(((c, q, *used.get(c.lower(), (0, 0.0))) for c, q in (sideboard or {}).items()),
                   key=lambda t: (-t[3], t[0]))
    return {"cards": [t for t in cards if t[2]], "unused": [t[0] for t in cards if not t[2]],
            "no_plan": sorted(no_plan, key=lambda t: -t[1])}


def sideboard_use_html(use: dict, deck_name: str = "") -> str:
    """The plan pane's content before an opponent is picked; "" with nothing to say."""
    if not use or not (use["cards"] or use["unused"]):
        return ""
    dim = theme.TEXT_DIM
    if not use["cards"]:        # no complete plan at all: fifteen card names would be noise
        return (f"<h4 style='color:{theme.ACCENT}'>Is the sideboard earning its slots?</h4>"
                f"<p style='color:{theme.WARN}'>{deck_name} has no complete sideboard plan yet.</p>"
                f"<p style='color:{dim}'>Add plans in My Decks (select the deck, SB plans section). This pane "
                "then shows how much of the field each sideboard card is brought in against, and which "
                "cards no plan uses.</p>"
                f"<p style='color:{dim}'>Pick a row on the left for that opponent's current lists.</p>")
    out = [f"<h4 style='color:{theme.ACCENT}'>Is the sideboard earning its slots?</h4>",
           f"<p style='color:{dim}'>{deck_name}: each sideboard card and how much of the field shown "
           "on the left your complete plans bring it in against.</p>"]
    if use["cards"]:
        out.append("<p>" + "<br>".join(
            f"{c} x{q}: in against {n} deck{'s' if n != 1 else ''}, {sh:.0%} of the field"
            for c, q, n, sh in use["cards"]) + "</p>")
    if use["unused"]:
        out.append(f"<p style='color:{theme.WARN}'>No complete plan brings in: "
                   + ", ".join(use["unused"]) + "</p>")
    if use["no_plan"]:
        out.append(f"<p style='color:{dim}'>No complete plan yet against: "
                   + ", ".join(f"{a} {sh:.0%}" for a, sh in use["no_plan"]) + "</p>")
    out.append(f"<p style='color:{dim}'>Pick a row on the left for that opponent's plan and current lists.</p>")
    return "".join(out)


_ENV_LABELS = {"ranked-bo3": "Arena ranked Bo3", "ranked-bo1": "Arena ranked Bo1",
               "unranked": "Arena unranked", "limited": "Arena limited", "other": "Arena other"}


def match_env(source: str, event_name: str) -> str:
    """Where a logged match was played: "Paper / manual", "MTGO", or the Arena queue
    (same categories as the Match History tab)."""
    source = (source or "").lower()
    if source == "manual":
        return "Paper / manual"
    if source.startswith("mtgo"):
        return "MTGO"
    if source.startswith("mtga"):
        from analysis.auto_save_deck import classify_event
        return _ENV_LABELS.get(classify_event(event_name or ""), "Arena other")
    return "Other"


def env_split(matches) -> dict:
    """{environment: (wins, losses)} for match_log rows, most matches first."""
    out = {}
    for m in matches or []:
        env = match_env(m.get("source"), m.get("event_name"))
        w, l = out.get(env, (0, 0))
        out[env] = (w + (m.get("result") == "win"), l + (m.get("result") == "loss"))
    return dict(sorted(out.items(), key=lambda kv: -sum(kv[1])))


def env_note(split: dict, format_name: str = "") -> tuple:
    """(short note for the cell, tooltip) about where a deck's matches were played.
    The note is "" when any were paper; an RC is paper Bo3."""
    if not split:
        return "", ""
    tip = "Where these were played: " + ", ".join(f"{e} {w}-{l}" for e, (w, l) in split.items()) + "."
    if "Paper / manual" in split:
        return "", tip
    arena = [e for e in split if e.startswith("Arena")]
    note = ("Arena Bo1 only" if arena and all(e == "Arena ranked Bo1" for e in split) else
            "Arena only" if len(arena) == len(split) else
            "MTGO only" if set(split) == {"MTGO"} else "online only")
    tip += "\nNone on paper: an RC is paper best-of-three."
    if arena and (format_name or "").lower() in ("modern", "legacy", "pauper", "vintage", "premodern"):
        tip += (f"\nArena has no {format_name.capitalize()} queue: these matches are probably another "
                "format filed under this one (a known import problem, waiting on the owner).")
    return note, tip


def plan_coverage(field, plans, my_archetype: str = "", norm=None) -> tuple:
    """(decks with a complete plan, decks listed, share of the WHOLE field those
    planned-for decks are, 0-1) for one saved deck. `field` = [(archetype, share)] as the opponent table
    shows it; the deck's own archetype (the mirror) is left out, as it is there."""
    norm = norm or (lambda s: (s or "").strip().lower())
    mine = norm(my_archetype)
    done = {norm(p.get("opponent_archetype")) for p in plans or [] if _plan_complete(p)}
    rows = [(norm(a), sh or 0.0) for a, sh in field or [] if norm(a) != mine]
    hit = [(a, sh) for a, sh in rows if a in done]
    return len(hit), len(rows), sum(sh for _, sh in hit)


ARENA_FORMATS = ("standard",)      # formats with a real Arena queue: Bo3 ranked there is testing


def tested_coverage(field, matches, my_archetype: str = "", norm=None, format_name: str = "") -> tuple:
    """(decks played against, decks listed, share of the WHOLE field those decks are,
    [(untested deck, share)] for untested decks at 5% of the field or more). `matches`
    = the deck's match_log rows since the ban; only paper and MTGO count -- Arena has
    no Modern queue and is not the event's environment. A plan says a deck is
    prepared for; this says what it has actually been played against."""
    norm = norm or (lambda s: (s or "").strip().lower())
    mine = norm(my_archetype)
    envs = ("Paper / manual", "MTGO") + (
        ("Arena ranked Bo3",) if (format_name or "").lower() in ARENA_FORMATS else ())
    played = {norm(m.get("opp_deck")) for m in matches or []
              if m.get("opp_deck") and match_env(m.get("source"), m.get("event_name")) in envs}
    rows = [(a, norm(a), sh or 0.0) for a, sh in field or [] if norm(a) != mine]
    hit = [r for r in rows if r[1] in played]
    return (len(hit), len(rows), sum(r[2] for r in hit),
            [(a, sh) for a, k, sh in rows if k not in played and sh >= 0.05])


def robustness(fields: dict, plans, matches, my_archetype: str = "", norm=None,
               format_name: str = "", top: int = 5, min_diff: float = 2.0) -> dict:
    """Does a deck's preparation hold if the event's field is not the one expected?
    `fields` = {label: [(archetype, share 0-1)]}, the first being the field the screen
    shows. Returns {"per": [(label, plans share, tested share)], "always_untested":
    decks in the top `top` of EVERY field never played against, "moves": [(deck,
    low %, high %)] for decks whose share differs by `min_diff`+ points between
    fields that list them, biggest gap first, at most 3}. {} with under two fields.
    Coverage is plan_coverage() / tested_coverage() per field, so the first entry
    equals the numbers the table already shows."""
    fields = {k: v for k, v in (fields or {}).items() if v}
    if len(fields) < 2:
        return {}
    norm = norm or (lambda s: (s or "").strip().lower())
    mine = norm(my_archetype)
    per = [(label, plan_coverage(f, plans, my_archetype, norm)[2],
            tested_coverage(f, matches, my_archetype, norm, format_name)[2]) for label, f in fields.items()]
    tops, shares, names = [], {}, {}
    for f in fields.values():
        rows = sorted(((norm(a), a, sh or 0.0) for a, sh in f if norm(a) != mine), key=lambda r: -r[2])
        tops.append([k for k, _a, _s in rows[:top]])
        for k, a, sh in rows:
            names.setdefault(k, a)
            shares.setdefault(k, []).append(sh * 100)
    common = [k for k in tops[0] if all(k in t for t in tops[1:])]
    untested = [names[k] for k in common
                if not tested_coverage([(names[k], 1.0)], matches, my_archetype, norm, format_name)[0]]
    moves = sorted(((names[k], min(v), max(v)) for k, v in shares.items()
                    if len(v) > 1 and max(v) - min(v) >= min_diff), key=lambda m: m[1] - m[2])
    return {"per": per, "always_untested": untested, "moves": moves[:3]}


def robustness_text(rb: dict) -> tuple:
    """(short second line for the plans cell, full tooltip) for robustness(); ("", "") when empty."""
    if not rb:
        return "", ""
    per = rb["per"]
    short = "if the field differs: " + ", ".join(f"{p:.0%} ({label})" for label, p, _t in per[1:])
    tip = ["Would this preparation hold if the event's field is not the one shown?",
           "Plans cover: " + "  /  ".join(f"{p:.0%} ({label})" for label, p, _t in per),
           "Played against (paper / MTGO since the ban): " + "  /  ".join(f"{t:.0%} ({label})" for label, _p, t in per)]
    if rb["always_untested"]:
        tip.append("Top-5 in every one of these fields and never played against: " + ", ".join(rb["always_untested"]))
    if rb["moves"]:
        tip.append("Shares that differ most between them: "
                   + ", ".join(f"{d} {lo:.1f}-{hi:.1f}%" for d, lo, hi in rb["moves"]))
    return short, "\n".join(tip)


def tested_text(tc) -> tuple:
    """(short text, tooltip) for tested_coverage()."""
    n, of, share, open_ = tc
    if not of:
        return "", ""
    short = (f"tested vs {n} of {of} decks \u00b7 {share:.0%} of the field" if n
             else "not tested on paper or MTGO since the ban")
    tip = ("Decks in the field below this deck has been played against since the ban, on paper or "
           "MTGO (Arena does not count), and the share of the whole field they are.\n"
           "A sideboard plan is preparation; this is testing.")
    if open_:
        tip += "\nUntested, 5% of the field or more: " + ", ".join(f"{a} {sh:.0%}" for a, sh in open_) + "."
    return short, tip


from analysis.tournament import SMALL_SAMPLE     # 20 matches; fewer is marked "too few"
PREPARED_SHARE = 0.30   # complete plans against this much of the field = "prepared"
TESTED_SHARE = 0.10     # paper / MTGO matches against this much of the field = "tested"


def deck_status(plans_cov, tested) -> str:
    """Plain words for where a candidate deck stands (ChatGPT check 14): plans are
    preparation, matches are testing, and neither says the deck is the best one."""
    p = (plans_cov or (0, 0, 0.0))[2]
    t = tested[2] if tested else 0.0
    prep = "prepared" if p >= PREPARED_SHARE else "partly prepared" if p > 0 else "unprepared"
    return f"{prep}, {'tested' if t >= TESTED_SHARE else 'untested'}"


def top_untested(tested, n: int = 3) -> str:
    """"Izzet Affinity 10%, Boros Energy 9%, Eldrazi Tron 9%": the biggest field decks
    (5% or more) this deck has no paper or MTGO match against since the ban."""
    open_ = sorted((tested[3] if tested else []), key=lambda t: -t[1])[:n]
    return ", ".join(f"{a} {sh:.0%}" for a, sh in open_)


def coverage_text(cov, paper: bool = False) -> str:
    """"3 of 11 decks - 25% of the field" / "none of 11 decks". `paper`: the field
    shown is posted paper decklists (top finishers), so say that, not "the field"."""
    n, of, share = cov
    if not of:
        return "\u2014"
    what = "published paper lists" if paper else "the field"
    return f"none of {of} decks" if not n else f"{n} of {of} decks \u00b7 {share:.0%} of {what}"


def plan_issues(plan: dict, mainboard: dict, sideboard: dict) -> list:
    """What is mechanically wrong with one sideboard plan against the saved 75:
    a card taken out that is not in the main deck (or more copies than it has), a
    card brought in that is not in the sideboard (or more copies than it has), or
    unequal counts in and out. Names compare case-insensitively. [] = sound.
    It says nothing about whether the plan is GOOD -- only that it can be done."""
    def low(d):
        out = {}
        for k, v in (d or {}).items():
            out[str(k).strip().lower()] = out.get(str(k).strip().lower(), 0) + int(v or 0)
        return out
    main, side = low(mainboard), low(sideboard)
    issues = []
    for label, kin, kout in (("play", "play_in", "play_out"), ("draw", "draw_in", "draw_out")):
        cin, cout = {}, {}
        for key, bucket in ((kin, cin), (kout, cout)):
            for e in plan.get(key) or []:
                name, q = _parse_card(e)
                bucket[name] = bucket.get(name, 0) + int(q or 1)
        if label == "draw" and (cin, cout) == seen:
            continue                    # same as on the play: say it once
        seen = (cin, cout)
        where = "" if label == "play" and (plan.get("draw_in") or []) == (plan.get("play_in") or []) \
            and (plan.get("draw_out") or []) == (plan.get("play_out") or []) else f" (on the {label})"
        for name, q in cout.items():
            have = main.get(name.strip().lower(), 0)
            if not have:
                issues.append(f"takes out {name}, which is not in the main deck{where}")
            elif q > have:
                issues.append(f"takes out {q} {name}, the main deck has {have}{where}")
        for name, q in cin.items():
            have = side.get(name.strip().lower(), 0)
            if not have:
                issues.append(f"brings in {name}, which is not in the sideboard{where}")
            elif q > have:
                issues.append(f"brings in {q} {name}, the sideboard has {have}{where}")
        n_in, n_out = sum(cin.values()), sum(cout.values())
        if n_in != n_out and (n_in or n_out):
            issues.append(f"{n_in} in but {n_out} out{where}")
    return issues


def plans_issues(plans, mainboard: dict, sideboard: dict) -> list:
    """[(opponent, [issue, ...])] for the plans that cannot be carried out as written."""
    out = []
    for p in plans or []:
        iss = plan_issues(p, mainboard, sideboard)
        if iss:
            out.append((p.get("opponent_archetype") or "?", iss))
    return out


def _plan_complete(plan: dict) -> bool:
    """Cards in == cards out, and at least one, on the play (and on the draw if given)."""
    n = lambda key: sum(_parse_card(e)[1] for e in (plan.get(key) or []))
    if not n("play_in") or n("play_in") != n("play_out"):
        return False
    return n("draw_in") == n("draw_out")


def _shrunk(r: dict) -> float:
    """Matchup win rate pulled toward 50% by 20 pseudo-matches: 14% off 7 matches
    reads 41%, 44% off 350 reads 44%. No cutoff where a number starts to count."""
    n = r.get("real_sample") or 0
    if r["real_wr"] is None or n <= 0:
        return 0.5
    return (r["real_wr"] * n + 10) / (n + 20)


def ev_range(r: dict) -> float:
    """Half-width (0-1) of a field-weighted win rate from analysis.deck_ev: each
    matchup's 95% Wilson half-width (0.20 for a matchup with no data), weighted by
    field share and combined as independent errors; the no-data share counts as
    one block, since everything unknown can be wrong the same way."""
    from analysis.wilson import wilson_bounds
    tot = sum(x["share"] for x in r["rows"]) or 1.0
    acc = blind = 0.0
    for x in r["rows"]:
        n = x.get("sample_n") or 0
        if x.get("source") == "mirror":
            continue
        if x.get("source") == "thin":   # on file but counted as 50%: as unknown as a guess
            n = 0
        if n:
            lo, hi = wilson_bounds(round(x["pre_board_wr"] * n), n)
            half = (hi - lo) / 2
            acc += (x["share"] / tot * half) ** 2
        else:
            blind += x["share"] / tot
    # The decks too rare to be modelled row by row are unknown too (the rows above
    # cover only the modelled slice: 72% "field with data" read as +/-2).
    if r.get("observed_share") is not None:
        blind = max(blind, 1.0 - r["observed_share"])
    return (acc + (0.20 * blind) ** 2) ** 0.5


def _priority(r: dict) -> float:
    """How much an hour against this deck is worth: field share, scaled up when
    the matchup is bad, there is no sideboard plan, or you have barely played it."""
    if r.get("pre_ban"):
        # The matchup numbers are mostly the format as it was before the ban: they
        # stay on screen as history but do not rank anything. What counts is how
        # much of the field the deck is now, the plan, and your own post-ban matches.
        return (r["meta_share"] * (1.0 if r["has_plan"] else 1.5)
                * (1.3 if _since_n(r) < 5 else 1.0))
    wr = _shrunk(r)
    return (r["meta_share"] * (1.5 - wr) * (1.0 if r["has_plan"] else 1.5)
            * (1.3 if (r["p_n"] or 0) < 5 else 1.0))


def _since_n(r: dict) -> int:
    """Your own matches against this deck since the newest ban."""
    return sum(r.get("p_since") or (0, 0))


def _why(r: dict, skip=()) -> str:
    """The reasons a row ranks where it does; `skip` = reasons already stated once
    for the whole table (see common_reasons). The field share is always given."""
    bits = _why_bits(r)
    if skip:    # the shared reasons are above the table and the share is the Meta % column
        return " \u00b7 ".join(b for b in bits[1:] if b not in skip)
    return " \u00b7 ".join(bits)


def common_reasons(rows) -> list:
    """Reasons (other than the field share) that EVERY row carries, in order, when
    there are at least three rows: eleven lines each ending "no plan - no matches
    of yours since the ban" say one thing eleven times."""
    if len(rows) < 3:
        return []
    per_row = [_why_bits(r)[1:] for r in rows]
    return [b for b in per_row[0] if all(b in bits for bits in per_row[1:])]


def common_reasons_text(rows) -> str:
    """One line for above the table, or ""."""
    common = common_reasons(rows)
    if not common:
        return ""
    tail = " Ordered by field share." if all(r.get("pre_ban") for r in rows) else ""
    return "Every opposing deck below: " + " \u00b7 ".join(common) + "." + tail


def _why_bits(r: dict) -> list:
    bits = [f"{r['meta_share']:.0%} of field"]
    if r.get("pre_ban"):
        if not r["has_plan"]:
            bits.append("plan unfinished" if r.get("draft") else "no plan")
        n = _since_n(r)
        if n < 5:
            bits.append("no matches of yours since the ban" if not n
                        else f"{n} of your matches since the ban")
        return bits
    if _shrunk(r) < 0.47:
        # 44% over 200 matches still reaches 50%: likely bad, not established
        from analysis.tournament import matchup_edge
        sure = matchup_edge(r.get("real_wr"), r.get("real_sample") or 0) == "behind" \
            if r.get("real_wr") is not None else False
        bits.append("bad matchup" if sure else "likely bad matchup")
    if not r["has_plan"]:
        bits.append("plan unfinished" if r.get("draft") else "no plan")
    if (r["p_n"] or 0) < 5:
        bits.append("never played" if not r["p_n"] else f"{r['p_n']} of your matches")
    return bits


def prep_summary_markdown(deck: str, fmt: str, rows: list, above: str = "", reg=None, today: str = "") -> str:
    """The Prep Checklist as one Markdown page to print or paste. Pure: built from
    the rows the tab already shows (`rows` = opponent table, `reg` = this deck's
    row of the deck table), so it cannot say something the screen does not."""
    def pct(x):
        return "--" if x is None else f"{x:.0%}"
    out = [f"# RC prep summary: {deck} ({fmt})", ""]
    if today:
        out += [f"Written {today}.", ""]
    # a file has no tooltips: drop the screen's pointer to one
    notes = [ln.replace(" (hover for more)", "").replace(" Dashboard switch: All events / Paper / Online.", "")
             .replace(" Click its row for the plan and a current list.", "")
             for ln in above.splitlines() if ln.strip()]      # screen hints mean nothing on paper
    out += [f"> {ln}" for ln in notes] + ([""] if notes else [])
    reg = reg or {}
    key = lambda s: (s or "").strip().lower()
    always = list((reg.get("robust") or {}).get("always_untested") or [])
    top = {key(a) for a in always}
    out += ["## Opposing decks, most urgent first", "",
            "Shares are of published decklists (top finishers), not of everyone who entered.", "",
            "| Opponent | Field | Results (matches) | Your record | Plan | Status |",
            "|---|---|---|---|---|---|"]
    for r in rows:
        n = r.get("real_sample") or 0
        res = "no results" if not n or r.get("real_wr") is None else f"{pct(r['real_wr'])} ({n:,})"
        if 0 < n < SMALL_SAMPLE:
            res += ", too few"
        if n and r.get("pre_ban"):
            res += ", mostly pre-ban"
        own = f"{pct(r.get('p_wr'))} ({r['p_n']})" if r.get("p_n") else "none"
        if r.get("p_n") and r.get("pre_ban"):
            ws, ls = r.get("p_since") or (0, 0)
            own += f", since the ban {ws}-{ls}"
        plan = "draft" if r.get("draft") else "yes" if r.get("has_plan") else "no"
        out.append(f"| {r['opp']} | {r['meta_share'] * 100:.1f}% | {res} | {own} | {plan} | {row_status(r, top)[0]} |")
    out += ["", "Status: PLAN SET = plan saved, not tested (results are mostly pre-ban, so nothing says "
            "winnable or tough); READY = plan and a winnable matchup; PLAN = plan, but a tough matchup; "
            "GAP = no plan against 5% of the field or more, or against a deck that is top-5 in every "
            "field reading; LOW PRIO = no plan, under 5%."]
    gaps = [r for r in rows if row_status(r, top)[0] == "GAP"]
    if gaps:
        out += ["", "## Build a plan first", ""]
        out += [f"- [ ] {r['opp']} ({r['meta_share'] * 100:.1f}% of the field"
                + (", top-5 in every field reading" if key(r["opp"]) in top else "") + ")" for r in gaps]
    if always:
        out += ["", "## Play against first (top-5 in every field reading, never played)", ""]
        out += [f"- [ ] {a}" for a in always]
    planned = [r for r in rows if r.get("has_plan") and r.get("plan")]
    if planned:
        broken = {key(o) for o, _i in reg.get("plan_issues") or []}
        out += ["", "## Sideboard plans", ""]
        for r in planned:
            p = r["plan"]

            def side(k, p=p):
                tot = {}        # plans are stored one entry per copy: print "4 Thoughtseize"
                for n, q in (_parse_card(c) for c in p.get(k) or []):
                    tot[n] = tot.get(n, 0) + q
                return ", ".join(f"{q} {n}" for n, q in tot.items()) or "nothing"
            play = f"in {side('play_in')} / out {side('play_out')}"
            draw = f"in {side('draw_in')} / out {side('draw_out')}"
            out.append(f"**vs {r['opp']}**"
                       + (" (cannot be done as written, see below)" if key(r["opp"]) in broken else ""))
            if draw == play or not (p.get("draw_in") or p.get("draw_out")):
                out.append(f"- Play and draw: {play}")
            else:
                out += [f"- Play: {play}", f"- Draw: {draw}"]
            if p.get("notes"):
                out.append(f"- Note: {p['notes']}")
            out.append("")
        out.pop()
    if reg.get("plan_issues"):
        out += ["", "## Plans that cannot be done with the saved 75", ""]
        out += [f"- vs {o}: " + "; ".join(i) for o, i in reg["plan_issues"]]
    cov, tip = reg.get("plans_cov"), robustness_text(reg.get("robust") or {})[1]
    if cov or tip:
        out += ["", "## How far the preparation reaches", ""]
        if cov:
            out.append("- " + deck_status(cov, reg.get("tested")) + ": "
                       + coverage_text(cov, paper=bool(reg.get("paper_field"))))
        out += [f"- {ln}" for ln in tip.splitlines()]
    return "\n".join(out) + "\n"


def _wr_item(wr, sample) -> QTableWidgetItem:
    """Return a QTableWidgetItem showing WR + sample, colored by favorability."""
    if wr is None or sample <= 0:
        item = QTableWidgetItem("—")
        item.setForeground(QColor(theme.TEXT_OFF))
    else:
        pct = round(wr * 100, 1)
        item = QTableWidgetItem(f"{pct:.0f}%  ({sample})")
        item.setForeground(theme.edge_fg(wr, sample))
        if sample < 20:      # 20% (5) in bright red read as a verdict
            item.setToolTip(f"Only {sample} matches: too few to lean on.")
    item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
    return item


def _played(r: dict) -> int:
    """Own matches against this deck that count as testing the current format:
    since the newest ban when there is one, else all of them."""
    return sum(r["p_since"]) if r.get("p_since") is not None else int(r.get("p_n") or 0)


def session_header_html(r: dict, top_everywhere=()) -> str:
    """The top of the practice card for one opponent: status and why, how much of the
    field it is, what the results say and how far they can be trusted, the player's
    own testing, and what is still open. Built from the opponent-table row only."""
    label, why = row_status(r, top_everywhere)
    n = r.get("real_sample") or 0
    if not n or r.get("real_wr") is None:
        res = "no tournament results on file"
    else:
        res = (f"{r['real_wr']:.0%} over {n:,} matches"
               + (", too few to lean on" if n < SMALL_SAMPLE else "")
               + (", mostly pre-ban" if r.get("pre_ban") else ""))
    since = " since the ban" if r.get("p_since") is not None else ""
    played = _played(r)
    if played and r.get("p_since") is not None:
        mine = f"you are {r['p_since'][0]}-{r['p_since'][1]} against it since the ban"
    elif played:
        mine = f"you have {played} logged matches against it"
    else:
        mine = f"not played{since}"
    todo = []
    if not r.get("has_plan"):
        todo.append("finish the sideboard plan" if r.get("draft") else "write a sideboard plan")
    if not played:
        todo.append(f"play it{since}")
    dim = theme.TEXT_DIM
    return (f"<p style='margin:0 0 8px 0;'><b>{label}</b> &middot; {r['meta_share'] * 100:.1f}% of the field"
            f" &middot; {res} &middot; {mine}.<br><span style='color:{dim};'>{why}</span><br>"
            + (f"<b>Still open:</b> {'; '.join(todo)}." if todo else "<b>Nothing open:</b> plan saved and played.")
            + "</p>")


def next_to_test(rows, top_everywhere=()) -> str:
    """One line for above the table: the first opponent, in the table's order, that is
    a GAP or has a plan nobody has tried (PLAN SET) and has not been played. "" if none."""
    for r in rows or []:
        if row_status(r, top_everywhere)[0] in ("GAP", "PLAN SET") and not _played(r):
            since = " since the ban" if r.get("p_since") is not None else ""
            what = "plan saved" if r.get("has_plan") else "plan unfinished" if r.get("draft") else "no plan yet"
            return (f"Test next: {r['opp']} -- {what}, not played{since} "
                    f"({r['meta_share'] * 100:.1f}% of the field). Click its row for the plan and a current list.")
    return ""


def row_status(r: dict, top_everywhere=()) -> tuple:
    """_readiness(), except that a deck with no plan is a GAP even under 5% when it
    is in `top_everywhere` (lower-case names): top-5 however the field is read and
    never played against. One field's share is not the only measure of exposure."""
    label, why = _readiness(r)
    if label == "LOW PRIO" and r["opp"].strip().lower() in top_everywhere:
        return "GAP", (f"{'Sideboard plan unfinished' if r.get('draft') else 'No SB plan'}. Only {r['meta_share'] * 100:.1f}% of the field shown, but in the top 5 of "
                       "every reading of the field (this one, events with 8+ lists, all events) and never "
                       "played against.")
    return label, why


def _readiness(r: dict) -> tuple:
    """Return (label, tooltip) — READY / PLAN / GAP / LOW PRIO."""
    has_plan = r["has_plan"]
    meta_share = r["meta_share"]
    real_wr = r["real_wr"]

    # Use real WR if available, else personal WR
    wr = real_wr if real_wr is not None else r["p_wr"]

    if has_plan:
        if r.get("pre_ban"):
            # after a ban the matchup number is history: it cannot say winnable or
            # tough, and a saved plan is not a tested one
            n = _since_n(r)
            return "PLAN SET", ("Sideboard plan saved. "
                                + (f"{n} of your matches against it since the ban." if n
                                   else "Not played against since the ban.")
                                + " The matchup number is mostly pre-ban, so it does not say winnable or tough.")
        if wr is None or wr >= 0.45:
            return "READY", "SB plan exists; matchup is winnable."
        return "PLAN", (f"SB plan exists but the matchup is tough "
                         f"({round(wr * 100)}% WR). Review the plan.")
    # No plan (or one that is started: cards in and cards out do not match yet)
    lead = "Sideboard plan unfinished" if r.get("draft") else "No SB plan"
    if meta_share >= 0.05:
        return "GAP", (f"{lead} — {round(meta_share * 100, 1)}% of the "
                       f"field. High priority to {'finish it' if r.get('draft') else 'build one'}.")
    return "LOW PRIO", (f"{lead}, but only {round(meta_share * 100, 1)}% "
                        f"of the field. Low priority.")


def _format_plan_html(plan: dict, opponent: str) -> str:
    """Render an SB plan as HTML with IN/OUT lists for play + draw."""
    difficulty = plan.get("difficulty", "")
    notes = plan.get("notes", "")
    play_in = plan.get("play_in", []) or []
    play_out = plan.get("play_out", []) or []
    draw_in = plan.get("draw_in", []) or []
    draw_out = plan.get("draw_out", []) or []

    def _list(cards, color):
        if not cards:
            return f"<i style='color:{theme.TEXT_DIM};'>(none)</i>"
        return "".join(
            f"<div style='color:{color};'>{qty}× {name}</div>"
            for name, qty in _summed(cards)
        )

    lines = [
        f"<h3 style='color:{theme.ACCENT};margin:0 0 6px 0;'>vs {opponent}</h3>",
    ]
    if difficulty:
        lines.append(f"<p><b>Difficulty:</b> {difficulty}</p>")
    if plan.get("opp_build"):
        from html import escape
        lines.append(f"<p><b>Their build:</b> {escape(plan['opp_build'])}</p>")
    if notes:
        lines.append(f"<p style='color:{theme.TEXT_DIM};'>{notes}</p>")
    lines.extend([
        f"<h4 style='color:{theme.TEXT};margin:10px 0 4px 0;'>On the Play</h4>",
        f"<p style='color:{theme.OK};font-weight:bold;margin:2px 0;'>IN:</p>",
        _list(play_in, theme.OK),
        f"<p style='color:{theme.ERR};font-weight:bold;margin:6px 0 2px 0;'>OUT:</p>",
        _list(play_out, theme.ERR),
        f"<h4 style='color:{theme.TEXT};margin:10px 0 4px 0;'>On the Draw</h4>",
        f"<p style='color:{theme.OK};font-weight:bold;margin:2px 0;'>IN:</p>",
        _list(draw_in, theme.OK),
        f"<p style='color:{theme.ERR};font-weight:bold;margin:6px 0 2px 0;'>OUT:</p>",
        _list(draw_out, theme.ERR),
    ])
    return "".join(lines)


def _summed(cards) -> list:
    """[(name, copies)] in first-seen order: plans are stored one entry per copy."""
    tot = {}
    for name, qty in (_parse_card(c) for c in cards or []):
        tot[name] = tot.get(name, 0) + qty
    return list(tot.items())


def _parse_card(entry):
    """SB plan card entries can be 'Card Name' or {'name', 'qty'} dicts."""
    if isinstance(entry, dict):
        return entry.get("name", "?"), entry.get("qty", 1)
    return str(entry), 1
