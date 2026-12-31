"""
Theme module — single source of truth for the GUI design system.

Modern dark theme inspired by untapped.gg, mobalytics, and Discord.
Uses Inter font family for clean, professional typography.

Call apply_theme(app) once at startup before any windows are shown.
"""
import os
from PyQt6.QtWidgets import QApplication
from PyQt6.QtGui import QPalette, QColor, QFontDatabase, QFont

# ── Colour tokens ──────────────────────────────────────────────────────────
BG        = "#111219"   # main background — near black
PANEL     = "#1a1b27"   # card / panel surface
INPUT     = "#1f2133"   # input fields / deeper surface
ALT_ROW   = "#1e1f2d"   # alternating table row
SURFACE   = "#252639"   # elevated surface (modals, popovers)
BORDER    = "#2d2e3f"   # subtle panel border
BORDER_LO = "#242536"   # very subtle separator

ACCENT    = "#5eb5cf"   # primary cyan — softer, more refined
ACCENT2   = "#7c8da4"   # secondary — cool grey-blue
ACCENT_DK = "#3d8ba3"   # darker cyan (pressed / active states)
ACCENT_LT = "#8ad4eb"   # lighter cyan (hover glow)

TEXT      = "#e4e6ed"   # primary text — warm white
TEXT_DIM  = "#7a8194"   # secondary / labels
TEXT_OFF  = "#4a5060"   # disabled / placeholder

BTN_FG    = "#0c0d14"   # text on primary buttons
WHITE     = "#ffffff"

# Status colors
OK        = "#34d058"   # softer green
WARN      = "#f0a030"   # warm amber
ERR       = "#f04040"   # softer red

# Tinted panel backgrounds for info / warning / success callouts
INFO_BG      = "#1e2d40"   # dark blue tint for neutral info boxes
WARN_BG      = "#2a2a1a"   # dark yellow tint for pair-down / caution boxes
SUCCESS_BG   = "#1e3a22"   # dark green tint for success / all-clear boxes
ERR_BG       = "#3a1e1e"   # dark red tint for error / dead-data banners (added 2026-09-20)
HILITE       = "#f0c020"   # yellow callout text (highlighted headings)

# ── Spacing scale ─────────────────────────────────────────────────────────
# Use these for setContentsMargins() and setSpacing() instead of raw ints.
# Sticking to a 4px grid keeps vertical rhythm consistent across tabs.
SPACE_XS =  4    # inside buttons, tight row gaps
SPACE_SM =  8    # field-to-field, inline filter bars
SPACE_MD = 12    # section-to-section inside a pane
SPACE_LG = 20    # tab outer margins, major layout breaks
SPACE_XL = 32    # dialog paddings, top-level hero gutters

# ── Type scale (UI kit, 2026-09-27) ─────────────────────────────────────────
# Five sizes cover every surface. New code picks one of these instead of a
# raw px value (the style-debt ratchet test counts raw font-size literals).
FONT_XS   = 10   # captions, table footnotes
FONT_SM   = 11   # labels, secondary text
FONT_MD   = 12   # body (the global default)
FONT_LG   = 14   # section titles, card values in dense strips
FONT_XL   = 20   # stat-card hero numbers
FONT_HERO = 26   # page hero numbers (rare)

# ── Radii (UI kit) ────────────────────────────────────────────────────────
RADIUS_SM = 4    # chips, pills, small buttons
RADIUS    = 6    # inputs, buttons
RADIUS_LG = 10   # cards, panels, toasts

# ── Result semantics (UI kit) ─────────────────────────────────────────────
# Win/loss colors are the ONLY saturated colors besides ACCENT. Everything
# else stays neutral -- that restraint is most of the "clean" feel.
WIN       = OK
LOSS      = ERR
DRAW      = TEXT_DIM
WIN_BG    = "rgba(52, 208, 88, 0.14)"
LOSS_BG   = "rgba(240, 64, 64, 0.14)"
ACCENT_BG = "rgba(94, 181, 207, 0.12)"

# Sidebar navigation geometry (UI kit)
SIDEBAR_W      = 196
SIDEBAR_ITEM_H = 40

# ── Dialog size tiers ─────────────────────────────────────────────────────
# (width, height) minimums for QDialog.setMinimumSize(). Keep dialog
# proportions consistent so they feel like part of one system.
DIALOG_SM = (500, 450)    # form dialogs (match log, deck input, SB plan)
DIALOG_MD = (680, 540)    # drill-down dialogs (deck detail, event peers)
DIALOG_LG = (900, 620)    # rich dialogs (archetype detail w/ tabs)

# Chart colour palette — curated, not neon
CHART_PALETTE = [
    "#5eb5cf", "#f04040", "#34d058", "#f0a030", "#a078e0",
    "#40c8e8", "#e868c8", "#b8e040", "#f0a0b8", "#50b0a0",
    "#c8a0f0", "#c09048", "#d0b888", "#e06840", "#90e8c0",
]
CHART_BG    = "#111219"
CHART_PANEL = "#1a1b27"
CHART_GRID  = "#2d2e3f"

# ── Matplotlib nav-toolbar compaction (GR-3, additive) ──────────────────────
# The stock NavigationToolbar2QT renders at ~49px tall (24px icons + the base
# QToolBar QSS padding below, sized for a generic toolbar) which reads as
# oversized/generic against the rest of the app chrome. gui/widgets/
# chart_canvas.py uses these to shrink it to a compact icon-only bar, paired
# with the additive `QToolBar#mplNavToolbar` QSS rule further down.
CHART_TOOLBAR_ICON_PX = 16   # NavigationToolbar2QT.setIconSize()
CHART_TOOLBAR_MAX_H   = 32   # hard ceiling asserted by the GR-3 gate

# ── Shared timeframe selector options ──────────────────────────────────────
# (label, weeks_or_None)   None = All Time (no date filter)
TIMEFRAME_OPTIONS: list[tuple[str, int | None]] = [
    ("1 week",   1),
    ("2 weeks",  2),
    ("4 weeks",  4),
    ("8 weeks",  8),
    ("3 months", 13),
    ("6 months", 26),
    ("1 year",   52),
    ("2 years",  104),
    ("All Time", None),
]
TIMEFRAME_DEFAULT = "2 weeks"

# ── MTG mana color pips — official Wizards hex values ──────────────────────
MANA_COLORS = {
    "W": "#F9FAF4",   # white/cream
    "U": "#0E68AB",   # blue
    "B": "#150B00",   # black
    "R": "#D3202A",   # red
    "G": "#00733E",   # green
}

_GUILD_COLORS = {
    "azorius": "WU",  "dimir": "UB",   "rakdos": "BR",  "gruul": "RG",
    "selesnya": "WG", "orzhov": "WB",  "izzet": "UR",   "golgari": "BG",
    "boros": "WR",    "simic": "UG",
    "esper": "WUB",   "jeskai": "WUR", "mardu": "WBR",  "naya": "WRG",
    "bant": "WUG",    "grixis": "UBR", "sultai": "UBG", "temur": "URG",
    "jund": "BRG",    "abzan": "WBG",
    "domain": "WUBRG",
    "4c": "WUBR",     "5c": "WUBRG",
    "mono-white": "W", "mono-blue": "U", "mono-black": "B",
    "mono-red":   "R", "mono-green":  "G",
    "monowhite":  "W", "monoblue":    "U", "monoblack":   "B",
    "monored":    "R", "monogreen":   "G",
    "weenie white": "W", "white": "W", "blue": "U", "black": "B",
    "red": "R", "green": "G",
}


def color_identity(name: str) -> str:
    """Infer MTG color identity from an archetype name. Returns e.g. 'UR', 'WG'."""
    nl = name.lower()
    for kw, ci in sorted(_GUILD_COLORS.items(), key=lambda x: -len(x[0])):
        if kw in nl:
            return ci
    return _colors_from_decks(name)


_DECK_COLORS: dict = {}


def _colors_from_decks(name: str) -> str:
    """Colors of a deck whose name states none ("Superior Reanimator", "Four-Color
    Control", "Amulet Titan"): read from the non-land cards of its 30 newest lists.
    A color counts at 12%+ of the colored copies. "" when the DB has nothing."""
    if name in _DECK_COLORS:
        return _DECK_COLORS[name]
    out = ""
    try:
        from db.database import get_connection
        conn = get_connection()
        try:
            rows = conn.execute(
                """
                SELECT cd.color_identity AS ci, SUM(dc.quantity) AS q
                FROM (SELECT id FROM decks WHERE archetype = ? ORDER BY id DESC LIMIT 30) d
                JOIN deck_cards dc ON dc.deck_id = d.id AND dc.is_sideboard = 0
                JOIN cards c ON c.id = dc.card_id
                JOIN card_data cd ON cd.name = c.name
                WHERE COALESCE(cd.type_line, '') NOT LIKE '%Land%'
                GROUP BY 1
                """, (name,)).fetchall()
        finally:
            conn.close()
        tally = {ch: 0 for ch in "WUBRG"}
        for r in rows:
            for ch in (r["ci"] or ""):
                if ch in tally:
                    tally[ch] += r["q"]
        total = sum(tally.values())
        if total:
            out = "".join(ch for ch in "WUBRG" if tally[ch] / total >= 0.12)
    except Exception:
        out = ""
    _DECK_COLORS[name] = out
    return out


def make_pip_widget(identity: str):
    """
    Return a QWidget of colored circle pips for a mana identity string.
    Each pip is drawn with QPainter.drawEllipse() — the only reliable way
    to get true circles in Qt (stylesheet border-radius doesn't clip bg).
    """
    from PyQt6.QtWidgets import QWidget, QHBoxLayout
    from PyQt6.QtGui import QPainter, QColor, QPen, QBrush
    from PyQt6.QtCore import Qt

    class _Pip(QWidget):
        def __init__(self, color_hex: str, border: bool = False, parent=None):
            super().__init__(parent)
            self._c = QColor(color_hex)
            self._b = border
            self.setFixedSize(12, 12)
            self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
            self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

        def paintEvent(self, _e):
            p = QPainter(self)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            if self._b:
                p.setPen(QPen(QColor(180, 180, 180, 140), 1.2))
            else:
                p.setPen(QPen(QColor(50, 50, 60, 120), 0.8))
            p.setBrush(QBrush(self._c))
            p.drawEllipse(1, 1, 10, 10)
            p.end()

    w = QWidget()
    w.setStyleSheet("background: transparent;")
    hl = QHBoxLayout(w)
    hl.setContentsMargins(4, 0, 4, 0)
    hl.setSpacing(3)
    for ch in identity:
        # Pure black (#150B00) is near-invisible on dark bg
        color = "#6a5a50" if ch == "B" else MANA_COLORS.get(ch, "#888888")
        hl.addWidget(_Pip(color, border=(ch == "W")))
    hl.addStretch()
    return w

# ── Font setup ─────────────────────────────────────────────────────────────
_FONTS_DIR = os.path.join(os.path.dirname(__file__), "fonts")

def _load_fonts():
    """Register bundled fonts with Qt. Returns the heading font family name."""
    loaded_family = None
    for fname in ("Inter-Regular.ttf", "Inter-Medium.ttf",
                  "Inter-SemiBold.ttf", "Inter-Bold.ttf"):
        fpath = os.path.join(_FONTS_DIR, fname)
        if os.path.exists(fpath):
            fid = QFontDatabase.addApplicationFont(fpath)
            if fid >= 0 and loaded_family is None:
                families = QFontDatabase.applicationFontFamilies(fid)
                if families:
                    loaded_family = families[0]

    # Also load Orbitron as a fallback / special use
    orbitron_path = os.path.join(_FONTS_DIR, "Orbitron.ttf")
    if os.path.exists(orbitron_path):
        QFontDatabase.addApplicationFont(orbitron_path)

    return loaded_family or "Segoe UI"


HEADING_FONT = None    # resolved at runtime by apply_theme()
BODY_FONT    = "Inter"

# ── Full Qt stylesheet ──────────────────────────────────────────────────────

def _build_stylesheet(heading: str) -> str:
    """Build the full application stylesheet using the resolved font family."""
    return f"""
    /* ── Global ──────────────────────────────────────────────── */
    * {{
        font-family: "{heading}", "Segoe UI", "Arial", sans-serif;
        font-size: 12px;
        color: {TEXT};
    }}
    QWidget {{
        background: {BG};
    }}

    /* ── Tab bar — modern underline style ──────────────────────── */
    QTabWidget::pane {{
        border: none;
        border-top: 1px solid {BORDER};
    }}
    QTabBar {{
        background: {PANEL};
        border: none;
    }}
    QTabBar::tab {{
        background: transparent;
        color: {TEXT_DIM};
        padding: 11px 20px;
        border: none;
        border-bottom: 2px solid transparent;
        font-family: "{heading}", "Segoe UI", sans-serif;
        font-size: 11px;
        font-weight: 600;
        letter-spacing: 0.5px;
        margin: 0;
        min-width: 90px;
    }}
    QTabBar::tab:selected {{
        color: {ACCENT};
        border-bottom: 2px solid {ACCENT};
        background: rgba(94, 181, 207, 0.06);
    }}
    QTabBar::tab:hover:!selected {{
        color: {TEXT};
        background: rgba(255, 255, 255, 0.03);
    }}

    /* ── Section headers (QLabel used as section titles) ──────── */
    QLabel[class="section-header"] {{
        font-family: "{heading}", "Segoe UI", sans-serif;
        font-size: 13px;
        font-weight: 600;
        color: {TEXT};
        letter-spacing: 0.3px;
    }}

    /* ── Panels / GroupBox ────────────────────────────────────── */
    QGroupBox {{
        background: {PANEL};
        border: 1px solid {BORDER};
        border-radius: 8px;
        margin-top: 14px;
        padding: 14px 10px 10px 10px;
        color: {TEXT_DIM};
        font-family: "{heading}", "Segoe UI", sans-serif;
        font-size: 11px;
        font-weight: 600;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 8px;
        color: {TEXT};
    }}

    /* ── Inputs ───────────────────────────────────────────────── */
    QComboBox, QSpinBox, QLineEdit, QPlainTextEdit,
    QTextBrowser, QDateEdit {{
        background: {INPUT};
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 6px;
        padding: 5px 10px;
        selection-background-color: {ACCENT};
        selection-color: {BTN_FG};
    }}
    QComboBox:focus, QSpinBox:focus, QLineEdit:focus,
    QPlainTextEdit:focus, QDateEdit:focus {{
        border-color: {ACCENT};
    }}
    QComboBox::drop-down {{
        border: none;
        width: 24px;
        border-top-right-radius: 6px;
        border-bottom-right-radius: 6px;
    }}
    QComboBox::down-arrow {{
        image: none;
        border-left: 4px solid transparent;
        border-right: 4px solid transparent;
        border-top: 5px solid {TEXT_DIM};
        width: 0; height: 0;
    }}
    QComboBox:hover::down-arrow {{
        border-top-color: {ACCENT};
    }}
    QComboBox QAbstractItemView {{
        background: {PANEL};
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 6px;
        selection-background-color: rgba(94, 181, 207, 0.2);
        selection-color: {ACCENT_LT};
        padding: 4px;
        outline: none;
    }}
    QComboBox QAbstractItemView::item {{
        padding: 5px 10px;
        border-radius: 4px;
    }}
    QComboBox QAbstractItemView::item:hover {{
        background: rgba(94, 181, 207, 0.12);
    }}
    QSpinBox::up-button, QSpinBox::down-button {{
        width: 0; border: none;
    }}

    /* ── Scrollbars — slim, modern ────────────────────────────── */
    QScrollBar:vertical   {{ background: transparent; width:  6px; border: none; margin: 2px; }}
    QScrollBar:horizontal {{ background: transparent; height: 6px; border: none; margin: 2px; }}
    QScrollBar::handle:vertical,
    QScrollBar::handle:horizontal {{
        background: {BORDER};
        border-radius: 3px;
        min-height: 24px;
        min-width: 24px;
    }}
    QScrollBar::handle:vertical:hover,
    QScrollBar::handle:horizontal:hover {{ background: {TEXT_DIM}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}

    /* ── Table — clean, spacious ─────────────────────────────── */
    QTableWidget {{
        background: {PANEL};
        gridline-color: {BORDER_LO};
        border: 1px solid {BORDER};
        border-radius: 8px;
        alternate-background-color: {ALT_ROW};
        outline: none;
        /* the row behind a selected item: without these Qt paints the palette's
           solid highlight there and pale text on it is unreadable */
        selection-background-color: rgba(94, 181, 207, 0.15);
        selection-color: {ACCENT_LT};
    }}
    QTableWidget::item {{
        padding: 4px 8px;
        border: none;
    }}
    QTableWidget::item:selected {{
        background: rgba(94, 181, 207, 0.15);
        color: {ACCENT_LT};
    }}
    /* the same when the table does not have focus: without this Qt paints the
       palette's solid highlight under pale text and the selected row is unreadable */
    QTableWidget::item:selected:!active {{
        background: rgba(94, 181, 207, 0.15);
        color: {ACCENT_LT};
    }}
    QHeaderView::section {{
        background: {INPUT};
        color: {TEXT_DIM};
        border: none;
        border-right: 1px solid {BORDER_LO};
        border-bottom: 1px solid {BORDER};
        padding: 7px 10px;
        font-family: "{heading}", "Segoe UI", sans-serif;
        font-size: 10px;
        font-weight: 600;
        letter-spacing: 0.5px;
        text-transform: uppercase;
    }}
    QHeaderView::section:hover {{ background: {SURFACE}; color: {TEXT}; }}
    QHeaderView::section:first {{ border-top-left-radius: 8px; }}
    QHeaderView::section:last {{ border-top-right-radius: 8px; border-right: none; }}

    /* ── Progress bars ────────────────────────────────────────── */
    QProgressBar {{
        border: 1px solid {BORDER};
        border-radius: 4px;
        background: {INPUT};
        color: {TEXT};
        text-align: center;
        height: 20px;
        font-size: 11px;
    }}
    QProgressBar::chunk {{
        background: qlineargradient(
            x1:0, y1:0, x2:1, y2:0,
            stop:0 {ACCENT_DK}, stop:1 {ACCENT}
        );
        border-radius: 3px;
    }}

    /* ── Checkboxes ───────────────────────────────────────────── */
    QCheckBox {{ color: {TEXT_DIM}; spacing: 8px; }}
    QCheckBox:hover {{ color: {TEXT}; }}
    QCheckBox::indicator {{
        width: 16px; height: 16px;
        border: 1.5px solid {BORDER};
        border-radius: 4px;
        background: {INPUT};
    }}
    QRadioButton::indicator {{
        width: 12px; height: 12px;
        border: 2px solid {TEXT_DIM};
        border-radius: 8px;
        background: {INPUT};
    }}
    QRadioButton::indicator:checked {{
        background: {ACCENT};
        border-color: {ACCENT};
    }}
    QCheckBox::indicator:hover {{
        border-color: {ACCENT};
    }}
    QCheckBox::indicator:checked {{
        background: {ACCENT};
        border-color: {ACCENT};
    }}

    /* ── Splitters ────────────────────────────────────────────── */
    QSplitter::handle:horizontal {{ background: {BORDER_LO}; width:  1px; }}
    QSplitter::handle:vertical   {{ background: {BORDER_LO}; height: 1px; }}

    /* ── Status bar ───────────────────────────────────────────── */
    QStatusBar {{
        background: {PANEL};
        color: {TEXT_DIM};
        border-top: 1px solid {BORDER};
        font-size: 11px;
        padding: 2px 8px;
    }}
    QStatusBar QLabel {{ color: {TEXT_DIM}; background: transparent; }}

    /* ── Tool tips — floating card style ──────────────────────── */
    QToolTip {{
        background: {SURFACE};
        color: {TEXT};
        border: 1px solid {BORDER};
        border-radius: 6px;
        padding: 6px 10px;
        font-size: 11px;
    }}

    /* ── Labels (default) ─────────────────────────────────────── */
    QLabel {{ color: {TEXT_DIM}; background: transparent; }}

    /* ── Matplotlib nav toolbar ───────────────────────────────── */
    QToolBar {{
        background: {PANEL};
        border: none;
        border-top: 1px solid {BORDER_LO};
        spacing: 4px;
        padding: 3px 6px;
    }}
    QToolBar QToolButton {{
        background: transparent;
        color: {TEXT_DIM};
        border: 1px solid transparent;
        border-radius: 4px;
        padding: 4px 6px;
    }}
    QToolBar QToolButton:hover {{
        background: rgba(94, 181, 207, 0.1);
        border-color: {BORDER};
        color: {ACCENT};
    }}
    QToolBar QToolButton:pressed {{ background: rgba(94, 181, 207, 0.2); }}

    /* ── Frames ───────────────────────────────────────────────── */
    QFrame[frameShape="4"] {{ color: {BORDER_LO}; }}  /* HLine */
    QFrame[frameShape="5"] {{ color: {BORDER_LO}; }}  /* VLine */

    /* ── Dialog / wizard ──────────────────────────────────────── */
    QDialog {{ background: {BG}; border-radius: 8px; }}
    QStackedWidget {{ background: {BG}; }}

    /* ── Menu (context menus) ─────────────────────────────────── */
    QMenu {{
        background: {PANEL};
        border: 1px solid {BORDER};
        border-radius: 6px;
        padding: 4px;
    }}
    QMenu::item {{
        padding: 6px 24px 6px 12px;
        border-radius: 4px;
    }}
    QMenu::item:selected {{
        background: rgba(94, 181, 207, 0.15);
        color: {ACCENT_LT};
    }}
    QMenu::separator {{
        height: 1px;
        background: {BORDER};
        margin: 4px 8px;
    }}

    /* ── Matplotlib nav toolbar -- compact variant (GR-3, additive) ──────
       Scoped by objectName ("mplNavToolbar", set in chart_canvas.py) so it
       only tightens the chart canvas's own NavigationToolbar2QT (the sole
       QToolBar instance in the app) without touching the generic QToolBar
       rule above. Paired with setIconSize()/setMaximumHeight() in code --
       CSS padding alone can't shrink the icon bitmap itself. */
    QToolBar#mplNavToolbar {{
        padding: 1px 4px;
        spacing: 3px;
    }}
    QToolBar#mplNavToolbar QToolButton {{
        padding: 1px 4px;
        border-radius: 3px;
    }}
    """


# ── Apply theme ────────────────────────────────────────────────────────────

def apply_theme(app: QApplication):
    """
    Call once at startup. Loads Inter, sets Qt palette, applies stylesheet.
    """
    global HEADING_FONT
    app.setStyle("Fusion")

    HEADING_FONT = _load_fonts()

    pal = QPalette()
    pal.setColor(QPalette.ColorRole.Window,          QColor(BG))
    pal.setColor(QPalette.ColorRole.WindowText,      QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Base,            QColor(INPUT))
    pal.setColor(QPalette.ColorRole.AlternateBase,   QColor(ALT_ROW))
    pal.setColor(QPalette.ColorRole.ToolTipBase,     QColor(SURFACE))
    pal.setColor(QPalette.ColorRole.ToolTipText,     QColor(TEXT))
    pal.setColor(QPalette.ColorRole.Text,            QColor(TEXT))
    pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_OFF))
    pal.setColor(QPalette.ColorRole.Button,          QColor(PANEL))
    pal.setColor(QPalette.ColorRole.ButtonText,      QColor(TEXT))
    pal.setColor(QPalette.ColorRole.BrightText,      QColor(WHITE))
    pal.setColor(QPalette.ColorRole.Link,            QColor(ACCENT))
    pal.setColor(QPalette.ColorRole.Highlight,       QColor(ACCENT))
    pal.setColor(QPalette.ColorRole.HighlightedText, QColor(BTN_FG))
    pal.setColor(QPalette.ColorGroup.Disabled,
                 QPalette.ColorRole.Text,       QColor(TEXT_OFF))
    pal.setColor(QPalette.ColorGroup.Disabled,
                 QPalette.ColorRole.ButtonText, QColor(TEXT_OFF))

    app.setPalette(pal)
    app.setStyleSheet(_build_stylesheet(HEADING_FONT) + kit_stylesheet(HEADING_FONT))

    return HEADING_FONT


def kit_stylesheet(heading: str = "Segoe UI") -> str:
    """Additive QSS for the UI kit (sidebar nav, cards, chips, toasts).

    Appended after _build_stylesheet() by apply_theme(). Every rule is keyed
    on an objectName or dynamic property, so nothing here restyles an
    existing widget that has not opted in.
    """
    return f"""
    /* ── Sidebar navigation (root QTabWidget, West) ───────────── */
    QTabWidget#rootTabs {{
        background: {PANEL};
    }}
    QTabWidget#rootTabs::pane {{
        background: {BG};
        border: none;
        border-left: 1px solid {BORDER_LO};
    }}
    QTabWidget#rootTabs > QTabBar {{
        background: {PANEL};
    }}
    QTabBar#sidebarTabBar {{
        background: {PANEL};
        border: none;
    }}
    QTabBar#sidebarTabBar::tab {{
        background: transparent;
        border: none;
        margin: 0;
        padding: 0;
    }}

    /* ── Cards ─────────────────────────────────────────────────── */
    QFrame[kit="card"] {{
        background: {PANEL};
        border: 1px solid {BORDER};
        border-radius: {RADIUS_LG}px;
    }}
    QFrame[kit="card"] QLabel {{
        background: transparent;
    }}
    QLabel[kit="card-label"] {{
        color: {TEXT_DIM};
        font-size: {FONT_SM}px;
        font-weight: 600;
        letter-spacing: 0.4px;
    }}
    QLabel[kit="card-value"] {{
        color: {TEXT};
        font-family: "{heading}", "Segoe UI", sans-serif;
        font-size: {FONT_XL}px;
        font-weight: 700;
    }}
    QLabel[kit="card-hint"] {{
        color: {TEXT_DIM};
        font-size: {FONT_XS}px;
    }}

    /* ── Chips (summary bar, filters) ─────────────────────────── */
    QLabel[kit="chip"] {{
        background: {INPUT};
        color: {TEXT_DIM};
        border: 1px solid {BORDER_LO};
        border-radius: {RADIUS_SM}px;
        padding: 2px 8px;
        font-size: {FONT_SM}px;
    }}
    QLabel[kit="chip-accent"] {{
        background: {ACCENT_BG};
        color: {ACCENT};
        border: 1px solid transparent;
        border-radius: {RADIUS_SM}px;
        padding: 2px 8px;
        font-size: {FONT_SM}px;
        font-weight: 600;
    }}

    /* ── Segmented control ─────────────────────────────────────── */
    QFrame[kit="segmented"] {{
        background: {INPUT};
        border: 1px solid {BORDER};
        border-radius: {RADIUS}px;
    }}
    QFrame[kit="segmented"] QPushButton {{
        background: transparent;
        color: {TEXT_DIM};
        border: none;
        border-radius: {RADIUS_SM}px;
        padding: 4px 12px;
        font-size: {FONT_SM}px;
        font-weight: 600;
    }}
    QFrame[kit="segmented"] QPushButton:hover {{
        color: {TEXT};
    }}
    QFrame[kit="segmented"] QPushButton:checked {{
        background: {SURFACE};
        color: {TEXT};
    }}

    /* ── Toasts ───────────────────────────────────────────────── */
    QFrame[kit="toast"] {{
        background: {SURFACE};
        border: 1px solid {BORDER};
        border-radius: {RADIUS_LG}px;
    }}
    QFrame[kit="toast"] QLabel {{
        background: transparent;
    }}
    """


def btn_primary(text: str = "") -> str:
    """Return a QPushButton stylesheet string for primary action buttons."""
    return (
        f"QPushButton {{ background: {ACCENT}; color: {BTN_FG}; border: none; "
        f"padding: 5px 20px; border-radius: 6px; font-weight: 600; "
        f"font-size: 12px; }}"
        f"QPushButton:hover {{ background: {ACCENT_LT}; }}"
        f"QPushButton:pressed {{ background: {ACCENT_DK}; }}"
        f"QPushButton:disabled {{ background: {BORDER}; color: {TEXT_OFF}; }}"
    )


def btn_secondary(text: str = "") -> str:  # noqa: ARG001
    """Return a QPushButton stylesheet for secondary / outline buttons."""
    return (
        f"QPushButton {{ background: rgba(94, 181, 207, 0.08); color: {ACCENT2}; "
        f"border: 1px solid {BORDER}; padding: 4px 16px; border-radius: 6px; "
        f"font-weight: 500; }}"
        f"QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; "
        f"background: rgba(94, 181, 207, 0.12); }}"
        f"QPushButton:disabled {{ color: {TEXT_OFF}; border-color: {BORDER_LO}; "
        f"background: transparent; }}"
    )


def btn_success() -> str:
    return (
        f"QPushButton {{ background: rgba(52, 208, 88, 0.12); color: {OK}; "
        f"border: 1px solid rgba(52, 208, 88, 0.3); padding: 4px 16px; "
        f"border-radius: 6px; font-weight: 600; }}"
        f"QPushButton:hover {{ background: rgba(52, 208, 88, 0.2); "
        f"border-color: rgba(52, 208, 88, 0.5); }}"
    )


def section_header_style() -> str:
    """Stylesheet for bold section headers inside tabs. Alias for h2_style."""
    return h2_style()


def h1_style() -> str:
    """Tab-level heading (one per tab). 18px, bold, accent-colored."""
    return (
        f"font-family: '{HEADING_FONT}', 'Segoe UI', sans-serif; "
        f"font-size: 18px; font-weight: 700; color: {TEXT}; "
        f"letter-spacing: 0.2px;"
    )


def h2_style() -> str:
    """Section header inside a tab. 13px, semibold."""
    return (
        f"font-family: '{HEADING_FONT}', 'Segoe UI', sans-serif; "
        f"font-size: 13px; font-weight: 600; color: {TEXT}; "
        f"letter-spacing: 0.3px;"
    )


def h3_style() -> str:
    """Sub-section label / field group heading. 11px, medium, dim."""
    return (
        f"font-family: '{HEADING_FONT}', 'Segoe UI', sans-serif; "
        f"font-size: 11px; font-weight: 500; color: {TEXT_DIM}; "
        f"letter-spacing: 0.5px; text-transform: uppercase;"
    )


def chat_bubble_style(accent_color: str) -> str:
    """Inline CSS for a chat-log bubble. `accent_color` picks the left border —
    e.g. ACCENT for user, OK for assistant, ERR for error."""
    return (
        f"background: {SURFACE}; border-left: 3px solid {accent_color}; "
        f"padding: 8px 10px; margin: 4px 0; border-radius: 3px;"
    )


def inline_code_style() -> str:
    """Inline CSS for <code>-style spans in rendered HTML."""
    return f"background: {INPUT}; padding: 0 3px; border-radius: 2px;"


# Winrate heatmap palette — 5-step green→grey→red gradient used anywhere
# a matchup cell needs a favorability tint. Kept here so all winrate-tinted
# surfaces (heatmap matrix, calibration matrix, matchup lists) share one source.
def winrate_bg(winrate: float):
    """Return a QColor background tint for a win-rate in [0.0, 1.0]."""
    from PyQt6.QtGui import QColor
    pct = winrate * 100
    if pct >= 60:
        return QColor(33, 120, 62)    # strong-favored green
    if pct >= 55:
        return QColor(38, 92, 54)     # favored green
    if pct >= 45:
        return QColor(48, 52, 66)     # even neutral slate
    if pct >= 40:
        return QColor(128, 50, 46)    # unfavored red
    return QColor(150, 42, 40)        # strong-unfavored red


def winrate_fg(winrate: float):
    """Return a QColor foreground that pairs with winrate_bg() at the same level."""
    from PyQt6.QtGui import QColor
    pct = winrate * 100
    if pct >= 60:
        return QColor(50, 220, 90)    # bright green
    if pct >= 55:
        return QColor(70, 190, 90)    # green
    if pct >= 45:
        return QColor(140, 145, 160)  # neutral grey
    if pct >= 40:
        return QColor(230, 90, 70)    # orange-red
    return QColor(240, 60, 50)        # bright red


# ── Low-N tint modulation (GR-8, additive) ──────────────────────────────────
# A matchup cell with a tiny sample size (e.g. "100% off 1 match") previously
# rendered exactly as fully-saturated as a well-supported cell at the same
# win rate (e.g. "60% off 50 matches"), which reads as equally trustworthy
# when it isn't. winrate_bg_n() reuses the SAME 5-step color bands as
# winrate_bg() (never modifies it -- purely additive) but scales the
# returned color's alpha by a simple ramp on sample size `n`: fully faded
# toward the panel background at n=0 (no data yet), ramping linearly up to
# fully opaque -- identical to winrate_bg()'s own un-modulated output --
# once n reaches LOW_N_THRESHOLD (20, the same N the rest of this codebase
# already treats as "robust enough to call real data": the default
# `min_matches` used for real-match eligibility in
# gui/tabs/heatmap_tab.py's `_CombinedWorker`). A well-supported cell
# therefore renders EXACTLY as it always has; only cells below that
# threshold visibly wash out. (An earlier version of this helper scaled
# alpha by analysis/wilson.py::wilson_bounds' confidence-interval width
# instead -- empirically verified via a rendered-pixel grab that its N=1
# vs N=20 delta was too subtle, only ~4 luminance units, because the
# Wilson interval is still fairly wide at n=20. The plain N-ramp below
# measures ~2x that delta and is simpler to reason about; analysis/wilson.py
# stays untouched either way.)
LOW_N_ALPHA_FLOOR = 135    # low-N cells stay a legible heatmap fill (was 70 --
                            # too faint once a whole format is sparse, e.g. the
                            # Dec Standard drought washed the entire grid flat)
LOW_N_THRESHOLD    = 20    # n at/above this renders fully opaque; also the
                            # tooltip's low-sample-size cutoff


def winrate_bg_n(winrate: float, n: int):
    """Return a QColor background tint for a win-rate, modulated by sample
    size `n` (GR-8): a simple linear alpha ramp from LOW_N_ALPHA_FLOOR at
    n=0 up to fully opaque (255) at n>=LOW_N_THRESHOLD. Same 5-step color
    bands as winrate_bg() -- only alpha changes -- so a 100%-off-1-match
    cell renders visibly more washed-out/less certain than a robust
    same-win-rate cell at n>=20. Does not read or modify
    winrate_bg()/winrate_fg()."""
    from PyQt6.QtGui import QColor

    base = winrate_bg(winrate)
    n = max(0, int(n))
    ramp = min(1.0, n / LOW_N_THRESHOLD)
    alpha = int(round(LOW_N_ALPHA_FLOOR + (255 - LOW_N_ALPHA_FLOOR) * ramp))
    return QColor(base.red(), base.green(), base.blue(), alpha)


NEUTRAL_CELL = (58, 62, 76)    # matchup cell: enough matches, no edge either way


def matchup_cell_neutral(winrate: float, n: int) -> bool:
    """True when a matchup cell has matches and the 95% range around its win
    rate still includes 50%: the grid should not paint an advantage the matches
    do not support. Applies at every count above 0 -- with a 20-match floor a
    tinted "80% (10)" looked surer than a grey 35-match cell beside it. A low
    count can still clear 50% (11 wins of 11) and then keeps its faded tint."""
    from analysis.tournament import matchup_edge
    return int(n or 0) > 0 and matchup_edge(winrate, int(n)) == ""


def matchup_cell_bg(winrate: float, n: int):
    """Background for a Matchup Data cell: neutral grey when
    matchup_cell_neutral(), otherwise winrate_bg_n() unchanged (so a supported
    cell keeps its green / red, faded when its match count is low)."""
    from PyQt6.QtGui import QColor
    if matchup_cell_neutral(winrate, n):
        return QColor(*NEUTRAL_CELL)
    return winrate_bg_n(winrate, n)


def empty_state_label(title: str, hint: str = ""):
    """Return a QLabel styled as a centered 'nothing here yet' placeholder.
    title is the headline, hint is a secondary call-to-action. Used by any
    tab whose primary surface can legitimately be empty (no saved decks,
    no scraped data yet, no logged matches, etc.)."""
    from PyQt6.QtWidgets import QLabel
    from PyQt6.QtCore import Qt
    body = (
        f"<div style='color: {TEXT_DIM}; text-align: center; line-height: 1.6;'>"
        f"<div style='font-size: 14px; color: {TEXT}; margin-bottom: 6px;'>"
        f"{title}</div>"
        + (f"<div style='font-size: 11px;'>{hint}</div>" if hint else "")
        + "</div>"
    )
    lbl = QLabel(body)
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    lbl.setTextFormat(Qt.TextFormat.RichText)
    lbl.setWordWrap(True)
    lbl.setStyleSheet(f"padding: {SPACE_LG}px; background: transparent;")
    return lbl


def friendly_error(e) -> str:
    """Convert a raw exception/message into a user-friendly error string."""
    msg = str(e).strip()
    lower = msg.lower()
    if "no such table" in lower:
        return "Database not set up yet. Run the setup wizard or fill_database.bat."
    if "database is locked" in lower or "locked" in lower:
        return "Database is busy. Try again in a few seconds."
    if "connection" in lower and "refused" in lower:
        return "Could not connect. Check your internet connection."
    if "timeout" in lower or "timed out" in lower:
        return "Request timed out. Try again or check your connection."
    if "index out of range" in lower or "list index" in lower:
        return "Unexpected data format. Check your input and try again."
    if "no module" in lower or "import" in lower:
        return "Missing dependency. Run: pip install -r requirements.txt"
    if "403" in msg or "forbidden" in lower:
        return "Access blocked by the website. Try again later."
    if "404" in msg or "not found" in lower:
        return "Data source not found. The URL may have changed."
    # Truncate long messages
    if len(msg) > 120:
        msg = msg[:117] + "..."
    return msg


def edge_fg(wr, n):
    """Colour for a matchup win rate with a match count: green / red only when
    the 95% range around it sits wholly above / below 50% (52% from 1,157
    matches still reaches 50%); dim under 20 matches; plain text otherwise.
    One rule for every screen -- see analysis.tournament.matchup_edge."""
    from PyQt6.QtGui import QColor
    from analysis.tournament import matchup_edge
    edge = matchup_edge(wr, n) if wr is not None else ""
    if edge:
        return QColor(WIN if edge == "ahead" else LOSS)
    return QColor(TEXT_DIM if (n or 0) < 20 else TEXT)
