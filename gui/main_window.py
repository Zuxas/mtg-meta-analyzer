"""
Main application window.

Startup flow:
  1. Check DB for event count.
  2. If < MIN_EVENTS (50): show SetupWizard first.
  3. Otherwise: load dashboard directly and run QuickScrapeWorker in background
     to pull any new events since last run.

Theme: personal website design system — see gui/theme.py
"""
import os

from PyQt6.QtWidgets import (
    QMainWindow, QTabWidget, QStatusBar, QLabel, QApplication,
    QVBoxLayout, QHBoxLayout, QFrame, QWidget, QPushButton,
    QButtonGroup,
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QPixmap, QKeySequence, QShortcut

from gui.tabs.dashboard         import DashboardTab
from gui.tabs.deck_analyzer     import DeckAnalyzerTab
from gui.tabs.search            import SearchTab
from gui.tabs.charts            import ChartsTab
from gui.tabs.predictions       import PredictionsTab
from gui.tabs.settings          import SettingsTab
from gui.tabs.knowledge_base    import KnowledgeBaseTab
from gui.tabs.ask_claude        import AskClaudeTab
from gui.tabs.set_analysis      import SetAnalysisTab
from gui.tabs.tournament_prep   import TournamentPrepTab
from gui.tabs.puzzles           import PuzzlesTab
from gui.tabs.heatmap_tab       import HeatmapTab
from gui.tabs.ladder_meta       import LadderMetaTab
from gui.tabs.my_decks          import MyDecksTab
from gui.tabs.match_log         import MatchLogTab
from gui.tabs.simulate          import SimulateTab
from gui.tabs.calibration       import CalibrationTab
from gui.worker_threads    import QuickScrapeWorker, _count_events
from gui.state import UIState
from gui.state_keys import (
    LAST_ACTIVE_TAB_PATH, GLOBAL_FORMAT, PALETTE_RECENTS,
    UI_LEVEL, DASH_BANNER_DISMISSED, WINDOW_GEOMETRY, WINDOW_MAXIMIZED,
)
from gui.widgets.palette_registry import PaletteRegistry
from gui.widgets.command_palette import CommandPalette
from gui.widgets._palette_actions import (
    register_all as _palette_register_all,
    register_card_entries as _palette_register_card_entries,
)
import gui.theme as theme

MIN_EVENTS = 50

# Header "reload this tab from the DB" button label. Named "Reload Tab" (not
# "Refresh") so this always-visible global control never collides with a
# tab's own "Refresh" button (e.g. Dashboard's filter-row Refresh, which
# re-runs the query using the tab's selected filters) -- GR-5 disambiguation.
# Kept as a module-level constant so it's testable without constructing the
# full MainWindow (heavy: DB, workers, Win32 hotkeys, MTGA log watcher).
HEADER_RELOAD_LABEL = "↻ Reload Tab"

# Sub-tab labels hidden in Basic mode (Pro-only surfaces). META carries
# LADDER / SIMULATE / PREDICTIONS / CALIBRATION; HYPOTHESES lives inside
# the Tournament Prep inner tab widget.
_PRO_TAB_LABELS = frozenset(
    {"LADDER", "SIMULATE", "PREDICTIONS", "CALIBRATION", "HYPOTHESES"}
)


def _clamp_rect_to_screens(x: int, y: int, w: int, h: int, screens=None):
    """Clamp a restored window rect to the union of every connected
    screen's available (taskbar-safe) geometry.

    Returns a clamped ``(x, y, w, h)`` tuple, or ``None`` if the rect has
    zero overlap with every connected screen -- the caller should
    maximize instead in that case, since the monitor this rect was saved
    on may have been disconnected (unplugged, laptop undocked, resolution
    changed) since it was persisted.

    `screens` is an injectable list of objects exposing
    ``availableGeometry() -> QRect`` (real ``QScreen`` instances via
    ``QGuiApplication.screens()`` by default). Tests pass lightweight
    fakes instead of monkeypatching Qt's own static method.
    """
    from PyQt6.QtCore import QRect

    if screens is None:
        from PyQt6.QtGui import QGuiApplication
        screens = QGuiApplication.screens()
    if not screens:
        return (x, y, w, h)  # nothing to validate against -- leave as-is

    rect = QRect(x, y, w, h)
    virtual = screens[0].availableGeometry()
    for screen in screens[1:]:
        virtual = virtual.united(screen.availableGeometry())

    if not virtual.intersects(rect):
        return None  # fully off-screen -- caller falls back to maximize

    # Nudge the rect fully inside the virtual desktop bounds (handles a
    # rect that's partially, not fully, off-screen -- e.g. a monitor that
    # shrank resolution rather than one that disappeared entirely).
    clamped = QRect(rect)
    if clamped.right() > virtual.right():
        clamped.moveRight(virtual.right())
    if clamped.bottom() > virtual.bottom():
        clamped.moveBottom(virtual.bottom())
    if clamped.left() < virtual.left():
        clamped.moveLeft(virtual.left())
    if clamped.top() < virtual.top():
        clamped.moveTop(virtual.top())
    return (clamped.x(), clamped.y(), clamped.width(), clamped.height())


def _restore_window_geometry(window, ui_state, screens=None) -> None:
    """Restore the window to its last-saved geometry/maximized state.

    First-ever launch (neither key has ever been persisted) opens
    maximized -- this is what keeps the dashboard filter row and Win Rate
    archetype column from truncating at the 1200x700 default size.
    Subsequent launches restore whatever geometry and maximized flag the
    window had when the user last closed it -- unless the persisted rect
    no longer overlaps any connected screen (see _clamp_rect_to_screens),
    in which case the window maximizes on the current primary screen
    instead of opening off-screen and unreachable.

    Pure function of (window, ui_state) so it's testable against a bare
    QMainWindow without constructing the full app-specific MainWindow.
    `screens` is test-only dependency injection -- see
    _clamp_rect_to_screens.
    """
    geom = ui_state.get(WINDOW_GEOMETRY)
    was_maximized = ui_state.get(WINDOW_MAXIMIZED)
    if geom is None and was_maximized is None:
        # Never persisted before -- first-ever launch.
        window.setWindowState(window.windowState() | Qt.WindowState.WindowMaximized)
        return
    if isinstance(geom, (list, tuple)) and len(geom) == 4:
        try:
            x, y, w, h = (int(v) for v in geom)
            clamped = _clamp_rect_to_screens(x, y, w, h, screens=screens)
            if clamped is None:
                window.setWindowState(
                    window.windowState() | Qt.WindowState.WindowMaximized
                )
            else:
                window.setGeometry(*clamped)
        except (TypeError, ValueError):
            pass
    if was_maximized:
        window.setWindowState(window.windowState() | Qt.WindowState.WindowMaximized)


def _persist_window_geometry(window, ui_state) -> None:
    """Save current geometry + maximized flag for the next launch.

    Saves normalGeometry() (the un-maximized rect) when maximized so
    un-maximizing later restores something sane, else the current rect.
    """
    maximized = window.isMaximized()
    ui_state.set(WINDOW_MAXIMIZED, maximized)
    geo = window.normalGeometry() if maximized else window.geometry()
    if geo.width() > 0 and geo.height() > 0:
        ui_state.set(WINDOW_GEOMETRY, [geo.x(), geo.y(), geo.width(), geo.height()])


def _is_existing_user() -> bool:
    """True if this install already has saved decks or logged matches.

    Used only to pick the FIRST default for global.ui_level: existing
    users default to Pro (no visible change for them), fresh installs
    default to Basic. Once persisted, this is never consulted again.
    """
    try:
        from db.database import DB_PATH, get_connection
        if not os.path.exists(DB_PATH):
            return False  # fresh install — don't create an empty DB file
        with get_connection() as conn:
            for table in ("saved_decks", "match_log"):
                try:
                    row = conn.execute(
                        f"SELECT COUNT(*) FROM {table}"
                    ).fetchone()
                    if row and int(row[0]) > 0:
                        return True
                except Exception:
                    continue  # table doesn't exist yet — fresh install
    except Exception:
        pass
    return False


# ---------------------------------------------------------------------------
# Main Window
# ---------------------------------------------------------------------------

from db.formats import SUPPORTED_FORMATS as _FORMATS_FOR_ALL  # 'All formats' = supported


def _event_count_text(fmt: str) -> str:
    """Status-bar text: events in the active DB for `fmt` ("all" sums the formats)."""
    if fmt == "all":
        return f"All formats: {sum(_count_events(f) for f in _FORMATS_FOR_ALL):,} events"
    return f"{fmt.title()}: {_count_events(fmt):,} events"


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MTG Meta Analyzer")
        self.setMinimumSize(900, 600)
        self.resize(1200, 700)

        self._tray = None   # set later by run_gui.py via set_tray()

        # Garbage collection on this thread only (a collection that starts in a
        # loader thread destroys Qt objects off the GUI thread and crashes later).
        from gui import main_thread_gc
        main_thread_gc.install()

        theme.apply_theme(QApplication.instance())

        # Persisted UI state singleton — used by tabs for filter persistence
        self.ui_state = UIState.instance()

        # Restore last-saved window geometry, or maximize on first-ever
        # launch (see _restore_window_geometry docstring).
        _restore_window_geometry(self, self.ui_state)

        # Basic/Pro progressive disclosure — resolve BEFORE _build_ui so the
        # segmented control and initial tab set match. First launch: existing
        # users (saved decks / match history) get Pro, fresh installs Basic.
        level = self.ui_state.get(UI_LEVEL)
        if level not in ("basic", "pro"):
            level = "pro" if _is_existing_user() else "basic"
            self.ui_state.set(UI_LEVEL, level)
        self._ui_level = level

        # Command palette — populated after _build_ui()
        self._palette_registry = PaletteRegistry()

        self._build_ui()

        # Populate palette registry — fast categories synchronously (tabs
        # must exist by now). Card entries (~32k rows, ~120ms DB walk) are
        # deferred to after first paint so the window is responsive
        # immediately. CARD entries are gated behind the `c:` prefix, so
        # not having them for the first ~120ms is invisible to the user.
        _palette_register_all(self._palette_registry, self)
        QTimer.singleShot(
            0, lambda: _palette_register_card_entries(self._palette_registry)
        )

        # Apply the persisted UI level now that the palette has indexed the
        # FULL (Pro) tab tree. Safe: the current tab is index 0 everywhere,
        # so removing later tabs fires no currentChanged writes.
        if self._ui_level == "basic":
            self._remove_pro_tabs()

        # Auto-sync MTGA Player.log on launch (deferred via QTimer so it
        # doesn't block the first paint). Imports any games played since
        # the last parse, dedup'd by arena_match_id.
        QTimer.singleShot(500, self._auto_sync_mtga_on_launch)

        # Live tail Player.log -- background QThread polls mtime every
        # 30s; on change, re-runs the parser. New rows fire
        # `matches_imported` signal -> active tab refreshes.
        from gui.mtga_log_watcher import MtgaLogWatcher
        self._mtga_watcher = MtgaLogWatcher(self)
        self._mtga_watcher.matches_imported.connect(self._on_live_matches_imported)
        self._mtga_watcher.status_changed.connect(self._on_watcher_status)
        self._mtga_watcher.start()

        # MTGO overwrites mtgo.log each launch -- copy it (and new game logs)
        # every 10 minutes into data/raw/mtgo/. File copies only.
        from gui.mtgo_snapshot_watcher import MtgoSnapshotWatcher
        self._mtgo_snapshot = MtgoSnapshotWatcher(self)
        self._mtgo_snapshot.status_changed.connect(self._on_watcher_status)
        self._mtgo_snapshot.start()

        # Ctrl+K opens palette
        self._palette_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self._palette_shortcut.activated.connect(self._open_palette)

        # Application-wide Ctrl+Shift+Q -- always-available quit when
        # the analyzer has focus. The Win32 global hotkey below ALSO
        # tries to register the same combo so it fires from MTGA, but
        # if Discord / NVIDIA / etc. has claimed it globally, this
        # local fallback still works while the user is in our app.
        self._quit_shortcut = QShortcut(QKeySequence("Ctrl+Shift+Q"), self)
        self._quit_shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self._quit_shortcut.activated.connect(self._force_quit)

        # Transparent matchup overlay (Ctrl+Shift+M show/hide,
        # Ctrl+Shift+L lock/unlock click-through). Created hidden;
        # auto-refreshes on every new MTGA match.
        from gui.widgets.matchup_overlay import MatchupOverlay
        from gui.state_keys import (
            OVERLAY_GEOMETRY, OVERLAY_LOCKED,
            OVERLAY_COMPACT, OVERLAY_NOTES_OPEN, OVERLAY_DECKLIST_OPEN,
            OVERLAY_OPACITY, OVERLAY_OPP_OVERRIDE, OVERLAY_DECK_OVERRIDE,
        )
        self._matchup_overlay = MatchupOverlay()
        geom = self.ui_state.get(OVERLAY_GEOMETRY)
        if geom:
            self._matchup_overlay.restore_geometry(geom)
        else:
            # Default position: middle-right of primary screen so it
            # parks beside MTGA without covering hand/mana/log.
            try:
                from PyQt6.QtWidgets import QApplication as _QApp
                screen = _QApp.primaryScreen()
                if screen is not None:
                    avail = screen.availableGeometry()
                    w, h = 380, 540
                    self._matchup_overlay.setGeometry(
                        max(0, avail.right() - w - 20),
                        max(0, avail.center().y() - h // 2),
                        w, h,
                    )
            except Exception:
                pass
        stored_locked = self.ui_state.get(OVERLAY_LOCKED)
        if stored_locked is False:
            self._matchup_overlay.set_locked(False)
        stored_notes_open = self.ui_state.get(OVERLAY_NOTES_OPEN)
        if stored_notes_open is False:
            self._matchup_overlay.set_notes_open(False)
        stored_decklist_open = self.ui_state.get(OVERLAY_DECKLIST_OPEN)
        if stored_decklist_open is True:
            self._matchup_overlay.set_decklist_open(True)
        stored_compact = self.ui_state.get(OVERLAY_COMPACT)
        if stored_compact is True:
            self._matchup_overlay.set_compact(True)
        stored_opacity = self.ui_state.get(OVERLAY_OPACITY)
        if isinstance(stored_opacity, (int, float)):
            self._matchup_overlay.set_opacity(float(stored_opacity))
        stored_deck = self.ui_state.get(OVERLAY_DECK_OVERRIDE)
        stored_override = self.ui_state.get(OVERLAY_OPP_OVERRIDE)
        if stored_deck or stored_override:
            # Set overrides need the combos populated, so refresh once
            # first (it builds both dropdowns).
            self._matchup_overlay.refresh()
            if stored_deck:
                self._matchup_overlay.set_deck_override(int(stored_deck))
            if stored_override:
                self._matchup_overlay.set_opp_override(stored_override)
        # Persist user changes back to ui_state
        self._matchup_overlay.notes_open_changed.connect(
            lambda b: self.ui_state.set(OVERLAY_NOTES_OPEN, b)
        )
        self._matchup_overlay.decklist_open_changed.connect(
            lambda b: self.ui_state.set(OVERLAY_DECKLIST_OPEN, b)
        )
        self._matchup_overlay.compact_changed.connect(
            lambda b: self.ui_state.set(OVERLAY_COMPACT, b)
        )
        self._matchup_overlay.opacity_changed.connect(
            lambda v: self.ui_state.set(OVERLAY_OPACITY, float(v))
        )
        self._matchup_overlay.opp_override_changed.connect(
            lambda s: self.ui_state.set(OVERLAY_OPP_OVERRIDE, s or "")
        )
        self._matchup_overlay.deck_override_changed.connect(
            lambda i: self.ui_state.set(OVERLAY_DECK_OVERRIDE, int(i))
        )
        self._mtga_watcher.matches_imported.connect(
            lambda _n: self._matchup_overlay.refresh()
        )
        # QShortcut works while the meta-analyzer window has focus.
        # For true cross-process hotkeys (while MTGA has focus) we
        # also start a Win32 global-hotkey listener below.
        self._overlay_toggle_sc = QShortcut(QKeySequence("Ctrl+Shift+M"), self)
        self._overlay_toggle_sc.activated.connect(self._toggle_matchup_overlay)
        self._overlay_lock_sc = QShortcut(QKeySequence("Ctrl+Shift+L"), self)
        self._overlay_lock_sc.activated.connect(self._toggle_matchup_overlay_lock)

        # OS-level global hotkeys via Win32 RegisterHotKey. Fire even
        # when MTGA owns keyboard focus. Returns None on non-Windows.
        from gui.global_hotkey import (
            register_global_hotkeys, MOD_CONTROL, MOD_SHIFT, VK_M, VK_L, VK_Q,
        )
        self._global_hotkey_listener = register_global_hotkeys([
            (1, MOD_CONTROL | MOD_SHIFT, VK_M),
            (2, MOD_CONTROL | MOD_SHIFT, VK_L),
            (3, MOD_CONTROL | MOD_SHIFT, VK_Q),  # always-available quit
        ])
        if self._global_hotkey_listener is not None:
            self._global_hotkey_listener.hotkey_fired.connect(
                self._on_global_hotkey
            )

        # Foreground watcher: overlay auto-shows when MTGA is focused,
        # auto-hides when alt-tabbed elsewhere. The user's Ctrl+Shift+M
        # toggle decides whether the overlay is "wanted" at all -- the
        # watcher only gates effective visibility.
        from gui.foreground_watcher import create_watcher
        self._overlay_user_wants = False
        self._mtga_is_foreground = False
        self._fg_watcher = create_watcher(self)
        if self._fg_watcher is not None:
            self._fg_watcher.foreground_changed.connect(
                self._on_foreground_changed
            )

        # Restore last active tab path, if any. Guardrail (spec G3): if the
        # persisted path points at a Pro tab hidden in Basic, stay on
        # Dashboard rather than restoring into (or auto-revealing) it.
        last_path = self.ui_state.get(LAST_ACTIVE_TAB_PATH)
        if last_path:
            if self._ui_level == "basic" and self._path_has_pro_part(last_path):
                pass  # fall back to Dashboard (index 0, the default)
            else:
                self.activate_tab_by_path(last_path)

        # Slight delay so the window paints before we check/run setup
        QTimer.singleShot(150, self._startup_check)

        # Periodic memory + thread logging — requires psutil; silent if missing
        self._mem_timer = QTimer(self)
        self._mem_timer.timeout.connect(self._log_memory)
        self._mem_timer.start(5 * 60 * 1000)  # every 5 minutes

    # ------------------------------------------------------------------
    # UI construction
    # ------------------------------------------------------------------

    def _build_ui(self):
        central = QWidget()
        central_layout = QVBoxLayout(central)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(0)

        # ── Branded header bar ───────────────────────────────────
        header = QFrame()
        header.setFixedHeight(44)
        header.setStyleSheet(
            f"background: {theme.PANEL}; border-bottom: 1px solid {theme.BORDER};"
        )
        hl = QHBoxLayout(header)
        hl.setContentsMargins(14, 0, 14, 0)
        hl.setSpacing(10)

        # Logo
        _icon_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons")
        logo_path = os.path.join(_icon_dir, "icon_32.png")
        if os.path.exists(logo_path):
            logo_lbl = QLabel()
            logo_lbl.setPixmap(
                QPixmap(logo_path).scaled(
                    28, 28, Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation))
            logo_lbl.setStyleSheet("background: transparent;")
            hl.addWidget(logo_lbl)

        app_title = QLabel("MTG META ANALYZER")
        app_title.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 13px; font-weight: 600; "
            f"letter-spacing: 1.5px; background: transparent;"
        )
        hl.addWidget(app_title)

        team_label = QLabel("by Team Resolve")
        team_label.setStyleSheet(
            f"color: {theme.TEXT_OFF}; font-size: 10px; background: transparent;"
        )
        hl.addWidget(team_label)
        hl.addStretch()

        # Ctrl+K discoverability hint — clicking it also opens the palette
        self._palette_hint_btn = QPushButton("Ctrl+K — jump anywhere")
        self._palette_hint_btn.setToolTip(
            "Open the command palette: jump to any tab, card, or action."
        )
        self._palette_hint_btn.setStyleSheet(
            f"QPushButton {{ color: {theme.TEXT_DIM}; background: transparent; "
            f"border: 1px dashed {theme.BORDER}; border-radius: 4px; "
            "padding: 3px 10px; font-size: 10px; }"
            f"QPushButton:hover {{ color: {theme.TEXT}; "
            f"border-color: {theme.ACCENT}; }}"
        )
        self._palette_hint_btn.clicked.connect(self._open_palette)
        hl.addWidget(self._palette_hint_btn)

        # Basic|Pro segmented control (progressive disclosure). Basic keeps
        # the everyday surfaces; Pro reveals LADDER / SIMULATE / PREDICTIONS /
        # CALIBRATION / HYPOTHESES. Persisted in ui_state (global.ui_level).
        seg = QFrame()
        seg.setStyleSheet(
            f"QFrame {{ background: transparent; border: 1px solid "
            f"{theme.BORDER}; border-radius: 6px; }}"
        )
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(2, 2, 2, 2)
        seg_lay.setSpacing(2)
        _seg_btn_style = (
            f"QPushButton {{ color: {theme.TEXT_DIM}; background: transparent; "
            "border: none; border-radius: 4px; padding: 3px 12px; "
            "font-size: 11px; font-weight: 600; }"
            f"QPushButton:checked {{ background: {theme.ACCENT}; "
            f"color: {theme.BTN_FG}; }}"
        )
        self._basic_btn = QPushButton("Basic")
        self._basic_btn.setToolTip("Everyday tabs only — the simplified view")
        self._pro_btn = QPushButton("Pro")
        self._pro_btn.setToolTip(
            "All tabs, including Ladder, Simulate, Predictions, "
            "Calibration, and Hypotheses"
        )
        self._level_group = QButtonGroup(self)
        for btn in (self._basic_btn, self._pro_btn):
            btn.setCheckable(True)
            btn.setStyleSheet(_seg_btn_style)
            self._level_group.addButton(btn)
            seg_lay.addWidget(btn)
        self._basic_btn.setChecked(self._ui_level == "basic")
        self._pro_btn.setChecked(self._ui_level == "pro")
        self._basic_btn.clicked.connect(lambda: self._set_ui_level("basic"))
        self._pro_btn.clicked.connect(lambda: self._set_ui_level("pro"))
        hl.addWidget(seg)

        # Reload button (F5 shortcut) — re-queries DB for the active tab.
        # See HEADER_RELOAD_LABEL module constant for why it's "Reload Tab"
        # and not "Refresh".
        from gui.widgets.whats_new import WhatsNewButton
        self._whats_new_btn = WhatsNewButton(self)
        hl.addWidget(self._whats_new_btn)

        self._refresh_btn = QPushButton(HEADER_RELOAD_LABEL)
        self._refresh_btn.setToolTip(
            "Reload the current tab's data from the database (F5).\n"
            "Use after editing data outside the GUI (CLI, manual DB writes, etc.)"
        )
        self._refresh_btn.setStyleSheet(theme.btn_secondary())
        self._refresh_btn.setFixedHeight(28)
        self._refresh_btn.clicked.connect(self._refresh_current_tab)
        hl.addWidget(self._refresh_btn)

        # F5 keyboard shortcut
        self._refresh_shortcut = QShortcut(QKeySequence("F5"), self)
        self._refresh_shortcut.activated.connect(self._refresh_current_tab)

        central_layout.addWidget(header)

        self._tabs = QTabWidget()
        # UI kit: left sidebar nav (same QTabWidget API, so the palette,
        # tab-path persistence and Basic/Pro disclosure are unchanged)
        from gui.widgets.sidebar_tabbar import install_sidebar
        install_sidebar(self._tabs)
        central_layout.addWidget(self._tabs, 1)

        # ── Cross-tab callbacks (defined early so downstream tabs can take them) ─
        # 'Send deck to SIMULATE' — invoked by any tab that has a current
        # decklist (Deck Analyzer paste, Deck Search result, Dashboard avg deck).
        # Late binding: self._simulate / self._tabs / self._meta_tab are looked
        # up on the instance at call time, so they can be constructed below.
        def _send_to_simulate(deck_text: str, source_label: str,
                              format_hint: str = None):
            if not self._pro_tabs_added:
                self._set_ui_level("pro")  # SIMULATE is Pro-only — reveal it
            self._simulate.set_deck_paste(deck_text, source_label,
                                           format_hint=format_hint)
            self._tabs.setCurrentWidget(self._meta_tab)
            self._meta_tab.setCurrentWidget(self._simulate)

        # 'Jump to SIMULATE matchup' — invoked by CalibrationTab double-click
        # and Match Log context menu.
        def _jump_to_simulate_matchup(a_label: str, b_label: str,
                                       format_hint: str = None):
            if not self._pro_tabs_added:
                self._set_ui_level("pro")  # SIMULATE is Pro-only — reveal it
            self._simulate.set_matchup(a_label, b_label,
                                        format_hint=format_hint)
            self._tabs.setCurrentWidget(self._meta_tab)
            self._meta_tab.setCurrentWidget(self._simulate)

        # ── Create all tab widgets ────────────────────────────────
        self._dash      = DashboardTab(on_simulate=_send_to_simulate)
        self._dash.format_changed.connect(self._update_event_count)   # status bar follows the format
        self._deck      = DeckAnalyzerTab(on_simulate=_send_to_simulate)
        self._search    = SearchTab(on_simulate=_send_to_simulate)
        self._charts    = ChartsTab()
        self._preds     = PredictionsTab()
        self._kb        = KnowledgeBaseTab()
        self._tourney   = TournamentPrepTab()
        self._heatmap   = HeatmapTab()
        self._ladder    = LadderMetaTab()
        self._simulate  = SimulateTab()
        self._calibration = CalibrationTab(on_cell_activate=_jump_to_simulate_matchup)
        self._my_decks  = MyDecksTab()
        self._match_log = MatchLogTab(on_simulate_matchup=_jump_to_simulate_matchup)
        self._claude    = AskClaudeTab()
        self._set_analysis = SetAnalysisTab()
        self._puzzles   = PuzzlesTab()
        self._settings  = SettingsTab()

        # ── Compose merged tabs ───────────────────────────────────
        # META = Charts + Matchup Data (everyday) then Ladder + Simulate +
        # Predictions + Calibration (Pro-only, beginner-legible first,
        # advanced last). Basic mode removes everything after MATCHUP DATA,
        # so the Basic set is a strict prefix of this order.
        self._meta_tab = QTabWidget()
        self._meta_tab.addTab(self._charts,  "CHARTS")
        self._meta_tab.addTab(self._heatmap, "MATCHUP DATA")
        self._meta_tab.addTab(self._ladder,  "LADDER")
        self._meta_tab.addTab(self._simulate, "SIMULATE")
        self._meta_tab.addTab(self._preds,   "PREDICTIONS")
        self._meta_tab.addTab(self._calibration, "CALIBRATION")

        # DECKS = Deck Analyzer + My Decks
        self._decks_tab = QTabWidget()
        self._decks_tab.addTab(self._deck,     "ANALYZE")
        self._decks_tab.addTab(self._my_decks, "MY DECKS")

        # TOURNAMENT = Event Optimizer + Breaker Math (already sub-tabbed) + Match Log
        self._tournament_tab = QTabWidget()
        self._tournament_tab.addTab(self._tourney,   "EVENT OPTIMIZER")
        self._tournament_tab.addTab(self._match_log, "MATCH LOG")

        # RESOURCES = Knowledge Base (+ AI tabs added dynamically)
        self._resources_tab = QTabWidget()
        self._resources_tab.addTab(self._kb, "GUIDES AND BOOKMARKS")

        # ── Add top-level tabs ────────────────────────────────────
        _tab_info = [
            (self._dash,          "DASHBOARD",  "Current meta standings, win rates, and trending archetypes"),
            (self._meta_tab,      "META",       "Charts, matchup heatmap, and meta predictions"),
            (self._decks_tab,     "DECKS",      "Analyze decklists and manage your saved decks + sideboard plans"),
            (self._search,        "SEARCH",     "Browse cards, search decklists, and compare head-to-head matchups"),
            (self._tournament_tab,"TOURNAMENT", "Event prep, top-cut math, breaker calculator, and match logging"),
            (self._resources_tab, "RESOURCES",  "Sideboard guides, bookmarks, and AI-powered analysis"),
            (self._puzzles,       "PUZZLES",    "Tactical puzzles and decision training"),
            (self._settings,      "SETTINGS",   "Format preferences, data management, API keys, and ML models"),
        ]
        for i, (widget, label, tip) in enumerate(_tab_info):
            self._tabs.addTab(widget, label)
            self._tabs.setTabToolTip(i, tip)

        # Wire "Open in Event Optimizer" from My Decks → Tournament tab
        self._my_decks.open_in_rcq.connect(self._on_open_in_rcq)

        # AI tabs — added/removed dynamically within RESOURCES based on API key
        self._claude_added = False
        self._set_analysis_added = False
        self._settings.api_key_changed.connect(self._on_api_key_changed)
        from gui.tabs.settings import load_preferences
        if load_preferences().get("anthropic_api_key", "").strip():
            self._add_claude_tab()
            self._add_set_analysis_tab()

        # ── Basic/Pro progressive disclosure ──────────────────────
        # Pro-only META sub-tabs in Pro display order. Same add/removeTab
        # mechanism as the Ask-Claude tab above: widgets stay alive while
        # detached and are re-attached on toggle (never re-instantiated).
        # Because the Basic set (CHARTS, MATCHUP DATA) is a prefix of the
        # Pro order, plain addTab restores the exact original positions.
        self._meta_pro_tabs = [
            (self._ladder,      "LADDER"),
            (self._simulate,    "SIMULATE"),
            (self._preds,       "PREDICTIONS"),
            (self._calibration, "CALIBRATION"),
        ]
        self._pro_tabs_added = True   # _build_ui composed the full Pro set
        # NOTE: the initial Basic removal happens in __init__ AFTER
        # _palette_register_all so Ctrl+K still indexes the Pro tabs
        # (jumping to one from Basic auto-reveals Pro).

        # One-line subtitles disambiguating the winrate matrices (spec item 2)
        self._prepend_subtitle(self._heatmap, "How the decks of the chosen timeframe do against each other")
        self._prepend_subtitle(
            self._calibration, "How close the sim is to reality (advanced)"
        )
        self._prepend_subtitle(self._ladder, "MTGA online-ladder meta")

        # Dashboard "first 3 things to try" banner (dismissible, persisted)
        self._maybe_add_dash_banner()

        # Persist tab navigation at every depth — top-level clicks AND
        # sub-tab clicks (META/CHARTS, DECKS/MY DECKS, etc.) — to UIState.
        # The palette's activate_tab_by_path() also writes this; all paths
        # converge on UIState.set(LAST_ACTIVE_TAB_PATH, full_leaf_path).
        self._tabs.currentChanged.connect(self._on_active_tab_changed)
        for nested in (self._meta_tab, self._decks_tab,
                       self._tournament_tab, self._resources_tab):
            nested.currentChanged.connect(self._on_active_tab_changed)

        self.setCentralWidget(central)

        # Status bar
        sb = QStatusBar()
        self.setStatusBar(sb)
        self._status_lbl = QLabel("Ready")
        sb.addWidget(self._status_lbl)

        self._event_count_lbl = QLabel("")
        self._event_count_lbl.setStyleSheet(
            f"color: {theme.ACCENT}; font-size: 11px; padding-right: 12px;"
        )
        sb.addPermanentWidget(self._event_count_lbl)

        # Help menu — second discoverability surface for the palette
        # (spec item 4). The "\t" renders "Ctrl+K" right-aligned WITHOUT
        # registering a second shortcut (the QShortcut above owns Ctrl+K).
        menubar = self.menuBar()
        menubar.setStyleSheet(
            f"QMenuBar {{ background: {theme.PANEL}; color: {theme.TEXT}; }}"
            f"QMenuBar::item:selected {{ background: {theme.BORDER}; }}"
        )
        help_menu = menubar.addMenu("&Help")
        jump_action = help_menu.addAction("Jump anywhere…\tCtrl+K")
        jump_action.triggered.connect(self._open_palette)

    # ------------------------------------------------------------------
    # Refresh / Reload
    # ------------------------------------------------------------------

    def _refresh_current_tab(self):
        """Reload the currently visible tab from the database.

        Walks down through any QTabWidget containers to find the actual
        leaf tab, then calls its reload() method if it exists. Falls back
        to known per-tab load method names. No-op (with a status hint) if
        the leaf tab doesn't expose a refresh hook.
        """
        widget = self._tabs.currentWidget()
        # Descend through nested QTabWidget containers (META / DECKS / TOURNAMENT / RESOURCES)
        for _ in range(3):  # bound recursion
            if isinstance(widget, QTabWidget):
                widget = widget.currentWidget()
            else:
                break

        name = type(widget).__name__ if widget else "(none)"

        # Try common reload hooks in priority order
        for method_name in ("reload", "refresh", "_load_decks",
                            "_load_combined", "_load_dashboard"):
            method = getattr(widget, method_name, None)
            if callable(method):
                try:
                    method()
                    self._status_lbl.setText(f"Refreshed {name} via {method_name}()")
                    return
                except Exception as exc:
                    self._status_lbl.setText(f"Refresh {name} failed: {exc}")
                    return
        self._status_lbl.setText(f"{name} has no refresh hook")

    # ------------------------------------------------------------------
    # Palette helpers
    # ------------------------------------------------------------------

    def _on_live_matches_imported(self, n: int) -> None:
        """Live tail saw new matches land. Refresh any tab that
        displays match_log rows so the user sees the update without
        a manual refresh."""
        # Find the active tab and refresh if it has a reload method.
        # Match Log + My Decks both pull from match_log.
        current = self._tabs.currentWidget() if hasattr(self, "_tabs") else None
        for attr in ("_load_matches", "refresh", "reload"):
            if current and hasattr(current, attr):
                try:
                    getattr(current, attr)()
                    break
                except Exception:
                    pass

    def _on_watcher_status(self, status: str) -> None:
        """Watcher heartbeat -- show in status bar if present."""
        if hasattr(self, "statusBar"):
            try:
                self.statusBar().showMessage(status, 3000)  # 3-second flash
            except Exception:
                pass

    def _auto_sync_mtga_on_launch(self) -> None:
        """Re-parse MTGA Player.log on launch so new matches show up
        without waiting for the 6 AM pipeline. Runs in a worker thread
        so it doesn't block the UI."""
        from gui.worker_threads import DataLoadWorker
        import os

        def _do():
            from scrapers.mtga_log_parser import (
                parse_log_file, save_matches_to_db, PLAYER_LOG, PLAYER_PREV_LOG,
            )
            all_matches = []
            for log_path in (PLAYER_LOG, PLAYER_PREV_LOG):
                if os.path.exists(log_path):
                    try:
                        all_matches.extend(parse_log_file(log_path))
                    except Exception:
                        pass
            if all_matches:
                return save_matches_to_db(all_matches, format_name="standard")
            return 0

        def _done(n):
            if n > 0:
                print(f"[auto-sync] {n} new MTGA matches imported on launch")

        def _err(exc):
            print(f"[auto-sync] MTGA launch sync failed: {exc}")

        w = DataLoadWorker(_do)
        w.result.connect(_done)
        w.error.connect(_err)
        w.start()
        self._launch_sync_worker = w  # keep ref

    def _open_palette(self) -> None:
        dlg = CommandPalette(
            self._palette_registry,
            recents_provider=lambda: self.ui_state.get(PALETTE_RECENTS, []) or [],
            recents_writer=self._record_palette_recent,
            parent=self,
        )
        dlg.exec()

    def _record_palette_recent(self, entry_id: str) -> None:
        recents = self.ui_state.get(PALETTE_RECENTS, []) or []
        recents = [r for r in recents if r != entry_id]
        recents.insert(0, entry_id)
        self.ui_state.set(PALETTE_RECENTS, recents[:20])

    # ------------------------------------------------------------------
    # Matchup overlay (Ctrl+Shift+M show/hide, Ctrl+Shift+L lock/unlock)
    # ------------------------------------------------------------------

    def _toggle_matchup_overlay(self) -> None:
        """Ctrl+Shift+M cycle: toggles whether the overlay is 'wanted'.

        If the foreground watcher exists, effective visibility is gated
        by whether MTGA is the active window. On non-Windows (no
        watcher) wanted == visible.
        """
        from gui.state_keys import OVERLAY_GEOMETRY
        # Persist geometry whenever the overlay is currently shown
        if self._matchup_overlay.isVisible():
            self.ui_state.set(
                OVERLAY_GEOMETRY,
                list(self._matchup_overlay.geometry_tuple()),
            )
        self._overlay_user_wants = not self._overlay_user_wants
        self._apply_overlay_visibility()

    def _on_foreground_changed(self, title: str) -> None:
        from gui.foreground_watcher import is_mtga_window, is_meta_analyzer_window
        # Treat the meta-analyzer's own window as "MTGA-equivalent" for
        # gating purposes so user can alt-tab here to configure the
        # overlay without losing it.
        self._mtga_is_foreground = (
            is_mtga_window(title) or is_meta_analyzer_window(title)
        )
        self._apply_overlay_visibility()

    def _apply_overlay_visibility(self) -> None:
        """Show iff user wants it AND (no watcher OR MTGA / our-window has focus)."""
        wants = self._overlay_user_wants
        # If we have a watcher, gate on MTGA focus. Without a watcher
        # (non-Windows), the user toggle alone decides.
        gated = self._fg_watcher is not None
        should_show = wants and (not gated or self._mtga_is_foreground)
        if should_show and not self._matchup_overlay.isVisible():
            self._matchup_overlay.refresh()
            self._matchup_overlay.show()
        elif not should_show and self._matchup_overlay.isVisible():
            self._matchup_overlay.hide()

    def _toggle_matchup_overlay_lock(self) -> None:
        self._matchup_overlay.toggle_locked()
        from gui.state_keys import OVERLAY_LOCKED
        self.ui_state.set(OVERLAY_LOCKED, self._matchup_overlay.is_locked())

    def _on_global_hotkey(self, hk_id: int) -> None:
        """Dispatch a Win32 WM_HOTKEY by registered ID."""
        if hk_id == 1:
            self._toggle_matchup_overlay()
        elif hk_id == 2:
            self._toggle_matchup_overlay_lock()
        elif hk_id == 3:
            self._force_quit()

    def _force_quit(self) -> None:
        """Always-available exit path. Bypasses the tray-hide logic in
        closeEvent so the process actually terminates instead of
        minimizing into a hidden tray slot."""
        # Mark ourselves so closeEvent accepts instead of hides
        self._force_closing = True
        # Run cleanup synchronously so workers stop
        try:
            self.cleanup()
        except Exception:
            pass
        from PyQt6.QtWidgets import QApplication
        QApplication.instance().exit(0)
        # Belt-and-braces hard exit if Qt's event loop doesn't honor
        # the exit (e.g. because some signal handler swallows it)
        import threading, os, time
        def _hard_exit():
            time.sleep(1.5)
            os._exit(0)
        t = threading.Thread(target=_hard_exit, daemon=True)
        t.start()

    # ------------------------------------------------------------------
    # Tab navigation helpers (used by palette handlers)
    # ------------------------------------------------------------------

    def activate_tab_by_path(self, path: str) -> None:
        """Switch to a tab by path, e.g. 'DECKS/MY DECKS'.

        Splits on '/' and descends through nested QTabWidgets, matching
        each part against tabText(). Persists the path to UIState so the
        active tab can be restored on next launch.

        If the target is a Pro-only tab while Basic mode is active
        (palette jump, banner link), reveal Pro first so the navigation
        lands instead of silently no-opping.
        """
        if (
            getattr(self, "_ui_level", "pro") == "basic"
            and self._path_has_pro_part(path)
        ):
            self._set_ui_level("pro")
        parts = path.split("/")
        from PyQt6.QtWidgets import QTabWidget
        node = self._tabs
        for part in parts:
            for i in range(node.count()):
                if node.tabText(i) == part:
                    node.setCurrentIndex(i)
                    child = node.widget(i)
                    if isinstance(child, QTabWidget):
                        node = child
                    break
        self.ui_state.set(LAST_ACTIVE_TAB_PATH, path)

    def set_format(self, fmt: str) -> None:
        """Write chosen format to UIState and refresh the current tab."""
        self.ui_state.set(GLOBAL_FORMAT, fmt)
        # Tabs hydrate from this on their next showEvent. Trigger a refresh
        # so the currently visible tab reflects the change immediately.
        self._refresh_current_tab()

    def open_archetype_detail(self, archetype_name: str) -> None:
        """Open the archetype detail dialog for the given archetype."""
        # ArchetypeDetailDialog(__init__) requires format_name; pull from
        # UIState (set by act:format-* palette actions), default to standard.
        fmt = self.ui_state.get(GLOBAL_FORMAT) or "standard"
        try:
            from gui.widgets.archetype_detail import ArchetypeDetailDialog
            dlg = ArchetypeDetailDialog(archetype_name, format_name=fmt, parent=self)
        except Exception as e:
            import logging
            logging.warning("Could not construct ArchetypeDetailDialog for %s: %s", archetype_name, e)
            return
        dlg.exec()

    def open_saved_deck(self, deck_id: int) -> None:
        """Switch to My Decks tab and select the given deck by id (if supported)."""
        self.activate_tab_by_path("DECKS/MY DECKS")
        my_decks = self._find_tab("MY DECKS")
        if my_decks is not None and hasattr(my_decks, "select_deck_by_id"):
            my_decks.select_deck_by_id(deck_id)

    def _find_tab(self, name: str):
        """Walk QTabWidget tree; return first widget whose tabText matches name."""
        from PyQt6.QtWidgets import QTabWidget
        def _walk(tabs):
            for i in range(tabs.count()):
                if tabs.tabText(i) == name:
                    return tabs.widget(i)
                child = tabs.widget(i)
                if isinstance(child, QTabWidget):
                    found = _walk(child)
                    if found is not None:
                        return found
            return None
        return _walk(self._tabs)

    def reset_ui_state(self) -> None:
        """Prompt user then clear persisted UI state (filters, selections, recents)."""
        from PyQt6.QtWidgets import QMessageBox
        ok = QMessageBox.question(
            self, "Reset UI state",
            "Clear all persisted selections, filters, palette recents?\n"
            "(Format / API key / scrape preferences are NOT affected.)"
        )
        if ok == QMessageBox.StandardButton.Yes:
            self.ui_state.reset()
            self.ui_state.flush()

    # ------------------------------------------------------------------
    # Ask Claude tab (optional — shown only when API key is configured)
    # ------------------------------------------------------------------

    def _add_claude_tab(self):
        if self._claude_added:
            return
        self._resources_tab.addTab(self._claude, "ASK CLAUDE")
        self._claude_added = True

    def _remove_claude_tab(self):
        if not self._claude_added:
            return
        idx = self._resources_tab.indexOf(self._claude)
        if idx >= 0:
            self._resources_tab.removeTab(idx)
        self._claude_added = False

    def _add_set_analysis_tab(self):
        if self._set_analysis_added:
            return
        self._resources_tab.addTab(self._set_analysis, "SET ANALYSIS")
        self._set_analysis_added = True

    def _remove_set_analysis_tab(self):
        if not self._set_analysis_added:
            return
        idx = self._resources_tab.indexOf(self._set_analysis)
        if idx >= 0:
            self._resources_tab.removeTab(idx)
        self._set_analysis_added = False

    def _on_api_key_changed(self, key: str):
        if key:
            self._add_claude_tab()
            self._add_set_analysis_tab()
        else:
            self._remove_claude_tab()
            self._remove_set_analysis_tab()

    # ------------------------------------------------------------------
    # Basic/Pro progressive disclosure
    # ------------------------------------------------------------------

    def _set_ui_level(self, level: str, persist: bool = True) -> None:
        """Switch between Basic and Pro tab sets. Persists to ui_state."""
        if level not in ("basic", "pro"):
            return
        self._ui_level = level
        # Sync the segmented control (setChecked does not re-emit clicked)
        self._basic_btn.setChecked(level == "basic")
        self._pro_btn.setChecked(level == "pro")
        if level == "pro":
            self._add_pro_tabs()
        else:
            # Guardrail: never leave the user on a tab that's about to
            # vanish — fall back to Dashboard first (spec step 4).
            if self._path_has_pro_part(self._compute_active_tab_path()):
                self._tabs.setCurrentIndex(0)
            self._remove_pro_tabs()
        if persist:
            self.ui_state.set(UI_LEVEL, level)

    def _add_pro_tabs(self) -> None:
        """Re-attach Pro-only sub-tabs (same pattern as _add_claude_tab)."""
        if self._pro_tabs_added:
            return
        for widget, label in self._meta_pro_tabs:
            if self._meta_tab.indexOf(widget) < 0:
                self._meta_tab.addTab(widget, label)
        self._tourney.set_hypotheses_visible(True)
        self._pro_tabs_added = True

    def _remove_pro_tabs(self) -> None:
        """Detach Pro-only sub-tabs; widgets stay alive for re-add."""
        if not self._pro_tabs_added:
            return
        for widget, _label in self._meta_pro_tabs:
            idx = self._meta_tab.indexOf(widget)
            if idx >= 0:
                self._meta_tab.removeTab(idx)
        self._tourney.set_hypotheses_visible(False)
        self._pro_tabs_added = False

    @staticmethod
    def _path_has_pro_part(path: str) -> bool:
        """True if any segment of a tab path names a Pro-only tab."""
        return bool(set((path or "").split("/")) & _PRO_TAB_LABELS)

    def _prepend_subtitle(self, widget, text: str) -> None:
        """Insert a one-line dim subtitle at the top of a tab whose root
        layout is a QVBoxLayout (all current targets are). No-op otherwise."""
        lay = widget.layout()
        if not isinstance(lay, QVBoxLayout):
            return
        lbl = QLabel(text)
        lbl.setWordWrap(True)
        lbl.setStyleSheet(
            f"color: {theme.TEXT_DIM}; font-size: 11px; "
            "padding: 4px 8px 0 8px; background: transparent; border: none;"
        )
        lay.insertWidget(0, lbl)

    # ------------------------------------------------------------------
    # Dashboard "first 3 things to try" banner
    # ------------------------------------------------------------------

    def _maybe_add_dash_banner(self) -> None:
        self._dash_banner = None
        if self.ui_state.get(DASH_BANNER_DISMISSED):
            return
        try:                                # onboarding is for a first run, not for
            if _is_existing_user():         # someone with saved decks or logged matches
                return
        except Exception:
            pass
        lay = self._dash.layout()
        if not isinstance(lay, QVBoxLayout):
            return
        banner = QFrame()
        banner.setObjectName("dashBanner")
        banner.setStyleSheet(
            f"QFrame#dashBanner {{ background: {theme.PANEL}; "
            f"border: 1px solid {theme.ACCENT}; border-radius: 6px; }}"
        )
        row = QHBoxLayout(banner)
        row.setContentsMargins(10, 6, 6, 6)
        row.setSpacing(8)
        lbl = QLabel(
            "<b>First 3 things to try:</b>&nbsp;&nbsp;"
            "<a href='decks'>1. Analyze a decklist</a>&nbsp;&nbsp;·&nbsp;&nbsp;"
            "<a href='search'>2. Search cards &amp; decks</a>&nbsp;&nbsp;·&nbsp;&nbsp;"
            "<a href='meta'>3. Explore the meta</a>"
        )
        lbl.setWordWrap(True)
        lbl.setOpenExternalLinks(False)
        lbl.setStyleSheet(
            f"color: {theme.TEXT}; font-size: 12px; "
            "background: transparent; border: none;"
        )
        lbl.linkActivated.connect(self._on_dash_banner_link)
        row.addWidget(lbl, 1)
        dismiss = QPushButton("Dismiss")
        dismiss.setToolTip("Hide this banner permanently")
        dismiss.setStyleSheet(theme.btn_secondary())
        dismiss.clicked.connect(self._dismiss_dash_banner)
        row.addWidget(dismiss)
        self._dash_banner = banner
        lay.insertWidget(0, banner)

    def _on_dash_banner_link(self, href: str) -> None:
        target = {
            "decks": "DECKS/ANALYZE",
            "search": "SEARCH",
            "meta": "META/CHARTS",
        }.get(href)
        if target:
            self.activate_tab_by_path(target)

    def _dismiss_dash_banner(self) -> None:
        self.ui_state.set(DASH_BANNER_DISMISSED, True)
        if self._dash_banner is not None:
            self._dash_banner.hide()
            self._dash_banner.setParent(None)
            self._dash_banner.deleteLater()
            self._dash_banner = None

    def _on_open_in_rcq(self, deck: dict):
        """Switch to Tournament tab → Event Optimizer sub-tab."""
        idx = self._tabs.indexOf(self._tournament_tab)
        if idx >= 0:
            self._tabs.setCurrentIndex(idx)
        # Switch to Event Optimizer sub-tab (index 0)
        self._tournament_tab.setCurrentIndex(0)
        # Pre-fill Event Optimizer with the deck's archetype and format
        if hasattr(self._tourney, "load_deck"):
            self._tourney.load_deck(deck)

    def _compute_active_tab_path(self) -> str:
        """Walk from the root QTabWidget through any nested QTabWidget
        containers, joining tabText() at each level with '/'. Returns the
        full leaf path (e.g. 'DECKS/MY DECKS', 'META/CHARTS', 'DASHBOARD').
        """
        from PyQt6.QtWidgets import QTabWidget
        parts: list[str] = []
        node = self._tabs
        for _ in range(4):  # bounded — current tree depth is 2
            idx = node.currentIndex()
            if idx < 0:
                break
            label = node.tabText(idx)
            if label:
                parts.append(label)
            child = node.widget(idx)
            if isinstance(child, QTabWidget):
                node = child
            else:
                break
        return "/".join(parts)

    def _on_active_tab_changed(self, _index: int = -1) -> None:
        """Persist the full active-tab path. Fires from every QTabWidget
        in the tree, so sub-tab clicks (DECKS/MY DECKS, META/CHARTS, ...)
        get captured, not just the top-level switch."""
        path = self._compute_active_tab_path()
        if path:
            self.ui_state.set(LAST_ACTIVE_TAB_PATH, path)

    # ------------------------------------------------------------------
    # Startup logic
    # ------------------------------------------------------------------

    def _startup_check(self):
        """Show setup wizard for new installs; do a background scrape otherwise."""
        from db.database import DB_PATH
        count = _count_events("standard")
        needs_setup = not os.path.exists(DB_PATH) or count < MIN_EVENTS
        if needs_setup:
            self._show_setup_wizard()
        else:
            self._on_ready(count)

    def _show_setup_wizard(self):
        from gui.setup_wizard import SetupWizard
        wizard = SetupWizard(self)
        wizard.setup_complete.connect(self._on_setup_done)
        wizard.exec()

    def _on_setup_done(self, event_count):
        self._update_event_count()
        if event_count >= MIN_EVENTS:
            self._on_ready(event_count)
        else:
            n = event_count
            self._status_lbl.setText(
                f"Running with limited data ({n} events). "
                "Run backfill for better results."
            )
            QTimer.singleShot(100, self._dash.refresh)

    def _on_ready(self, event_count=None):
        self._update_event_count()
        self._status_lbl.setText("Loading dashboard\u2026")
        QTimer.singleShot(100, self._dash.refresh)
        # Start background scrape after UI has settled
        QTimer.singleShot(4000, self._background_scrape)

    def _background_scrape(self):
        """Quietly check for new events since last run."""
        # Guard: never start a second scrape while one is already running
        if getattr(self, '_scrape_worker', None) is not None and self._scrape_worker.isRunning():
            return
        # Time gate: skip if last successful scrape was <4 hours ago
        from gui.tray_icon import read_scrape_state
        from datetime import datetime
        state = read_scrape_state()
        ts = state.get("last_updated")
        if ts:
            try:
                last = datetime.fromisoformat(ts)
                if (datetime.now() - last).total_seconds() < 4 * 3600:
                    self._status_lbl.setText("Ready (data current)")
                    return
            except Exception:
                pass
        if self._tray:
            from gui.tray_icon import STATUS_RUNNING
            self._tray.set_status(STATUS_RUNNING, "checking for new events")
        self._scrape_worker = QuickScrapeWorker("standard")
        self._scrape_worker.status.connect(self._status_lbl.setText)
        self._scrape_worker.finished.connect(self._on_scrape_done)
        # No deleteLater here: `finished` is the worker's OWN signal, emitted from
        # inside run() before the thread has ended, so deleting on it could destroy
        # a still-running QThread (fatal in Qt 6.10). The reference is kept instead.
        self._scrape_worker.start()

    def _on_scrape_done(self, new_events):
        self._update_event_count()
        if new_events > 0:
            self._status_lbl.setText(
                f"Added {new_events} new event{'s' if new_events != 1 else ''}. "
                "Refreshing\u2026"
            )
            QTimer.singleShot(500, self._dash.refresh)
        else:
            self._status_lbl.setText("Ready")
        if self._tray:
            from gui.tray_icon import STATUS_IDLE, write_scrape_state
            write_scrape_state(status="ok")
            self._tray.set_status(STATUS_IDLE)

    def _log_memory(self):
        """Log RSS memory and active thread count every 5 minutes."""
        try:
            import psutil
            import threading
            rss_mb = psutil.Process().memory_info().rss / 1_048_576
            thread_count = threading.active_count()
            log_dir = os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "logs"
            )
            os.makedirs(log_dir, exist_ok=True)
            from datetime import datetime
            now = datetime.now()
            entry = f"{now.strftime('%Y-%m-%d %H:%M:%S')}  RSS={rss_mb:.1f}MB  threads={thread_count}\n"
            log_path = os.path.join(log_dir, f"memory_{now.strftime('%Y-%m-%d')}.log")
            with open(log_path, "a") as f:
                f.write(entry)
        except Exception:
            pass  # psutil not installed or write failed — skip silently

    def _update_event_count(self, fmt=None):
        """Event count for the Dashboard's format (was hard-coded to Standard).
        Also a slot: the Dashboard can change format while hydrating, before the
        status bar exists -- and an exception in a PyQt6 slot aborts the app."""
        if not hasattr(self, "_event_count_lbl"):
            return
        if fmt is None:
            dash = getattr(self, "_dash", None)
            fmt = dash.current_format() if dash is not None else "standard"
        self._event_count_lbl.setText(_event_count_text(fmt))

    # ------------------------------------------------------------------
    # Tray integration
    # ------------------------------------------------------------------

    def cleanup(self):
        """Stop all running workers. Called by app.aboutToQuit before process exits."""
        self._mem_timer.stop()
        # Persist window geometry if still visible -- covers the force-quit
        # hotkey path (_force_quit calls cleanup() directly, bypassing
        # closeEvent, while the window is still fully visible). If already
        # hidden (closed-to-tray earlier), skip: closeEvent already
        # captured the last-visible geometry and a hidden window's
        # reported state can be stale.
        try:
            if self.isVisible():
                _persist_window_geometry(self, self.ui_state)
        except Exception:
            pass
        # Stop Win32 global hotkey listener first so the message pump
        # exits before the overlay it controls disappears.
        try:
            listener = getattr(self, "_global_hotkey_listener", None)
            if listener is not None:
                listener.stop()
                self._global_hotkey_listener = None
        except Exception:
            pass
        # Stop foreground watcher (just a QTimer)
        try:
            fg = getattr(self, "_fg_watcher", None)
            if fg is not None:
                fg.stop()
                self._fg_watcher = None
        except Exception:
            pass
        # Persist overlay geometry + lock state on shutdown
        try:
            if getattr(self, "_matchup_overlay", None) is not None:
                from gui.state_keys import OVERLAY_GEOMETRY, OVERLAY_LOCKED
                self.ui_state.set(
                    OVERLAY_GEOMETRY,
                    list(self._matchup_overlay.geometry_tuple()),
                )
                self.ui_state.set(
                    OVERLAY_LOCKED, self._matchup_overlay.is_locked()
                )
                self._matchup_overlay.close()
        except Exception:
            pass
        # Stop live-tail watcher (was previously in a dead-coded closeEvent)
        try:
            if hasattr(self, "_mtga_watcher"):
                self._mtga_watcher.stop()
        except Exception:
            pass
        try:
            if hasattr(self, "_mtgo_snapshot"):
                self._mtgo_snapshot.stop()
        except Exception:
            pass
        # Stop launch-time auto-sync worker if still running
        try:
            if getattr(self, "_launch_sync_worker", None) is not None:
                from gui.worker_utils import stop_worker
                stop_worker(self._launch_sync_worker)
                self._launch_sync_worker = None
        except Exception:
            pass
        # Stop background scrape worker
        if getattr(self, "_scrape_worker", None) is not None:
            try:
                self._scrape_worker.blockSignals(True)
                self._scrape_worker.quit()
                self._scrape_worker.wait(2000)
            except RuntimeError:
                pass
            self._scrape_worker = None
        # Delegate cleanup to ALL tabs that hold workers
        for tab in (
            self._dash, self._deck, self._heatmap, self._charts,
            self._simulate, self._calibration, self._preds,
            self._claude, self._set_analysis, self._search,
            self._my_decks, self._match_log, self._kb,
            self._tourney, self._puzzles, self._settings,
        ):
            if hasattr(tab, "cleanup"):
                try:
                    tab.cleanup()
                except Exception:
                    pass
        # Workers cancelled mid-run are parked until their thread ends
        # (gui.worker_utils._RETIRED); wait for them before teardown.
        try:
            from gui.worker_utils import stop_retired
            stop_retired()
        except Exception:
            pass
        # Everything above (geometry, overlay geometry/lock, and anything
        # else set() during this method) only *scheduled* a 250ms debounced
        # disk save. cleanup() is called from the force-quit path
        # (_force_quit -> QApplication.exit(0), then a belt-and-braces
        # os._exit(0) ~1.5s later) and from aboutToQuit right before the
        # process tears down -- either can end before that timer ever
        # fires, silently dropping everything persisted above. Flush once,
        # unconditionally, at the very end so the writes actually land.
        try:
            self.ui_state.flush()
        except Exception:
            pass

    def set_tray(self, tray):
        """Called by run_gui.py after the tray icon is created."""
        self._tray = tray
        tray.set_run_now_callback(self._background_scrape)

    def closeEvent(self, event):
        """Minimize to tray instead of quitting — but only for user-initiated close.

        event.spontaneous() is True when the close came from the window system
        (user clicking X, Alt+F4, etc.) and False when generated programmatically
        (e.g. widget deletion cascade, deleteLater on child widgets).
        Only hide-to-tray on spontaneous events to prevent the window from
        disappearing during background operations like heatmap loads.
        """
        # Persist window geometry/maximized state before anything else --
        # the window is still fully visible/valid here (hide-to-tray, if
        # it happens, is below). Then flush persisted UI state on every
        # close (spontaneous or not).
        try:
            _persist_window_geometry(self, self.ui_state)
        except Exception:
            pass
        try:
            self.ui_state.flush()
        except Exception:
            pass

        # _force_quit sets this flag; honor it so the close goes through
        if getattr(self, "_force_closing", False):
            event.accept()
            return

        if not event.spontaneous():
            # Programmatic close event — accept it normally, do NOT hide to tray
            event.ignore()
            return

        # Hide to tray only if the tray icon is actually visible.
        tray_usable = (
            self._tray is not None
            and self._tray.isSystemTrayAvailable()
            and self._tray.isVisible()
        )
        if tray_usable:
            event.ignore()
            self.hide()
            # Show balloon only on first close-to-tray so it doesn't nag every time
            from gui.tray_icon import read_scrape_state, _STATE_FILE
            import json, os
            state = read_scrape_state()
            if not state.get("balloon_shown"):
                self._tray.showMessage(
                    "MTG Meta Analyzer",
                    "Running in the background. Right-click the tray icon to open or exit.",
                    self._tray.MessageIcon.Information,
                    3000,
                )
                try:
                    state["balloon_shown"] = True
                    os.makedirs(os.path.dirname(_STATE_FILE), exist_ok=True)
                    with open(_STATE_FILE, "w") as _f:
                        json.dump(state, _f, indent=2)
                except Exception:
                    pass
        else:
            event.accept()
