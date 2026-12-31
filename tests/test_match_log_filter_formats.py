"""Match Log list filter offers every format that has logged matches."""
from gui.tabs.match_log import extra_formats


def test_extra_formats():
    assert extra_formats(["standard", "Historic", "limited", None, "", "modern", "unknown", "limited"]) == \
        ["historic", "limited", "unknown"]
    assert extra_formats([]) == extra_formats(None) == extra_formats(["standard", "All"]) == []


def test_filter_gains_entries_without_reloading(monkeypatch):
    from PyQt6.QtWidgets import QApplication, QComboBox
    app = QApplication.instance() or QApplication([])
    import gui.tabs.match_log as M

    class Stub:
        _add_filter_formats = M.MatchLogTab._add_filter_formats
    s = Stub()
    s._filter_fmt = QComboBox()
    s._filter_fmt.addItems(["All"] + M._FORMATS)
    fired = []
    s._filter_fmt.currentIndexChanged.connect(fired.append)
    s._add_filter_formats(["standard", "historic", "limited"])
    s._add_filter_formats(["historic"])                                  # second load: nothing doubled
    items = [s._filter_fmt.itemText(i) for i in range(s._filter_fmt.count())]
    assert items == ["All"] + M._FORMATS + ["historic", "limited"] and fired == []
