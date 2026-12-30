"""The chart legend sits beside the plot, not in a band above it (which cost a fifth of the height)."""
import pytest


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    from PyQt6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_meta_share_plot_keeps_its_height_with_ten_series(app):
    from gui.widgets.chart_canvas import ChartCanvas
    weeks = ["2026-11-04", "2026-11-11", "2026-11-18", "2026-11-25"]
    archs = [f"Archetype Number {i}" for i in range(10)]
    data = {"archetypes": archs, "all_weeks": weeks, "format_name": "modern",
            "arch_data": {a: {w: 0.02 + 0.01 * i for w in weeks} for i, a in enumerate(archs)}}
    c = ChartCanvas()
    try:
        c.resize(1400, 800)
        c.show()
        app.processEvents()
        c._draw_meta_share(data)
        app.processEvents()
        pos = c._fig.axes[0].get_position()
        assert pos.height > 0.75, f"plot is {pos.height:.0%} of the figure height"
        assert pos.width > 0.70
        assert len(c._fig.legends[0].get_texts()) == 10
    finally:
        c.hide()
