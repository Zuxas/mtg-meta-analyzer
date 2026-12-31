"""
Reusable interactive matplotlib chart canvas for PyQt6.

All data loading runs in background QThread workers so the UI never blocks.
Drawing always happens on the main thread after the worker completes.

IMPORTANT: This module must be imported AFTER matplotlib.use("QtAgg") is
set in run_gui.py. Do NOT import analysis.charts here — it sets Agg backend
at module level and would conflict.
"""
import os, json, math
import numpy as np
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
import matplotlib.ticker as mticker
import matplotlib.colors as mcolors
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QLabel
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QSize
from PyQt6.QtGui import QFont

import gui.theme as theme
import matplotlib.colors as _mcolors
import matplotlib.dates as _mdates
from gui.theme import CHART_PALETTE as _PALETTE, CHART_BG as _BG, CHART_PANEL as _MID, CHART_GRID as _GRID
from db.database import DB_PATH as CENTRAL_DB_PATH

# ---------------------------------------------------------------------------
# Format event markers (set releases, B&R, rotations)
# ---------------------------------------------------------------------------

_EVENT_COLORS = {
    "set_release": "#42a5f5",   # blue
    "rotation":    "#f58231",   # orange
    "banlist":     "#e6194b",   # red
}

_FORMAT_EVENTS: dict = {}  # lazy-loaded


def _load_format_events() -> dict:
    global _FORMAT_EVENTS
    if _FORMAT_EVENTS:
        return _FORMAT_EVENTS
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        "format_events.json",
    )
    try:
        with open(path, encoding="utf-8") as f:
            _FORMAT_EVENTS = json.load(f)
    except Exception:
        _FORMAT_EVENTS = {}
    return _FORMAT_EVENTS


def _draw_event_markers(ax, x_labels: list[str], sorted_keys: list[str],
                        format_name: str, date_axis: bool = False):
    """Overlay vertical dashed lines for format events that fall within the chart range.

    date_axis: the chart's x axis is real datetimes (the Dashboard chart since
    2026-05-14), so a marker goes at the event's own date. Without it the marker
    was drawn at a bucket INDEX on a date axis -- x = 4 is early January 1970 --
    which stretched the axis across 56 years and crushed the lines into the right
    edge (seen 2026-12-29 on Modern / 8 weeks, the first window to contain a ban)."""
    from datetime import datetime as _dt
    events = _load_format_events().get(format_name.lower(), [])
    if not events or not sorted_keys:
        return

    # sorted_keys are bucket start dates like "2025-01-06"
    # x_labels are the shortened display versions like "01-06"
    first_date = sorted_keys[0]
    last_date  = sorted_keys[-1]

    in_range = []
    most_recent_before = None
    for ev in sorted(events, key=lambda e: e["date"]):
        d = ev["date"]
        if d < first_date:
            most_recent_before = ev  # track the last event before our window
        elif d <= last_date:
            in_range.append(ev)

    # Show the most recent prior event as a subtle label at left edge
    if most_recent_before and not in_range:
        color = _EVENT_COLORS.get(most_recent_before.get("type"), "#888888")
        # "B&R Aug26 (08-10)" alone at the edge read as a marker ON the first week
        ax.annotate(f'last change before this window: {most_recent_before.get("short", "")} '
                    f'({most_recent_before["date"]})',
                    xy=((_dt.strptime(first_date, "%Y-%m-%d") if date_axis else 0), 1.0),
                    xycoords=("data", "axes fraction"),
                    fontsize=7, color=color, ha="left", va="bottom",
                    clip_on=False, alpha=0.7)

    for ev in in_range:
        d = ev["date"]
        best_idx = 0
        for i, k in enumerate(sorted_keys):
            if k <= d:
                best_idx = i
        color = _EVENT_COLORS.get(ev.get("type"), "#888888")
        x = _dt.strptime(d, "%Y-%m-%d") if date_axis else best_idx
        ax.axvline(x=x, color=color, linestyle="--",
                   linewidth=1, alpha=0.6, zorder=1)
        ax.annotate(ev.get("short", ""),
                    xy=(x, 0.99),       # inside the plot: above it, it ran through the title
                    xycoords=("data", "axes fraction"),
                    rotation=90, fontsize=8, fontweight="bold", color=color,
                    ha="right", va="top", clip_on=False, alpha=0.85)


def _field_standings(format_name, since, until, **kw):
    """The decks a chart shows. A ban inside the window: the decks played since it."""
    from analysis.tournament import since_after_ban
    from analysis.win_rates import get_meta_standings, is_all_formats
    if since is not None and until is None and not is_all_formats(format_name):
        start, ban = since_after_ban(format_name, since)
        rows = get_meta_standings(format_name=format_name, since=start, **kw) if ban else []
        if len(rows) >= 5:
            return rows
    return get_meta_standings(format_name=format_name, since=since, until=until, **kw)


def fetch_chart_data(format_name, top, weeks, since, until, standings=None,
                     dedup_cross_source=True, unique_player_decks=False,
                     granularity="weekly"):
    """
    Load time-bucketed meta_share AND est_winpct for all archetypes in one pass.
    Designed to run in a DataLoadWorker; returns a dict or None.
    Result is cache-friendly — pass to ChartCanvas.draw_from_data() to draw.

    granularity: "weekly" (default) or "daily".
    """
    from analysis.win_rates import get_meta_standings, get_archetype_trend
    if standings is None:
        standings = _field_standings(
            format_name=format_name, min_appearances=2,
            top=top, since=since, until=until,
            dedup_cross_source=dedup_cross_source,
            unique_player_decks=unique_player_decks,
        )
    if not standings:
        return None

    archetypes = [s["archetype"] for s in standings]
    all_weeks  = set()
    meta_data  = {}
    winpct_data = {}
    sample_data = {}  # {arch: {bucket_key: appearances}}

    for arch in archetypes:
        weekly = get_archetype_trend(
            arch, format_name=format_name, weeks=weeks,
            since=since, until=until,
            dedup_cross_source=dedup_cross_source,
            unique_player_decks=unique_player_decks,
            granularity=granularity,
        )
        meta_data[arch]   = {w["week_start"]: w["meta_share"] for w in weekly}
        winpct_data[arch] = {w["week_start"]: w.get("est_winpct") for w in weekly}
        sample_data[arch] = {w["week_start"]: w["appearances"] for w in weekly}
        all_weeks.update(meta_data[arch].keys())

    if not all_weeks:
        return None

    return {
        "archetypes":   archetypes,
        "meta_data":    meta_data,
        "winpct_data":  winpct_data,
        "sample_data":  sample_data,
        "all_weeks":    all_weeks,
        "format_name":  format_name,
        "granularity":  granularity,
    }


def _shorten(name, max_len=22):
    return name if len(name) <= max_len else name[:max_len - 1] + "\u2026"


def _style_ax(ax, fig):
    fig.patch.set_facecolor(_BG)
    ax.set_facecolor(_MID)
    ax.tick_params(colors="white", labelsize=8)
    ax.grid(color=_GRID, linewidth=0.5, zorder=0)
    for spine in ax.spines.values():
        spine.set_edgecolor(_GRID)


def _subtitle(ax, text: str):
    """Add a dim italic subtitle below the main title."""
    ax.text(0.5, 1.01, text, transform=ax.transAxes,
            ha="center", va="bottom", fontsize=8,
            color="#888888", style="italic")


def _place_legend(fig, ax, handles=None, labels=None, **kwargs):
    """Place a legend OUTSIDE the axes (figure-level, upper-right corner)
    so its bbox can never intersect a plotted line's bbox (GR-3 gate) --
    the previous ax.legend(loc="upper left") landed INSIDE the axes and
    routinely overlapped the plotted lines themselves. Requires the shared
    Figure's constrained_layout engine (see ChartCanvas.__init__) to
    actually reserve the extra margin; matplotlib only supports the
    "outside ..." loc keyword on figure-level legends, not axes ones.
    Returns the Legend artist, or None if there are no labeled series to
    show (nothing to legend for a single/zero-series plot).

    ncol defaults to a rows-per-column cap (~10) rather than a flat 1: the
    "Top N" chart controls go up to N=20 (gui/tabs/charts.py's spinbox
    range), and a single-column legend with that many entries forces
    constrained_layout to squeeze the AXES DOWN TO A SLIVER to make
    vertical room for it (empirically ~38% of figure height at N=20, vs
    ~60%+ once it wraps to 2 columns) -- itself a "chrome clash" the GR-3
    gate's own bbox-intersection check doesn't catch, since a shrunk-but-
    non-overlapping axes still passes that check. Callers needing a
    specific column count (e.g. a small fixed multi-series dual-axis
    chart) can still pass ncol= explicitly to override this default."""
    if handles is None or labels is None:
        handles, labels = ax.get_legend_handles_labels()
    if not handles:
        return None
    # "outside right upper" = a column to the RIGHT of the axes, top-aligned.
    # "outside upper right" reserved a band ABOVE the axes as tall as the legend:
    # with 10 entries that was a fifth of the plot height left empty (Charts tab,
    # seen 2026-12-30).
    opts = dict(loc="outside right upper", fontsize=7, framealpha=0.92,
                labelcolor="white", facecolor=_BG, edgecolor=_GRID,
                ncol=max(1, math.ceil(len(labels) / 10)))
    opts.update(kwargs)
    return fig.legend(handles, labels, **opts)


def _timeframe_label(sorted_keys: list) -> str:
    """Build a human-readable date range string from sorted bucket keys."""
    if not sorted_keys:
        return "All Time"
    first, last = sorted_keys[0], sorted_keys[-1]
    return f"{first} to {last}"


# ---------------------------------------------------------------------------
# Background data-loading workers
# ---------------------------------------------------------------------------

class _MetaShareLoader(QThread):
    done  = pyqtSignal(object)   # dict with data, or None
    error = pyqtSignal(str)

    def __init__(self, format_name, top, weeks, since, until, standings=None):
        super().__init__()
        self.format_name = format_name
        self.top         = top
        self.weeks       = weeks
        self.since       = since
        self.until       = until
        self._standings  = standings   # pre-loaded standings to avoid a duplicate DB call

    def run(self):
        try:
            from analysis.win_rates import get_meta_standings, get_archetype_trend
            standings = self._standings
            if standings is None:
                standings = _field_standings(
                    format_name=self.format_name, min_appearances=2, top=self.top,
                    since=self.since, until=self.until,
                )
            if not standings:
                self.done.emit(None)
                return
            archetypes = [s["archetype"] for s in standings]
            all_weeks  = set()
            arch_data  = {}
            for arch in archetypes:
                weekly = get_archetype_trend(
                    arch, format_name=self.format_name, weeks=self.weeks,
                    since=self.since, until=self.until,
                )
                arch_data[arch] = {w["week_start"]: w["meta_share"] for w in weekly}
                all_weeks.update(arch_data[arch].keys())
            if not all_weeks:
                self.done.emit(None)
                return
            self.done.emit({"archetypes": archetypes,
                            "arch_data":  arch_data,
                            "all_weeks":  all_weeks,
                            "format_name": self.format_name})
        except Exception as e:
            self.error.emit(str(e))


class _TrendLoader(QThread):
    done  = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, archetype, format_name, weeks, since, until):
        super().__init__()
        self.archetype   = archetype
        self.format_name = format_name
        self.weeks       = weeks
        self.since       = since
        self.until       = until

    def run(self):
        try:
            from analysis.win_rates import get_archetype_trend
            weekly = get_archetype_trend(
                self.archetype, format_name=self.format_name, weeks=self.weeks,
                since=self.since, until=self.until,
            )
            self.done.emit(weekly if weekly else None)
        except Exception as e:
            self.error.emit(str(e))


class _CompareLoader(QThread):
    """Load trend data for multiple archetypes to overlay on one chart."""
    done  = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, archetypes, format_name, weeks, since, until):
        super().__init__()
        self.archetypes  = archetypes
        self.format_name = format_name
        self.weeks       = weeks
        self.since       = since
        self.until       = until

    def run(self):
        try:
            from analysis.win_rates import get_archetype_trend
            all_weeks = set()
            arch_data = {}
            for arch in self.archetypes:
                weekly = get_archetype_trend(
                    arch, format_name=self.format_name, weeks=self.weeks,
                    since=self.since, until=self.until,
                )
                arch_data[arch] = {w["week_start"]: w["meta_share"] for w in weekly}
                all_weeks.update(arch_data[arch].keys())
            if not all_weeks:
                self.done.emit(None)
                return
            self.done.emit({
                "archetypes":  self.archetypes,
                "arch_data":   arch_data,
                "all_weeks":   all_weeks,
                "format_name": self.format_name,
            })
        except Exception as e:
            self.error.emit(str(e))


class _HeatmapLoader(QThread):
    done  = pyqtSignal(object)
    error = pyqtSignal(str)

    def __init__(self, format_name, top, min_appearances, since, until):
        super().__init__()
        self.format_name     = format_name
        self.top             = top
        self.min_appearances = min_appearances
        self.since           = since
        self.until           = until

    def run(self):
        try:
            from analysis.win_rates import get_matchup_matrix
            data = get_matchup_matrix(
                format_name=self.format_name,
                min_appearances=self.min_appearances,
                since=self.since, until=self.until, top=self.top,
            )
            self.done.emit(data if data else None)
        except Exception as e:
            self.error.emit(str(e))


# ---------------------------------------------------------------------------
# Chart canvas widget
# ---------------------------------------------------------------------------

# Win-rate smoothing: a point is drawn only when its 3-bucket window holds at
# least MIN_WINDOW_N appearances; points under FULL_ALPHA_N are faded.
MIN_WINDOW_N = 3
FULL_ALPHA_N = 10


def archetype_color(index: int) -> str:
    """The colour of the archetype at `index` in the chart data's FULL archetype
    list -- the same index the Dashboard selector uses for its dot, so a line
    keeps its colour however many archetypes are toggled off (2026-10-01:
    colouring by position among the CHECKED archetypes shifted every colour on
    each toggle and made the selector dots disagree with the lines)."""
    return _PALETTE[index % len(_PALETTE)]


def smooth_win_rate(values, samples, min_window_n=MIN_WINDOW_N):
    """Sample-weighted 3-bucket rolling win rate.

    values: per-bucket win % (None = no data); samples: per-bucket appearances.
    Returns (smoothed, window_n): smoothed[j] is the appearance-weighted mean of
    buckets j-1..j+1, or None when that window holds fewer than `min_window_n`
    appearances (a 1-game 0% or 100% bucket no longer swings the line)."""
    out, ns = [], []
    for j in range(len(values)):
        tot = wsum = 0.0
        for k in range(max(0, j - 1), min(len(values), j + 2)):
            if values[k] is not None and samples[k] > 0:
                tot += samples[k]
                wsum += values[k] * samples[k]
        ns.append(int(tot))
        out.append(wsum / tot if tot >= min_window_n else None)
    return out, ns

def _no_data_hint() -> str:
    """A second line telling the user what would actually fix an empty chart.

    Branches on whether the database has ANY events, because the two cases
    have opposite fixes and the old copy ("No data to display.",
    "No meta data available for this selection.") covered both without
    distinguishing them:

      * nothing scraped at all -> go get data. On a fresh install this is the
        real answer, and "for this selection" actively misleads by implying
        the selection is at fault.
      * data exists, this slice is empty -> widen the timeframe or change
        format/archetype.

    Best-effort: any failure returns "" so a hint can never break a chart.
    The wording matches the Dashboard panel empty states, which point at the
    same Settings -> Collect More Data button.
    """
    try:
        from db.database import get_connection
        with get_connection() as con:
            has_any = con.execute("SELECT 1 FROM events LIMIT 1").fetchone()
    except Exception:
        return ""
    if has_any is None:
        return ("\nNothing has been scraped yet \u2014 use Settings \u2192 "
                "Collect More Data, or run fill_database.bat.")
    return "\nTry a wider timeframe, another format, or scrape more events."


class ChartCanvas(QWidget):
    """
    Embeds a matplotlib Figure with an interactive navigation toolbar.
    Data loading always runs in a background thread; drawing on the main thread.

    Public methods:
        plot_meta_share(format_name, top, weeks, since, until)
        plot_trend(archetype, format_name, weeks, since, until)
        plot_heatmap(format_name, top, min_appearances, since, until)
        show_message(text, color)
        clear()
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        # constrained_layout (not tight_layout) -- it correctly reserves
        # margin for artists placed OUTSIDE the axes (the figure-level
        # legend below) as well as titles/tick labels, recomputed on every
        # draw(). GR-3: never call self._fig.tight_layout() anywhere in this
        # class -- doing so flips this SHARED Figure's layout engine to
        # "tight" (matplotlib emits "The figure layout has changed to
        # tight") and that switch is sticky across fig.clear(), silently
        # undoing constrained_layout for every later chart type drawn on
        # this same canvas.
        self._fig    = Figure(figsize=(10, 5), facecolor=_BG, constrained_layout=True)
        self._canvas = FigureCanvasQTAgg(self._fig)
        self._toolbar = NavigationToolbar2QT(self._canvas, self)
        # Toolbar inherits the global QToolBar stylesheet from main_window.py
        self._toolbar.setStyleSheet("")
        # GR-3: compact, icon-only toolbar (<=32px tall) -- see
        # theme.CHART_TOOLBAR_ICON_PX / theme.CHART_TOOLBAR_MAX_H and the
        # additive QToolBar#mplNavToolbar QSS rule in gui/theme.py.
        self._toolbar.setObjectName("mplNavToolbar")
        self._toolbar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self._toolbar.setIconSize(QSize(theme.CHART_TOOLBAR_ICON_PX,
                                        theme.CHART_TOOLBAR_ICON_PX))
        # setFixedHeight (not setMaximumHeight): the Fusion style's own
        # toolbar-button pixel metrics impose a ~35px floor that QSS padding
        # alone can't shrink below, and a plain maximumHeight cap is only
        # honored once a parent layout is actually managing this widget --
        # unreliable to assert against directly in a unit test. Fixed height
        # is a hard, deterministic floor+ceiling that holds standalone too.
        self._toolbar.setFixedHeight(theme.CHART_TOOLBAR_MAX_H)

        # Overlay label shown while loading or when no data available
        self._overlay = QLabel("Select a chart type and click Generate", self._canvas)
        self._overlay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._overlay.setWordWrap(True)   # empty-state hints run to two lines
        self._overlay.setFont(QFont("Arial", 13))
        self._overlay.setStyleSheet("color: #555555; background: transparent;")
        self._overlay.setVisible(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._toolbar)
        layout.addWidget(self._canvas, 1)

        # Keep worker references alive until they finish
        self._worker = None

        # Hover read-out for draw_from_data charts: a guide line at the nearest
        # date, a box listing every visible series there (nearest point
        # emphasised), and a highlight of the series under the cursor.
        self._hover = None
        self._highlighted = None
        self._hover_box = QLabel(self._canvas)
        self._hover_box.setTextFormat(Qt.TextFormat.RichText)
        self._hover_box.setStyleSheet(
            f"background: {theme.SURFACE}; color: {theme.TEXT};"
            " border: 1px solid #3a3f55; border-radius: 6px; padding: 6px 8px; font-size: 11px;")
        self._hover_box.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._hover_box.setVisible(False)
        self._canvas.mpl_connect("motion_notify_event", self._on_hover_move)
        self._canvas.mpl_connect("axes_leave_event", lambda _e: self._end_hover())
        self._canvas.mpl_connect("figure_leave_event", lambda _e: self._end_hover())

    def _start_worker(self, worker):
        """Block signals on any running worker, then start the new one."""
        if self._worker is not None:
            try:
                self._worker.blockSignals(True)
            except RuntimeError:
                pass
        self._worker = worker
        w_ref = worker  # capture local ref for safe deleteLater
        worker.finished.connect(lambda: self._on_chart_worker_done(w_ref))
        worker.start()

    def _on_chart_worker_done(self, w):
        """Safely clean up a finished chart worker."""
        if self._worker is w:
            self._worker = None
        try:
            w.deleteLater()
        except RuntimeError:
            pass

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _set_overlay(self, msg, color="#555555"):
        self._overlay.setText(msg)
        self._overlay.setStyleSheet(f"color: {color}; background: transparent;")
        self._overlay.setVisible(True)
        self._overlay.resize(self._canvas.size())

    def show_message(self, msg, color="#555555"):
        self._fig.clear()
        ax = self._fig.add_subplot(111)
        ax.set_facecolor(_BG)
        self._fig.patch.set_facecolor(_BG)
        ax.set_xticks([]); ax.set_yticks([])
        for sp in ax.spines.values():
            sp.set_visible(False)
        self._set_overlay(msg, color)
        self._canvas.draw()

    def clear(self):
        self.show_message("No data loaded." + _no_data_hint())

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._overlay.resize(self._canvas.size())

    # ------------------------------------------------------------------
    # Meta share — line chart, top N archetypes over time
    # ------------------------------------------------------------------

    def draw_from_data(self, data, visible_archetypes=None, mode="meta_share",
                       show_events=True, legend=True):
        """
        Draw the meta-share or win-pct chart from a pre-loaded data dict
        (returned by fetch_chart_data). No DB query — instant redraw.
        visible_archetypes: set/list of archetype names to include (None = all).
        mode: 'meta_share' or 'win_pct'
        show_events: overlay format event markers (set releases, B&R, rotations)
        legend: draw the chart legend (the Dashboard passes False: its archetype
                selector shows the same colours and is the legend there)
        """
        self._hover = None
        self._highlighted = None
        self._hover_box.setVisible(False)
        if data is None:
            self.show_message("No data to display." + _no_data_hint())
            return

        archetypes = data["archetypes"]
        if visible_archetypes is not None:
            archetypes = [a for a in archetypes if a in visible_archetypes]
        if not archetypes:
            self.show_message("No archetypes selected.")
            return

        # X-axis uses real datetime objects so chronological order is invariant
        # to the per-archetype "first-seen bucket" ordering bug that scrambled
        # the categorical-string axis. Year-stripping for display only happens
        # below when the data fits in one calendar year.
        from datetime import datetime as _datetime
        import matplotlib.dates as _mdates

        sorted_weeks = sorted(data["all_weeks"])
        sorted_dates = [_datetime.strptime(w, "%Y-%m-%d") for w in sorted_weeks]
        spans_years  = (len(sorted_dates) >= 2
                        and sorted_dates[0].year != sorted_dates[-1].year)

        if mode == "win_pct":
            series    = data["winpct_data"]
            y_label   = "Est Win %"
            title_sfx = "Win Rate Over Time"
        else:
            series    = data["meta_data"]
            y_label   = "Meta Share %"
            title_sfx = "Popularity Over Time"

        self._fig.clear()
        self._overlay.setVisible(False)
        ax = self._fig.add_subplot(111)
        _style_ax(ax, self._fig)

        sample = data.get("sample_data", {})
        index_of = {a: i for i, a in enumerate(data["archetypes"])}
        hover_series = []

        for arch in archetypes:
            color = archetype_color(index_of[arch])
            row = series.get(arch, {})
            arch_samples = sample.get(arch, {})
            ns_raw = [arch_samples.get(w, 0) for w in sorted_weeks]

            if mode == "win_pct":
                raw = [(row[w] * 100 if row.get(w) is not None else None) for w in sorted_weeks]
                y, ns = smooth_win_rate(raw, ns_raw)
            else:
                y = [(row.get(w) or 0) * 100 for w in sorted_weeks]
                ns = ns_raw
            idx = [j for j in range(len(y)) if y[j] is not None]
            if not idx:
                continue
            xs = [sorted_dates[j] for j in idx]
            ys = [y[j] for j in idx]
            pn = [ns[j] for j in idx]
            line, = ax.plot(xs, ys, linewidth=2, color=color, label=_shorten(arch), alpha=0.9, zorder=2)
            # markers: full colour when well sampled, faded when thin
            rgba = [(*_mcolors.to_rgb(color), max(0.25, min(1.0, n / FULL_ALPHA_N))) for n in pn]
            dots = ax.scatter(xs, ys, s=12, c=rgba, zorder=3, linewidths=0)
            hover_series.append({"arch": arch, "label": _shorten(arch), "color": color, "line": line,
                                 "dots": dots, "rgba": rgba, "x": [_mdates.date2num(d) for d in xs],
                                 "y": ys, "n": pn})

        if hover_series:
            self._hover = {"ax": ax, "series": hover_series, "mode": mode,
                           "dates": [_mdates.date2num(d) for d in sorted_dates]}

        fmt = data.get("format_name", "standard").upper()
        ax.set_title(f"{title_sfx} \u2014 {fmt}",
                     color="white", fontsize=13, pad=14)
        # Subtitle: sample size + date range
        total_apps = sum(
            sum(sample.get(a, {}).values()) for a in archetypes
        )
        tf_label = _timeframe_label(sorted_weeks)
        gran = data.get("granularity", "weekly")
        note = data.get("window_note")
        _subtitle(ax, (f"{note}  \u00b7  " if note else "")
                  + f"{total_apps:,} appearances of the {len(archetypes)} decks shown"
                  + f"  \u00b7  {tf_label}  \u00b7  {gran}")
        ax.set_xlabel("Date", color="white", fontsize=9)
        ax.set_ylabel(y_label, color="white", fontsize=9)
        # Show year only when the data crosses a calendar year boundary --
        # otherwise MM-DD is enough and stays readable.
        date_fmt = "%Y-%m-%d" if spans_years else "%m-%d"
        ax.xaxis.set_major_formatter(_mdates.DateFormatter(date_fmt))
        ax.xaxis.set_major_locator(_mdates.AutoDateLocator(maxticks=12))
        for lbl in ax.get_xticklabels():
            lbl.set_rotation(45)
            lbl.set_ha("right")
        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
        )
        if legend:
            _place_legend(self._fig, ax)
        if show_events:
            # Event markers helper still consumes (x_labels, sorted_weeks) for
            # legacy compatibility -- regenerate x_labels matching the new
            # datetime-axis format so the markers land in the right place.
            x_labels = [d.strftime(date_fmt) for d in sorted_dates]
            _draw_event_markers(ax, x_labels, sorted_weeks,
                                data.get("format_name", "standard"), date_axis=True)
        self._canvas.draw()

    # ------------------------------------------------------------------
    # Hover (draw_from_data charts only)
    # ------------------------------------------------------------------
    _NEAR_PX = 12

    def highlight_archetype(self, arch):
        """Emphasise one archetype's line (others dimmed); None restores all."""
        h = self._hover
        if h is None or h["ax"] not in self._fig.axes or arch == self._highlighted:
            return
        self._highlighted = arch
        for sr in h["series"]:
            on = arch is None or sr["arch"] == arch
            sr["line"].set_alpha(0.9 if on else 0.15)
            sr["line"].set_linewidth(3.2 if (arch is not None and on) else 2)
            sr["line"].set_zorder(4 if (arch is not None and on) else 2)
            sr["dots"].set_alpha(None if on else 0.12)
        self._canvas.draw_idle()

    def _end_hover(self):
        self._hover_box.setVisible(False)
        h = self._hover
        if h is not None and h.get("guide") is not None:
            h["guide"].set_visible(False)
        self.highlight_archetype(None)

    def _on_hover_move(self, event):
        h = self._hover
        if h is None or h["ax"] not in self._fig.axes or event.inaxes is not h["ax"] or event.xdata is None:
            if h is not None:
                self._end_hover()
            return
        ax = h["ax"]
        # nearest date bucket
        dates = h["dates"]
        dx = min(dates, key=lambda d: abs(d - event.xdata))
        # nearest plotted point (pixels) for the emphasised row + highlight
        near, best = None, self._NEAR_PX
        rows = []
        for sr in h["series"]:
            if dx in sr["x"]:
                k = sr["x"].index(dx)
                rows.append((sr, sr["y"][k], sr["n"][k]))
            for xv, yv in zip(sr["x"], sr["y"]):
                px, py = ax.transData.transform((xv, yv))
                dist = ((px - event.x) ** 2 + (py - event.y) ** 2) ** 0.5
                if dist < best:
                    best, near = dist, sr
        if h.get("guide") is None:
            h["guide"] = ax.axvline(dx, color="#8890a8", linewidth=1, linestyle="--", alpha=0.6, zorder=1)
        h["guide"].set_xdata([dx, dx])
        h["guide"].set_visible(True)
        self.highlight_archetype(near["arch"] if near else None)
        if not rows:
            self._hover_box.setVisible(False)
            self._canvas.draw_idle()
            return
        import matplotlib.dates as _md
        lines = [f"<b>{_md.num2date(dx).strftime('%Y-%m-%d')}</b>"]
        for sr, yv, n in sorted(rows, key=lambda r: -r[1]):
            name = sr["label"]
            text = f"<span style='color:{sr['color']}'>&#9679;</span> {name}: {yv:.1f}%" \
                   f" <span style='color:#8890a8'>(n={n})</span>"
            lines.append(f"<b>{text}</b>" if near is not None and sr is near else text)
        self._hover_box.setText("<br>".join(lines))
        self._hover_box.adjustSize()
        # place beside the cursor, kept inside the canvas
        cw, ch = self._canvas.width(), self._canvas.height()
        ratio = self._canvas.devicePixelRatioF() or 1.0
        qx, qy = event.x / ratio, ch - event.y / ratio
        bw, bh = self._hover_box.width(), self._hover_box.height()
        x = qx + 16 if qx + 16 + bw < cw else qx - 16 - bw
        y = min(max(4, qy - bh / 2), ch - bh - 4)
        self._hover_box.move(int(x), int(y))
        self._hover_box.setVisible(True)
        self._hover_box.raise_()
        self._canvas.draw_idle()

    def plot_meta_share(self, format_name="standard", top=10, weeks=12,
                        since=None, until=None, standings=None):
        """standings: pass pre-loaded list from get_meta_standings() to skip that DB call."""
        self.show_message("Loading meta data\u2026", "#5eb5cf")
        w = _MetaShareLoader(format_name, top, weeks, since, until, standings)
        w.done.connect(self._draw_meta_share)
        w.error.connect(lambda e: self.show_message(theme.friendly_error(e), "#e6194b"))
        self._start_worker(w)

    def _draw_meta_share(self, data):
        if data is None:
            self.show_message("No meta data available." + _no_data_hint())
            return

        archetypes   = data["archetypes"]
        arch_data    = data["arch_data"]
        sorted_weeks = sorted(data["all_weeks"])
        x_labels     = [w[5:] for w in sorted_weeks]

        self._fig.clear()
        self._overlay.setVisible(False)
        ax = self._fig.add_subplot(111)
        _style_ax(ax, self._fig)

        for i, arch in enumerate(archetypes):
            color = _PALETTE[i % len(_PALETTE)]
            y = [arch_data[arch].get(w, 0) * 100 for w in sorted_weeks]
            ax.plot(x_labels, y, marker="o", markersize=4, linewidth=2,
                    color=color, label=_shorten(arch), alpha=0.9)

        ax.set_title(f"Meta Share Over Time \u2014 {data.get('format_name', 'standard').upper()}",
                     color="white", fontsize=13, pad=24)   # 14 put the title on top of the subtitle
        _subtitle(ax, f"{len(archetypes)} archetypes  \u00b7  {_timeframe_label(sorted_weeks)}")
        ax.set_xlabel("Week", color="white", fontsize=9)
        ax.set_ylabel("Meta Share %", color="white", fontsize=9)
        ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True, nbins=12))
        for lbl in ax.get_xticklabels():
            lbl.set_rotation(45); lbl.set_ha("right")
        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
        )
        _place_legend(self._fig, ax)
        _draw_event_markers(ax, x_labels, sorted_weeks,
                            data.get("format_name", "standard"))
        self._canvas.draw()

    # ------------------------------------------------------------------
    # Archetype trend — dual-axis bars + lines
    # ------------------------------------------------------------------

    def plot_trend(self, archetype, format_name="standard", weeks=12,
                   since=None, until=None):
        self.show_message(f"Loading trend for {_shorten(archetype)}\u2026", "#5eb5cf")
        w = _TrendLoader(archetype, format_name, weeks, since, until)
        w.done.connect(lambda data: self._draw_trend(data, archetype, format_name))
        w.error.connect(lambda e: self.show_message(theme.friendly_error(e), "#e6194b"))
        self._start_worker(w)

    def _draw_trend(self, weekly, archetype, format_name):
        if not weekly:
            self.show_message(f"No trend data for \u2018{archetype}\u2019."
                          + _no_data_hint())
            return

        weekly      = list(reversed(weekly))
        x_labels    = [w["week_start"][5:] for w in weekly]
        _trend_keys = [w["week_start"] for w in weekly]
        appearances = [w["appearances"] for w in weekly]
        meta_share  = [w["meta_share"] * 100 for w in weekly]
        est_winpct  = [
            w["est_winpct"] * 100 if w["est_winpct"] is not None else None
            for w in weekly
        ]
        top8_rate = [
            w["top8_rate"] * 100 if w["top8_rate"] is not None else None
            for w in weekly
        ]

        self._fig.clear()
        self._overlay.setVisible(False)
        ax1 = self._fig.add_subplot(111)
        _style_ax(ax1, self._fig)
        ax2 = ax1.twinx()

        bar_color = "#5eb5cf"
        ax1.bar(x_labels, appearances, color=bar_color, alpha=0.4,
                label="Appearances", zorder=2)
        ax1.set_ylabel("Appearances", color=bar_color, fontsize=9)
        ax1.tick_params(axis="y", colors=bar_color, labelsize=8)
        ax1.tick_params(axis="x", colors="white", labelsize=8)
        for lbl in ax1.get_xticklabels():
            lbl.set_rotation(45); lbl.set_ha("right")

        line_handles, line_labels = [], []

        if any(v is not None for v in meta_share):
            xs = [x for x, v in zip(x_labels, meta_share) if v is not None]
            ys = [v for v in meta_share if v is not None]
            h, = ax2.plot(xs, ys, color="#e6194b", marker="o",
                          markersize=4, linewidth=2, label="Meta %")
            line_handles.append(h); line_labels.append("Meta %")

        if any(v is not None for v in est_winpct):
            xs = [x for x, v in zip(x_labels, est_winpct) if v is not None]
            ys = [v for v in est_winpct if v is not None]
            h, = ax2.plot(xs, ys, color="#3cb44b", marker="s",
                          markersize=3, linewidth=1.5, linestyle="--", label="Est Win %")
            line_handles.append(h); line_labels.append("Est Win %")

        if any(v is not None for v in top8_rate):
            xs = [x for x, v in zip(x_labels, top8_rate) if v is not None]
            ys = [v for v in top8_rate if v is not None]
            h, = ax2.plot(xs, ys, color="#f58231", marker="^",
                          markersize=3, linewidth=1.5, linestyle=":", label="Top8 %")
            line_handles.append(h); line_labels.append("Top8 %")

        ax2.set_ylabel("Rate %", color="#e6194b", fontsize=9)
        ax2.tick_params(axis="y", colors="#e6194b", labelsize=8)
        ax2.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
        )
        ax2.set_facecolor(_MID)

        total_apps = sum(appearances)
        ax1.set_title(
            f"{_shorten(archetype, 40)} \u2014 {format_name.upper()} Trend",
            color="white", fontsize=12, pad=14,
        )
        _subtitle(ax1, f"{total_apps:,} appearances  \u00b7  {_timeframe_label(_trend_keys)}")
        bar_proxy = ax1.bar([], [], color=bar_color, alpha=0.4, label="Appearances")
        _place_legend(self._fig, ax1,
                      [bar_proxy] + line_handles, ["Appearances"] + line_labels)
        _draw_event_markers(ax1, x_labels, _trend_keys, format_name)
        self._canvas.draw()

    # ------------------------------------------------------------------
    # Untapped ladder trend — MTGA snapshots over time
    # ------------------------------------------------------------------

    def plot_untapped_trend(self, archetype: str, format_name: str = "standard"):
        """Plot MTGA Bo3 ladder per-tier WR (Platinum / Diamond / Mythic)
        over time per archetype. Sparse at first; fills in as the M/W/F
        nightly scraper accumulates snapshots."""
        # mtg-meta-analyzer format -> Untapped Bo3 event_name
        fmt_map = {
            "standard": "Traditional_Ladder",
            "pioneer":  "Traditional_Explorer_Ladder",
            "historic": "Traditional_Historic_Ladder",
            "timeless": "Traditional_Timeless_Ladder",
            "alchemy":  "Traditional_Alchemy_Ladder",
        }
        event_name = fmt_map.get(format_name.lower())
        if not event_name:
            self.show_message(
                f"Untapped Bo3 data only covers Standard / Pioneer / Historic / "
                f"Timeless / Alchemy. {format_name} not on MTGA.", "#f0a030"
            )
            return

        import sqlite3
        from pathlib import Path
        db_path = Path(CENTRAL_DB_PATH)

        # Plat/Diamond/Mythic from premium matchup data, aggregated across
        # opponents per (archetype, snapshot, tier).
        with sqlite3.connect(str(db_path)) as con:
            premium = con.execute("""
                SELECT m.as_of, m.rank_tier,
                       SUM(m.observed_match_count) AS matches,
                       SUM(m.matches_won) AS wins
                FROM v_untapped_premium_matchups_named m
                WHERE m.format = ?
                  AND m.last_7_days = 0
                  AND m.friendly_archetype = ?
                  AND m.rank_tier IN ('Platinum', 'Diamond', 'Mythic')
                GROUP BY m.as_of, m.rank_tier
                ORDER BY m.as_of
            """, (event_name, archetype)).fetchall()

        if not premium:
            self.show_message(
                f"No Untapped Bo3 snapshots for ‘{archetype}’. "
                f"Archetype names must match MTGA ladder names exactly "
                f"(case-sensitive). Snapshots accumulate M/W/F via the nightly scraper.",
                "#f0a030"
            )
            return

        from collections import defaultdict
        per_tier = defaultdict(lambda: defaultdict(lambda: {"matches": 0, "wins": 0.0}))
        for captured, tier, matches_n, wins_n in premium:
            day = captured[:10]
            per_tier[tier][day]["matches"] += (matches_n or 0)
            per_tier[tier][day]["wins"]    += (wins_n or 0.0)

        all_dates = set()
        for tier_dict in per_tier.values():
            all_dates.update(tier_dict.keys())
        dates = sorted(all_dates)

        # Match counts: sum across tiers per snapshot date
        matches = []
        for d in dates:
            m = 0
            for tier_dict in per_tier.values():
                cell = tier_dict.get(d)
                if cell:
                    m += cell["matches"]
            matches.append(m)

        def _tier_wrs(tier: str):
            ys = []
            for d in dates:
                cell = per_tier[tier].get(d)
                if cell and cell["matches"] > 0:
                    ys.append(cell["wins"] / cell["matches"] * 100)
                else:
                    ys.append(None)
            return ys

        plat_wrs    = _tier_wrs("Platinum")
        diamond_wrs = _tier_wrs("Diamond")
        mythic_wrs  = _tier_wrs("Mythic")

        self._fig.clear()
        self._overlay.setVisible(False)
        ax1 = self._fig.add_subplot(111)
        _style_ax(ax1, self._fig)
        ax2 = ax1.twinx()

        x_labels = [d[5:] for d in dates]  # MM-DD
        bar_color = "#a675c2"  # Untapped-ish purple
        ax1.bar(x_labels, matches, color=bar_color, alpha=0.45,
                label="Matches (MTGA)", zorder=2)
        ax1.set_ylabel("Total matches", color=bar_color, fontsize=9)
        ax1.tick_params(axis="y", colors=bar_color, labelsize=8)
        ax1.tick_params(axis="x", colors="white", labelsize=8)
        for lbl in ax1.get_xticklabels():
            lbl.set_rotation(45); lbl.set_ha("right")

        line_handles, line_labels = [], []

        def _plot_series(series, color, marker, label, linestyle="-", lw=2):
            if not any(v is not None for v in series):
                return
            xs = [x for x, v in zip(x_labels, series) if v is not None]
            ys = [v for v in series if v is not None]
            h, = ax2.plot(xs, ys, color=color, marker=marker, markersize=4,
                          linewidth=lw, linestyle=linestyle, label=label)
            line_handles.append(h); line_labels.append(label)

        _plot_series(plat_wrs,    "#5eb5cf", "s", "Platinum")
        _plot_series(diamond_wrs, "#e6194b", "^", "Diamond")
        _plot_series(mythic_wrs,  "#f0a030", "D", "Mythic")

        if line_handles:
            ax2.set_ylabel("Win Rate %", color="white", fontsize=9)
            ax2.tick_params(axis="y", colors="white", labelsize=8)
            ax2.yaxis.set_major_formatter(
                mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
            )
        else:
            ax2.set_ylabel("(no per-tier WR data)", color="#888", fontsize=8)
            ax2.tick_params(axis="y", colors="#666", labelsize=7)
        ax2.set_facecolor(_MID)

        total_matches = sum(matches)
        ax1.set_title(
            f"{_shorten(archetype, 40)} — MTGA Bo3 Ladder Trend ({format_name.upper()})",
            color="white", fontsize=12, pad=14,
        )
        _subtitle(ax1,
            f"{total_matches:,} matches across {len(dates)} snapshot(s)  ·  "
            f"Plat / Diamond / Mythic"
        )

        bar_proxy = ax1.bar([], [], color=bar_color, alpha=0.45, label="Matches")
        _place_legend(self._fig, ax1,
                      [bar_proxy] + line_handles, ["Matches"] + line_labels)
        self._canvas.draw()

    # ------------------------------------------------------------------
    # Compare trends — overlay multiple archetypes
    # ------------------------------------------------------------------

    def plot_compare(self, archetypes, format_name="standard", weeks=12,
                     since=None, until=None):
        names = ", ".join(_shorten(a) for a in archetypes[:3])
        if len(archetypes) > 3:
            names += f" +{len(archetypes) - 3}"
        self.show_message(f"Loading {names}\u2026", "#5eb5cf")
        w = _CompareLoader(archetypes, format_name, weeks, since, until)
        w.done.connect(self._draw_compare)
        w.error.connect(lambda e: self.show_message(theme.friendly_error(e), "#e6194b"))
        self._start_worker(w)

    def _draw_compare(self, data):
        if data is None:
            self.show_message("No trend data available for these archetypes."
                          + _no_data_hint())
            return

        archetypes   = data["archetypes"]
        arch_data    = data["arch_data"]
        sorted_weeks = sorted(data["all_weeks"])
        x_labels     = [w[5:] for w in sorted_weeks]

        self._fig.clear()
        self._overlay.setVisible(False)
        ax = self._fig.add_subplot(111)
        _style_ax(ax, self._fig)

        for i, arch in enumerate(archetypes):
            color = _PALETTE[i % len(_PALETTE)]
            y = [arch_data.get(arch, {}).get(w, 0) * 100 for w in sorted_weeks]
            ax.plot(x_labels, y, marker="o", markersize=4, linewidth=2,
                    color=color, label=_shorten(arch), alpha=0.9)

        fmt = data.get("format_name", "standard").upper()
        ax.set_title(f"Compare Trends \u2014 {fmt}",
                     color="white", fontsize=13, pad=14)
        _subtitle(ax, f"{len(archetypes)} archetypes  \u00b7  {_timeframe_label(sorted_weeks)}")
        ax.set_xlabel("Week", color="white", fontsize=9)
        ax.set_ylabel("Meta Share %", color="white", fontsize=9)
        ax.xaxis.set_major_locator(mticker.MaxNLocator(integer=True, nbins=12))
        for lbl in ax.get_xticklabels():
            lbl.set_rotation(45)
            lbl.set_ha("right")
        ax.yaxis.set_major_formatter(
            mticker.FuncFormatter(lambda v, _: f"{v:.0f}%")
        )
        _place_legend(self._fig, ax)
        _draw_event_markers(ax, x_labels, sorted_weeks,
                            data.get("format_name", "standard"))
        self._canvas.draw()

    # ------------------------------------------------------------------
    # Matchup heatmap — NxN grid
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Meta Positioning — scatter plot: meta share vs win rate
    # ------------------------------------------------------------------

    def plot_scatter(self, format_name="standard", top=20, weeks=8,
                     since=None, until=None):
        """Scatter plot: X=meta share, Y=win rate, with card art bubbles."""
        self.show_message("Loading meta positioning + card art\u2026", "#5eb5cf")

        def _load():
            import time
            from analysis.win_rates import get_meta_standings
            from analysis.archetypes import SIGNATURE_CARDS
            standings = _field_standings(format_name, since, until, top=top)
            if not standings:
                return None

            # Try to fetch card images (non-critical — plain dots as fallback)
            images = {}
            try:
                import requests
                from io import BytesIO
                from PIL import Image
                from urllib.parse import quote

                for s in standings[:min(top, 15)]:
                    arch = s["archetype"]
                    sig_card = SIGNATURE_CARDS.get(arch)
                    if not sig_card:
                        continue
                    try:
                        r = requests.get(
                            f"https://api.scryfall.com/cards/named?fuzzy={quote(sig_card)}",
                            timeout=6, headers={"User-Agent": "MTGMetaAnalyzer/1.0"})
                        if r.status_code != 200:
                            continue
                        data = r.json()
                        uris = data.get("image_uris") or {}
                        if not uris:
                            faces = data.get("card_faces", [])
                            uris = faces[0].get("image_uris", {}) if faces else {}
                        img_url = uris.get("art_crop") or uris.get("normal")
                        if not img_url:
                            continue
                        ir = requests.get(img_url, timeout=8)
                        if ir.status_code == 200:
                            images[arch] = Image.open(BytesIO(ir.content)).convert("RGBA")
                        time.sleep(0.08)
                    except Exception:
                        continue
            except ImportError:
                pass  # PIL not available

            return {"standings": standings, "images": images}

        from gui.worker_threads import DataLoadWorker
        worker = DataLoadWorker(_load)
        worker.result.connect(lambda data: self._draw_scatter(data, format_name))
        worker.error.connect(lambda e: self.show_message(theme.friendly_error(e), "#e6194b"))
        self._start_worker(worker)

    def _draw_scatter(self, result, format_name):
        if not result:
            self.show_message("No meta data available." + _no_data_hint())
            return

        standings = result if isinstance(result, list) else result.get("standings", [])
        images = result.get("images", {}) if isinstance(result, dict) else {}

        # Filter to archetypes with enough data
        data = [s for s in standings
                if s.get("est_match_winpct") is not None and s["appearances"] >= 15]
        if not data:
            self.show_message("Not enough data for scatter plot.")
            return

        shares = [s.get("meta_share", 0) * 100 for s in data]
        wrs    = [s["est_match_winpct"] * 100 for s in data]
        names  = [s["archetype"] for s in data]
        apps   = [s["appearances"] for s in data]

        self._fig.clear()
        self._overlay.setVisible(False)
        ax = self._fig.add_subplot(111)
        _style_ax(ax, self._fig)

        # Try rendering card art bubbles
        has_art = False
        try:
            from matplotlib.offsetbox import OffsetImage, AnnotationBbox
            from PIL import Image, ImageDraw
            has_art = True
        except ImportError:
            pass

        for i, (name, share, wr, app_ct) in enumerate(zip(names, shares, wrs, apps)):
            color = "#3cb44b" if wr >= 52 else ("#e6194b" if wr <= 48 else "#888888")
            pil_img = images.get(name)

            if has_art and pil_img:
                # Crop to circle
                size = max(40, min(80, int(share * 6)))
                img = pil_img.resize((size, size), Image.Resampling.LANCZOS)
                mask = Image.new("L", (size, size), 0)
                draw = ImageDraw.Draw(mask)
                draw.ellipse((0, 0, size - 1, size - 1), fill=255)
                # Add colored border ring
                border_w = 3
                from PIL import ImageOps
                ring = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                ring_draw = ImageDraw.Draw(ring)
                r, g, b = (60, 180, 75) if wr >= 52 else ((230, 25, 75) if wr <= 48 else (136, 136, 136))
                ring_draw.ellipse((0, 0, size - 1, size - 1), outline=(r, g, b, 255), width=border_w)
                # Composite
                result_img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
                result_img.paste(img, mask=mask)
                result_img = Image.alpha_composite(result_img, ring)
                # Convert to numpy for matplotlib
                arr = np.array(result_img)
                zoom = 0.6 + (share / 30)  # scale by meta share
                imagebox = OffsetImage(arr, zoom=min(zoom, 1.2))
                ab = AnnotationBbox(imagebox, (share, wr),
                                    frameon=False, pad=0)
                ax.add_artist(ab)
            else:
                # Fallback: colored dot
                dot_size = max(30, min(200, app_ct / 8))
                ax.scatter([share], [wr], s=[dot_size], c=[color],
                           alpha=0.7, edgecolors="white", linewidth=0.5)

            # Label below the bubble
            short = name[:16] + "\u2026" if len(name) > 16 else name
            ax.annotate(short, (share, wr),
                        fontsize=5.5, color="white", alpha=0.85,
                        xytext=(0, -12), textcoords="offset points",
                        ha="center", va="top")

        # 50% WR reference line
        ax.axhline(y=50, color="#f58231", linestyle="--", linewidth=1, alpha=0.5)
        ax.text(max(shares) * 0.95 if shares else 5, 50.3, "50% WR",
                color="#f58231", fontsize=7, ha="right", alpha=0.7)

        total_apps = sum(apps)
        ax.set_title(f"Meta Positioning \u2014 {format_name.upper()}",
                     color="white", fontsize=13, pad=14)
        _subtitle(ax, f"{len(data)} archetypes  \u00b7  {total_apps:,} appearances")
        ax.set_xlabel("Meta Share %", color="white", fontsize=9)
        ax.set_ylabel("Win Rate %", color="white", fontsize=9)
        ax.xaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.1f}%"))
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))

        self._canvas.draw()

    def plot_heatmap(self, format_name="standard", top=10, min_appearances=3,
                     since=None, until=None):
        self.show_message("Loading matchup data\u2026", "#5eb5cf")
        w = _HeatmapLoader(format_name, top, min_appearances, since, until)
        w.done.connect(lambda data: self._draw_heatmap(data, format_name))
        w.error.connect(lambda e: self.show_message(theme.friendly_error(e), "#e6194b"))
        self._start_worker(w)

    def _draw_heatmap(self, matrix_data, format_name):
        if not matrix_data:
            self.show_message(
                "Not enough matchup data.\n"
                "Try lowering min appearances or expanding the date range."
            )
            return

        all_archs = matrix_data.get("archetypes", [])
        raw_matrix = matrix_data.get("matrix", {})
        # Filter out archetypes with no matchup cells
        archetypes = [a for a in all_archs
                      if any(raw_matrix.get(a, {}).get(b) is not None
                             for b in all_archs if b != a)]
        n = len(archetypes)
        if n < 2:
            self.show_message("Need at least 2 archetypes with matchup data.")
            return

        grid = np.full((n, n), float("nan"))
        for i, arch_a in enumerate(archetypes):
            for j, arch_b in enumerate(archetypes):
                val = raw_matrix.get(arch_a, {}).get(arch_b)
                if val is not None:
                    wr = val.get("win_rate")
                    if wr is not None:
                        grid[i][j] = wr * 100

        self._fig.clear()
        self._overlay.setVisible(False)
        self._fig.set_size_inches(max(8, n * 0.85), max(5, n * 0.80))

        ax = self._fig.add_subplot(111)
        _style_ax(ax, self._fig)

        cmap   = mcolors.LinearSegmentedColormap.from_list(
            "rdylgn", ["#e6194b", "#fffac8", "#3cb44b"]
        )
        masked = np.ma.masked_invalid(grid)
        im     = ax.imshow(masked, cmap=cmap, vmin=30, vmax=70, aspect="auto")

        short_names = [_shorten(a, 18) for a in archetypes]
        ax.set_xticks(range(n))
        ax.set_yticks(range(n))
        ax.set_xticklabels(short_names, rotation=45, ha="right",
                           fontsize=7, color="white")
        ax.set_yticklabels(short_names, fontsize=7, color="white")
        ax.set_xlabel("Opponent (column)", color="#aaa", fontsize=8)
        ax.set_ylabel("Deck (row)", color="#aaa", fontsize=8)

        fs = max(5, 8 - n // 4)
        for i in range(n):
            for j in range(n):
                if not np.isnan(grid[i][j]):
                    v  = grid[i][j]
                    tc = "black" if 38 < v < 62 else "white"
                    ax.text(j, i, f"{v:.0f}%",
                            ha="center", va="center",
                            fontsize=fs, color=tc, fontweight="bold")

        cbar = self._fig.colorbar(im, ax=ax, shrink=0.75)
        cbar.ax.tick_params(colors="white", labelsize=7)
        cbar.set_label("Win % (row vs col)", color="white", fontsize=8)

        # Count total matchup pairs with data
        total_matchups = int(np.count_nonzero(~np.isnan(grid)) - n)  # exclude diagonal
        ax.set_title(
            f"Matchup Heatmap \u2014 {format_name.upper()}",
            color="white", fontsize=12, pad=14,
        )
        _subtitle(ax, f"{n} archetypes  \u00b7  {total_matchups} matchup cells")
        self._canvas.draw()
