"""A format-event marker on a date axis sits at the event's date, not at a bucket index."""
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

import gui.widgets.chart_canvas as cc


def test_marker_does_not_stretch_a_date_axis(monkeypatch):
    monkeypatch.setattr(cc, "_load_format_events", lambda: {
        "modern": [{"date": "2026-11-30", "type": "banlist", "name": "B&R", "short": "B&R Nov26"}]})
    weeks = ["2026-11-02", "2026-11-09", "2026-11-16", "2026-11-23", "2026-11-30", "2026-12-07"]
    dates = [datetime.strptime(w, "%Y-%m-%d") for w in weeks]
    fig, ax = plt.subplots()
    ax.plot(dates, [50, 51, 52, 51, 50, 49])
    cc._draw_event_markers(ax, [d.strftime("%m-%d") for d in dates], weeks, "modern", date_axis=True)
    lo, hi = ax.get_xlim()
    assert hi - lo < 60, "axis spans more than two months: the marker was drawn at an index"
    lines = [l for l in ax.lines if l.get_linestyle() == "--"]
    assert lines and abs(mdates.date2num(lines[0].get_xdata()[0]) - mdates.date2num(datetime(2026, 11, 30))) < 1e-6
    plt.close(fig)


def test_marker_label_sits_inside_the_plot(monkeypatch):
    monkeypatch.setattr(cc, "_load_format_events", lambda: {
        "modern": [{"date": "2026-11-30", "type": "banlist", "name": "B&R", "short": "B&R Nov26"}]})
    weeks = ["2026-11-23", "2026-11-30", "2026-12-07"]
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [50, 51, 52])
    cc._draw_event_markers(ax, ["11-23", "11-30", "12-07"], weeks, "modern")
    notes = [t for t in ax.texts if t.get_text() == "B&R Nov26"]
    assert notes and notes[0].xy[1] < 1.0 and notes[0].get_va() == "top"
    plt.close(fig)
